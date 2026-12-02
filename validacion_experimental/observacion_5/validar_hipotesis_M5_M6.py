"""Regenera las comprobaciones M5/M6 desde los seis CSV originales (Python 3, SciPy)."""

from collections import defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
from statistics import mean, median, stdev
import csv
import json
import math

import scipy
from scipy.stats import shapiro


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCES = {
    1: "1_Campana_175_Corridas.csv",
    3: "3_Trazas_X1_X3_5002_Muestras.csv",
    4: "4_Curvas_IV_1500_Puntos.csv",
    5: "5_Registros_Contrastacion_Fluke87V_vs_INA226.csv",
    6: "6_Caracterizacion_Termica_Shunt_R010.csv",
    7: "7_Registro_Procedimiento_Barridos_GMPP_por_Bloque.csv",
}
PROFILES = ("E1", "U2", "X1", "X3", "X5")
FINAL, PO = "Combinación+ final", "P&O ajustado (h=0.004)"
PAIRS = (
    ("Meng V/I+", "Meng V/I original", "Adaptive Meng / Meng V/I"),
    (FINAL, PO, "Final / P&O"),
    (FINAL, "Sondeo previo", "Final / P&O with probing"),
    (FINAL, "Combinación+ sin sondeo", "Final / sin sondeo periódico"),
)
CHANNELS = (
    ("PO_004", "PO", "PO", PO),
    ("MengVI_Plus", "MengPlus", "MengPlus", "Meng V/I+"),
    ("Comb_Plus", "Comb", "Comb", FINAL),
    ("Comb_Plus_SinSondeo", "SinSondeo", "SinSondeo", "Combinación+ sin sondeo"),
)
RHO = (0.0, 0.5, 0.8, 0.95, 1.0)
DIST = {"rectangular": math.sqrt(3), "triangular": math.sqrt(6)}
STRESS = (0.003, 0.005, 0.01, 0.015)
T95_DF4 = 2.7764451051977987
ADOPTED = 0.003
GAINS = (0.001, 0.001, 0.01)
OFFSET_ABS = (0.0075, 0.001)
OFFSET_DIFF = (0.0025, 0.001)
HALF_LSB = (0.00125 / 2, 0.00025 / 2)
BOOTSTRAP = tuple(product(range(5), repeat=5))
SIGNS = tuple(product((-1, 1), repeat=5))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def save(name, rows):
    path = HERE / name
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(key for row in rows for key in row)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return path


def group(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    return groups


def trapezoid(times, values):
    return math.fsum((b - a) * (u + v) / 2 for a, b, u, v in
                     zip(times, times[1:], values, values[1:]))


def pairs_for_column(rows, key):
    return [float(row[key]) for row in rows]


def sign(value):
    return (value > 0) - (value < 0)


def ci95(values):
    center = mean(values)
    half = T95_DF4 * stdev(values) / math.sqrt(5)
    return center - half, center + half


def separation(interval):
    lo, hi = interval
    return 1 if lo > 0 else -1 if hi < 0 else 0


def quantile(sorted_values, p):
    rank = p * (len(sorted_values) - 1)
    index = int(rank)
    return sorted_values[index] + (rank - index) * (
        sorted_values[min(index + 1, len(sorted_values) - 1)] - sorted_values[index])


def nonparametric(values):
    observed = math.fsum(values)
    flips = [math.fsum(s * d for s, d in zip(mask, values)) for mask in SIGNS]
    w, p = shapiro(values)
    positive, negative = sum(d > 0 for d in values), sum(d < 0 for d in values)
    n = sum(d != 0 for d in values)
    m = min(sum(d > 0 for d in values), sum(d < 0 for d in values))
    signs_p = min(1.0, 2 * sum(math.comb(n, k) for k in range(m + 1)) / 2**n)
    resampled = sorted(math.fsum(values[k] for k in indexes) / 5 for indexes in BOOTSTRAP)
    return dict(Shapiro_W=float(w), Shapiro_p=float(p),
                bloques_mismo_signo=f"{max(positive, negative)}/5",
                bloques_positivos=positive, bloques_negativos=negative,
                min_5blq_pp=min(values), max_5blq_pp=max(values),
                p_signos_bilateral=signs_p,
                p_inversion_signos_bilateral=sum(abs(x) >= abs(observed) - 1e-12 for x in flips) / len(flips),
                p_inversion_alternativa_mayor=sum(x >= observed - 1e-12 for x in flips) / len(flips),
                p_inversion_alternativa_menor=sum(x <= observed + 1e-12 for x in flips) / len(flips),
                bootstrap_percentil_inf_pp=quantile(resampled, 0.025),
                bootstrap_percentil_sup_pp=quantile(resampled, 0.975))


def iv_peaks(rows):
    curves = group(rows, lambda q: (q["Perfil"], q["Ventana_Tiempo_s"]))
    assert len(curves) == 15 and sum(map(len, curves.values())) == 1500
    result = []
    for (profile, window), points in sorted(curves.items()):
        assert len(points) == 100
        voltage = pairs_for_column(points, "V_barrido_V")
        current = pairs_for_column(points, "I_barrido_A")
        power = pairs_for_column(points, "P_calculada_W")
        step = [b - a for a, b in zip(voltage, voltage[1:])]
        assert min(step) > 0
        residual = max(abs(v * i - p) for v, i, p in zip(voltage, current, power))
        assert residual < 1.4e-6
        j = max(range(100), key=power.__getitem__)
        assert 0 < j < 99
        left, right = voltage[j - 1] - voltage[j], voltage[j + 1] - voltage[j]
        lp, rp = power[j - 1] - power[j], power[j + 1] - power[j]
        a = (rp / right - lp / left) / (right - left)
        b = lp / left - a * left
        vertex = -b / (2 * a)
        extra = a * vertex**2 + b * vertex
        assert a < 0 and left <= vertex <= right and extra >= 0
        start, stop = map(float, window.split(" - "))
        result.append(dict(perfil=profile, ventana_s=window, inicio_s=start, fin_s=stop,
                           puntos=100, paso_mediano_V=median(step), pico_W=power[j],
                           V_pico_V=voltage[j], I_pico_A=current[j],
                           vertice_local_V=voltage[j] + vertex, incremento_local_W=extra,
                           incremento_local_pct=100 * extra / power[j], residual_P_VI_W=residual))
    return result


def verify_blocks(campaign, rows, peaks):
    runs = {(q["perfil"], int(q["repeticion_independiente"]), q["algoritmo"]): q for q in campaign}
    assert len(runs) == len(campaign) == len({q["ensayo_id"] for q in campaign}) == 175
    blocks = {(q["Perfil"], int(q["Bloque_Repeticion"])): q for q in rows}
    assert len(blocks) == len(rows) == 25
    factors, result = defaultdict(set), []
    for (profile, rep), block in sorted(blocks.items()):
        members = [q for (p, r, _), q in runs.items() if p == profile and r == rep]
        base = float(blocks[profile, 3]["E_GMPP_Asignada_Bloque_J"])
        reference = float(block["E_GMPP_Asignada_Bloque_J"])
        factor = float(block["Factor_Respecto_Curvas_Rep3"])
        if rep == 3 and profile not in ("X1", "X3"):
            integrated = math.fsum((p["fin_s"] - p["inicio_s"]) * p["pico_W"]
                                   for p in peaks if p["perfil"] == profile)
            assert abs(integrated - base) < 2e-9
        assert len(members) == 7 and all(float(q["E_GMPP_barrido_IV_J"]) == reference for q in members)
        eta_residual = max(abs(100 * float(q["E_PV_capturada_J"]) / reference - float(q["eta_E_pct"]))
                           for q in members)
        rounding = 0.5e-6
        for q in members:
            captured, eta = float(q["E_PV_capturada_J"]), float(q["eta_E_pct"])
            assert 100 * (captured - rounding) / (reference + rounding) - rounding <= eta <= (
                100 * (captured + rounding) / (reference - rounding) + rounding)
        count = int(block["N_Ventanas_Barridas"])
        assert count == sum(q["perfil"] == profile for q in peaks) and int(block["Puntos_por_Ventana"]) == 100
        raw_available = block["Curvas_100pts_en_CSV4"].startswith("SI")
        assert raw_available == (rep == 3)
        residual = reference - base * factor
        assert abs(residual) <= 5.01e-7 and reference > 0
        factors[rep].add(factor)
        temperatures = pairs_for_column(members, "Temp_panel_C")
        recorded_min = float(block["Temp_Corridas_Min_C"])
        recorded_max = float(block["Temp_Corridas_Max_C"])
        excursion = float(block["Max_Excursion_Termica_Bloque_C"])
        assert min(temperatures) == recorded_min and max(temperatures) == recorded_max
        assert abs(recorded_max - recorded_min - excursion) < 1e-10
        result.append(dict(perfil=profile, repeticion=rep, ventanas=count, curvas_en_CSV4=raw_available,
                           factor_respecto_rep3=factor, E_GMPP_rep3_J=base, E_GMPP_asignada_J=reference,
                           temp_panel_min_C=recorded_min, temp_panel_max_C=recorded_max,
                           amplitud_termica_bloque_C=excursion,
                           residuo_asignacion_J=residual, residuo_max_eta_exportada_pp=eta_residual,
                           deriva_pre_post_pct=float(block["Deriva_Pre_Post_Barrido_pct"]),
                           max_cambio_eta_al_usar_rep3_pp=max(
                               abs(100 * float(q["E_PV_capturada_J"]) * (1 / base - 1 / reference)) for q in members)))
    assert set(factors) == set(range(1, 6)) and all(len(x) == 1 for x in factors.values())
    assert sum(q["ventanas"] for q in result) == 75
    return runs, result, {k: x.pop() for k, x in factors.items()}


def compare(runs, factors):
    contrasts, covariance = [], []
    scale_limits = (min(factors.values()), max(factors.values()))
    for profile in PROFILES:
        for a, b, label in PAIRS:
            qa = [runs[profile, rep, a] for rep in range(1, 6)]
            qb = [runs[profile, rep, b] for rep in range(1, 6)]
            captures_a = pairs_for_column(qa, "E_PV_capturada_J")
            captures_b = pairs_for_column(qb, "E_PV_capturada_J")
            denominators = pairs_for_column(qa, "E_GMPP_barrido_IV_J")
            eta_a = [100 * A / B for A, B in zip(captures_a, denominators)]
            eta_b = [100 * A / B for A, B in zip(captures_b, denominators)]
            delta = [a - b for a, b in zip(eta_a, eta_b)]
            ratio = [100 * (a / b - 1) for a, b in zip(captures_a, captures_b)]
            assert max(abs(x - 100 * (a / b - 1)) for x, a, b in zip(ratio, eta_a, eta_b)) < 5e-14
            unscaled = [100 * (a - b) / denominators[2] for a, b in zip(captures_a, captures_b)]
            interval, direct_ic, unscaled_ic = map(ci95, (delta, ratio, unscaled))
            # Para una separación positiva, el extremo inferior del IC es
            # cóncavo en las diferencias. Para una negativa, el superior es
            # convexo. Sus extremos desfavorables se alcanzan en vértices.
            corners = [ci95([d / s for d, s in zip(unscaled, scales)])
                       for scales in product(scale_limits, repeat=5)]
            worst_lo, worst_hi = min(lo for lo, _ in corners), max(hi for _, hi in corners)
            row = dict(perfil=profile, contraste=label, n_bloques=5, delta_eta_media_pp=mean(delta),
                       delta_IC95_inf_pp=interval[0], delta_IC95_sup_pp=interval[1],
                       razon_directa_media_pct=mean(ratio), razon_IC95_inf_pct=direct_ic[0],
                       razon_IC95_sup_pct=direct_ic[1],
                       coincide_signo_y_clase_t=(sign(mean(delta)), separation(interval)) ==
                                                (sign(mean(ratio)), separation(direct_ic)),
                       delta_eta_rep3_pp=delta[2], razon_directa_rep3_pct=ratio[2],
                       rep3_mismo_signo=sign(delta[2]) == sign(mean(delta)),
                       delta_eta_sin_escalado_pp=mean(unscaled),
                       cambio_media_sin_escalado_pp=mean(unscaled) - mean(delta),
                       max_cambio_bloque_sin_escalado_pp=max(abs(x - y) for x, y in zip(delta, unscaled)),
                       limite_cambio_media_sin_escalado_pp=mean(map(abs, delta)) *
                                                           max(abs(f - 1) for f in factors.values()),
                       IC95_inf_min_escala_variable_pp=worst_lo,
                       IC95_sup_max_escala_variable_pp=worst_hi,
                       sentido_t_certificado_en_rango=separation((worst_lo, worst_hi)),
                       clase_t_sin_escalado=separation(unscaled_ic),
                       clase_t_base=separation(interval), **nonparametric(delta))
            row.update({f"delta_rep{k}_pp": v for k, v in enumerate(delta, 1)})
            row.update({f"razon_directa_rep{k}_pct": v for k, v in enumerate(ratio, 1)})
            gum = {"X1": 0.570, "X3": 0.606}.get(profile) if b == PO and a == FINAL else None
            row.update(cota_GUM_S3_pp=gum,
                       bloques_superan_cota_GUM=sum(d > gum for d in delta) if gum else None)
            contrasts.append(row)
            # Correlación entre controles dentro del bloque. Para la media se usa
            # la suma de escalas dividida por n, que admite dependencia entre bloques.
            for distribution, divisor in DIST.items():
                expansion = ADOPTED * DIST["rectangular"] / divisor
                for rho in RHO:
                    scales = [expansion * math.sqrt((a - b)**2 + 2 * a * b * (1 - rho))
                              for a, b in zip(eta_a, eta_b)]
                    u = mean(scales)
                    covariance.append(dict(perfil=profile, contraste=label, distribucion=distribution, rho_controles=rho,
                                           U_k2_max_bloque_pp=max(scales), U_k2_media_con_dependencia_pp=u,
                                           sensibilidad_inf_pp=mean(delta) - u, sensibilidad_sup_pp=mean(delta) + u,
                                           sentido_metrologico=separation((mean(delta) - u, mean(delta) + u))))
    return contrasts, covariance


def static_checks(rows):
    checks = []
    for row in rows:
        v, i = float(row["V_Multimetro_Fluke87V_V"]), float(row["I_Multimetro_Fluke87V_A"])
        dv = float(row["V_INA226_ESP32_V"]) - v
        di = float(row["I_INA226_ESP32_A"]) - i
        assert abs(dv - float(row["Diferencia_V"])) < 1e-12 and abs(di - float(row["Diferencia_I_A"])) < 1e-12
        # Envolvente de una sola cadena, evaluada en la lectura del Fluke.
        gain_i = max(abs((1 + s * GAINS[1]) / (1 + t * GAINS[2]) - 1)
                     for s, t in product((-1, 1), repeat=2))
        vb = v * GAINS[0] + OFFSET_ABS[0] + HALF_LSB[0]
        # CMRR mínimo de 126 dB, referido a 12 V; presupuesto estático de S3.
        common_mode_A = abs(v - 12) * 10**(-126 / 20) / 0.01
        ib = i * gain_i + (OFFSET_ABS[1] + HALF_LSB[1] + common_mode_A) / (1 - GAINS[2])
        # Escenario Fluke 87V, manual rev. 3, pp. 39, 42 y 44.
        # 60 V CC: 1 cuenta normal; 10 A CC HiRes: 20 cuentas de 1 mA.
        fv, fi = 0.0005 * v + 0.01, 0.002 * i + 0.02
        uv, ui = [2 * math.hypot(a, b) / math.sqrt(3) for a, b in ((vb, fv), (ib, fi))]
        checks.append(dict(tipo="contraste_estatico", punto=row["Punto_Prueba"],
                           V_Fluke_V=v, I_Fluke_A=i, diferencia_V=dv, diferencia_A=di,
                           abs_diferencia_mV=abs(dv)*1000, abs_diferencia_mA=abs(di)*1000,
                           envolvente_solo_INA_R010_V=vb, envolvente_solo_INA_R010_A=ib,
                           limite_Fluke_V=fv, limite_Fluke_A=fi,
                           envolvente_combinada_V=vb+fv, envolvente_combinada_A=ib+fi,
                           dentro_envolvente_V=abs(dv) <= vb+fv, dentro_envolvente_A=abs(di) <= ib+fi,
                           U_comb_k2_rect_ind_V=uv, U_comb_k2_rect_ind_A=ui,
                           En_V=abs(dv)/uv, En_I=abs(di)/ui,
                           compatible_En_en_ambas=abs(dv) <= uv and abs(di) <= ui))
    assert len(checks) == 4
    return checks


def thermal_checks(rows, peaks, blocks, traces):
    envelope = 0.051
    reached = {p: max(q["fin_s"] for q in peaks if q["perfil"] == p) for p in PROFILES}
    peak_current = [q["I_pico_A"] for q in peaks]
    trace_current = [float(q[f"I_{i_col}_A"]) for q in traces for _, i_col, _, _ in CHANNELS]
    individual = []
    for q in rows:
        r0, rt = (float(q[k]) for k in ("R_shunt_t0_mOhm", "R_shunt_t6s_mOhm"))
        change = 100 * abs(rt / r0 - 1)
        assert abs(change - float(q["Deriva_Relativa_Ensayo_pct"])) <= 0.00005
        # Los dos valores de resistencia en ohmios se exportaron a 0.0001 mOhm.
        upper = 100 * ((rt + 0.00005) / (r0 - 0.00005) - 1)
        assert rt > r0 and upper <= envelope
        individual.append(dict(tipo="caracterizacion_shunt", punto=q["ID_Caracterizacion"],
                               pulso_s=float(q["Duracion_Pulso_s"]),
                               corriente_ensayo_A=float(q["Corriente_Prueba_A"]),
                               deriva_recalculada_pct=change, deriva_cota_redondeo_pct=upper))
    domain = dict(tipo="dominio_archivado", perfiles_duracion_s=json.dumps(reached),
                  corriente_caracterizacion_min_A=min(q["corriente_ensayo_A"] for q in individual),
                  corriente_caracterizacion_max_A=max(q["corriente_ensayo_A"] for q in individual),
                  corriente_picos_IV_min_A=min(peak_current), corriente_picos_IV_max_A=max(peak_current),
                  corriente_8_trazas_min_A=min(trace_current), corriente_8_trazas_max_A=max(trace_current),
                  temp_panel_min_C=min(q["temp_panel_min_C"] for q in blocks),
                  temp_panel_max_C=max(q["temp_panel_max_C"] for q in blocks),
                  panel_amplitud_max_bloque_C=max(q["amplitud_termica_bloque_C"] for q in blocks),
                  deriva_max_6s_pct=max(q["deriva_recalculada_pct"] for q in individual if q["pulso_s"] == 6),
                  deriva_max_60s_pct=max(q["deriva_recalculada_pct"] for q in individual if q["pulso_s"] == 60),
                  envolvente_termica_adoptada_pct=envelope)
    domain["envolvente_veces_deriva_6s"] = envelope / domain["deriva_max_6s_pct"]
    return individual, domain


def trace_budgets(rows, peaks, blocks, runs, thermal, drift):
    grouped = group(rows, lambda q: q["Perfil"])
    assert set(grouped) == {"X1", "X3"} and len(rows) == 5002
    results, stresses = [], []
    for profile, points in grouped.items():
        times = pairs_for_column(points, "t_rel_s")
        assert all(b > a for a, b in zip(times, times[1:]))
        ref = pairs_for_column(points, "GMPP_barrido_IV_W")
        limits = [p for p in peaks if p["perfil"] == profile]
        window_peaks = [next(p for p in limits if p["inicio_s"] <= t < p["fin_s"] or
                             t == times[-1] == p["fin_s"]) for t in times]
        assert all(abs(p["pico_W"] - g) < 1e-9 for p, g in zip(window_peaks, ref))
        B = trapezoid(times, ref)
        assert abs(B - next(q["E_GMPP_asignada_J"] for q in blocks
                            if q["perfil"] == profile and q["repeticion"] == 3)) < 2e-9
        sens_b = [trapezoid(times, [p[key] for p in window_peaks]) / B for key in ("I_pico_A", "V_pico_V")]
        final = [j for j, t in enumerate(times) if times[-1] - 0.18 - 1e-12 <= t <= times[-1] - 0.01 + 1e-12]
        for p_col, i_col, id_col, name in CHANNELS:
            expected = runs[profile, 3, name]
            ids = {q[f"ID_{id_col}_CSV1"] for q in points}
            assert ids == {expected["ensayo_id"]}
            power = pairs_for_column(points, f"P_{p_col}_W")
            voltage = pairs_for_column(points, f"V_{p_col}_V")
            current = pairs_for_column(points, f"I_{i_col}_A")
            assert max(abs(v * i - p) for v, i, p in zip(voltage, current, power)) < 2e-6
            A = trapezoid(times, power)
            assert abs(A - float(expected["E_PV_capturada_J"])) < 1e-6
            eta = 100 * A / B
            sens_a = [trapezoid(times, x) / A for x in (current, voltage)]
            absolute = [*GAINS, thermal, *[u * s for u, s in zip(OFFSET_ABS, sens_a)],
                        *[u * s for u, s in zip(HALF_LSB, sens_a)]]
            # Offset diferencial: asignación conservadora al brazo de mayor
            # sensibilidad. Modelo alternativo: offset fijo idéntico en ambos brazos.
            diffs = [u * max(a, b) for u, a, b in zip(OFFSET_DIFF, sens_a, sens_b)]
            fixed = [u * abs(a - b) for u, a, b in zip(OFFSET_ABS, sens_a, sens_b)]
            quantization = [u * math.hypot(a, b) for u, a, b in zip(HALF_LSB, sens_a, sens_b)]
            for distribution, divisor in DIST.items():
                for rho in RHO:
                    residual_terms = (thermal, drift, *fixed, *diffs, *quantization)
                    incomplete = math.sqrt(2 * (1 - rho)) * math.hypot(*GAINS)
                    results.append(dict(tipo="presupuesto_por_traza", perfil=profile,
                                        algoritmo=name, ensayo=expected["ensayo_id"],
                                        A_J=A, B_J=B, eta_pct=eta, distribucion=distribution, rho_captura_referencia=rho,
                                        sensibilidad_A_offset_V_inv=sens_a[0], sensibilidad_A_offset_I_inv=sens_a[1],
                                        sensibilidad_B_offset_V_inv=sens_b[0], sensibilidad_B_offset_I_inv=sens_b[1],
                                        U_abs_captura_k2_pct=200 * math.hypot(*absolute) / divisor,
                                        U_res_diferencial_k2_pct=200 * math.hypot(*residual_terms, incomplete) / divisor,
                                        U_res_offset_comun_k2_pct=200 * math.hypot(thermal, drift, *fixed, *quantization, incomplete) / divisor,
                                        U_res_diferencial_eta_pp=2 * eta * math.hypot(*residual_terms, incomplete) / divisor,
                                        shunt_termico_mitad_pct=100 * thermal,
                                        pre_post_mitad_pct=100 * drift,
                                        offset_comun_mitad_pct=100 * math.hypot(*fixed),
                                        offset_diferencial_mitad_pct=100 * math.hypot(*diffs),
                                        cuantizacion_mitad_equiv_pct=100 * math.hypot(*quantization),
                                        ganancias_no_canceladas_mitad_equiv_pct=100 * incomplete,
                                        conv_GMPP_k2_pct=100 * ADOPTED,
                                        U_convencion_eta_pp=eta * ADOPTED * DIST["rectangular"] / divisor *
                                                            math.sqrt(2 * (1 - rho))))
            instantaneous = [100 * p / g for p, g in zip(power, ref)]
            eta_f = 100 * math.fsum(power[j] for j in final) / math.fsum(ref[j] for j in final)
            for bias in (0.0, *[sgn * b for b in STRESS for sgn in (-1, 1)]):
                stresses.append(dict(tipo="traza", perfil=profile, identificador=expected["ensayo_id"],
                                     algoritmo_o_contraste=name, sesgo_rel_pct=100 * bias,
                                     base=max(instantaneous), valor=max(instantaneous) / (1 + bias),
                                     cambio_pp=max(instantaneous) / (1 + bias) - max(instantaneous),
                                     IC95_inf="", IC95_sup="", clase_t="", eta_final_pct=eta_f / (1 + bias),
                                     n_muestras=len(points),
                                     n_muestras_mayor_100=sum(x / (1 + bias) > 100 for x in instantaneous)))
    return results, stresses


def campaign_stress(runs, contrasts, stresses):
    metric = group(runs.values(), lambda q: (q["perfil"], q["algoritmo"]))
    for bias in (0.0, *[sgn * b for b in STRESS for sgn in (-1, 1)]):
        common = []
        for (profile, name), rows in metric.items():
            value = mean(100 * float(q["E_PV_capturada_J"]) / float(q["E_GMPP_barrido_IV_J"]) for q in rows)
            common.append(("media", profile, name, value, ("", ""), ""))
        for row in contrasts:
            bounds = (row["delta_IC95_inf_pp"] / (1 + bias), row["delta_IC95_sup_pp"] / (1 + bias))
            common.append(("contraste", row["perfil"], row["contraste"], row["delta_eta_media_pp"],
                           bounds, separation(bounds)))
        for kind, profile, name, base, bounds, classification in common:
            stresses.append(dict(tipo=kind, perfil=profile, identificador="", algoritmo_o_contraste=name,
                                 sesgo_rel_pct=100 * bias, base=base, valor=base / (1 + bias),
                                 cambio_pp=base / (1 + bias) - base, IC95_inf=bounds[0], IC95_sup=bounds[1],
                                 clase_t=classification, eta_final_pct="", n_muestras="", n_muestras_mayor_100=""))


def main():
    paths = {n: ROOT / "datos" / name for n, name in SOURCES.items()}
    initial = {path.relative_to(ROOT).as_posix(): digest(path) for path in paths.values()}
    data = {n: read(path) for n, path in paths.items()}
    peaks = iv_peaks(data[4])
    runs, blocks, factors = verify_blocks(data[1], data[7], peaks)
    contrasts, covariance = compare(runs, factors)
    checks = static_checks(data[5])
    thermal_points, domain = thermal_checks(data[6], peaks, blocks, data[3])
    thermal = domain["envolvente_termica_adoptada_pct"] / 100
    drift = max(q["deriva_pre_post_pct"] for q in blocks) / 100
    budgets, stress = trace_budgets(data[3], peaks, blocks, runs, thermal, drift)
    campaign_stress(runs, contrasts, stress)

    nominal = [q for q in budgets if q["rho_captura_referencia"] == 1 and q["distribucion"] == "rectangular"]
    residual = max(q["U_res_diferencial_k2_pct"] for q in nominal)
    # Combina dos escalas para comparar escenarios, no asigna distribución al sesgo de malla.
    # Se reporta además la suma lineal como sensibilidad unilateral.
    for peak in peaks:
        mesh = peak["incremento_local_pct"]
        peak.update(tipo="malla_curva_archivada", escala_residual_max_pct=residual, escenario_RSS_pct=math.hypot(residual, mesh),
                    escenario_suma_positiva_pct=residual + mesh)
    stats_columns = ("perfil", "contraste", "n_bloques", "delta_eta_media_pp",
                     "delta_IC95_inf_pp", "delta_IC95_sup_pp", "clase_t_base", "Shapiro_W",
                     "Shapiro_p", "bloques_mismo_signo", "bloques_positivos", "bloques_negativos",
                     "min_5blq_pp", "max_5blq_pp", "p_signos_bilateral",
                     "p_inversion_signos_bilateral", "p_inversion_alternativa_mayor",
                     "p_inversion_alternativa_menor", "bootstrap_percentil_inf_pp",
                     "bootstrap_percentil_sup_pp", "cota_GUM_S3_pp", "bloques_superan_cota_GUM",
                     *(f"delta_rep{k}_pp" for k in range(1, 6)))
    statistics = [{key: q[key] for key in stats_columns} for q in contrasts]
    direct = [{key: value for key, value in q.items()
               if key not in stats_columns or key in stats_columns[:7]} for q in contrasts]
    for q in direct:
        q.update({f"factor_rep{k}": factors[k] for k in range(1, 6)})
        block_rows = [b for b in blocks if b["perfil"] == q["perfil"]]
        q.update(ventanas_con_curva=sum(b["ventanas"] for b in block_rows if b["curvas_en_CSV4"]),
                 ventanas_escaladas=sum(b["ventanas"] for b in block_rows if not b["curvas_en_CSV4"]),
                 deriva_pre_post_min_pct=min(b["deriva_pre_post_pct"] for b in block_rows),
                 deriva_pre_post_max_pct=max(b["deriva_pre_post_pct"] for b in block_rows))
    files = [
        save("validacion_normalidad_noparametrica_20_contrastes.csv", statistics),
        save("validacion_compatibilidad_fluke_y_termica_M5.csv", checks + thermal_points + [domain]),
        save("descomposicion_cancelacion_vs_03pct_M5_M6.csv",
             budgets + peaks + [dict(tipo="covarianza_entre_controles", **q) for q in covariance]),
        save("validacion_libre_denominador_y_rep3_M6.csv", direct),
        save("sensibilidad_estres_GMPP_M6.csv", stress),
    ]
    verified = [q for q in contrasts if q["clase_t_base"]]
    by_profile = {profile: max((q for q in peaks if q["perfil"] == profile),
                               key=lambda q: q["incremento_local_pct"]) for profile in PROFILES}
    def span(rows, key):
        values = [q[key] for q in rows]
        return [min(values), max(values)]

    summary = dict(
        corridas=len(runs), bloques=len(blocks), contrastes=len(contrasts), curvas_medidas=len(peaks),
        ventanas_escaladas=sum(q["ventanas"] for q in blocks if not q["curvas_en_CSV4"]),
        factor_por_repeticion=factors, deriva_termica_observada_pct=domain["deriva_max_60s_pct"],
        dominio_transferencia_termica=domain,
        deriva_bloque_min_pct=min(q["deriva_pre_post_pct"] for q in blocks),
        shapiro_min_p=min(q["Shapiro_p"] for q in statistics),
        shapiro_p_mayor_igual_005=sum(q["Shapiro_p"] >= 0.05 for q in statistics),
        t95_sin_cero_signo_uniforme=sum(q["bloques_mismo_signo"] == "5/5" for q in verified),
        t95_sin_cero_p_exacto_bilateral=sorted({q["p_inversion_signos_bilateral"] for q in verified}),
        cota_GUM_contrastes_principales=[{key: q[key] for key in ("perfil", "contraste", "min_5blq_pp",
                                                                 "cota_GUM_S3_pp", "bloques_superan_cota_GUM")}
                                        for q in statistics if q["cota_GUM_S3_pp"]],
        fluke_pares_en_envolvente=sum(q["dentro_envolvente_V"] and q["dentro_envolvente_A"] for q in checks),
        fluke_pares_En_le_1=sum(q["compatible_En_en_ambas"] for q in checks),
        fluke_En_por_punto={q["punto"]: [q["En_V"], q["En_I"]] for q in checks},
        deriva_bloque_max_pct=100 * drift, abs_k2_pct=span(nominal, "U_abs_captura_k2_pct"),
        residual_k2_pct=span(nominal, "U_res_diferencial_k2_pct"),
        offset_comun_k2_pct=span(nominal, "U_res_offset_comun_k2_pct"),
        max_fluke_mV=1000 * max(abs(q["diferencia_V"]) for q in checks),
        max_fluke_mA=1000 * max(abs(q["diferencia_A"]) for q in checks),
        comparaciones_razon_coincidentes=sum(q["coincide_signo_y_clase_t"] for q in contrasts),
        contrastes_t95_sin_cero=len(verified),
        t95_sin_cero_mismo_signo_rep3=sum(q["rep3_mismo_signo"] for q in verified),
        t95_sin_cero_robustos_en_rango_de_factores=sum(
            q["sentido_t_certificado_en_rango"] == q["clase_t_base"] for q in verified),
        contrastes_cambio_signo_rep3=[(q["perfil"], q["contraste"]) for q in contrasts if not q["rep3_mismo_signo"]],
        p_min_signos=min(q["p_signos_bilateral"] for q in contrasts),
        p_min_inversion=min(q["p_inversion_signos_bilateral"] for q in contrasts),
        contrastes_bootstrap_sin_cero=sum(separation((q["bootstrap_percentil_inf_pp"], q["bootstrap_percentil_sup_pp"])) != 0
                                         for q in contrasts),
        max_cambio_eta_bloque_sin_escalado_pp=max(q["max_cambio_eta_al_usar_rep3_pp"] for q in blocks),
        max_cambio_delta_bloque_sin_escalado_pp=max(q["max_cambio_bloque_sin_escalado_pp"] for q in contrasts),
        max_cambio_delta_media_sin_escalado_pp=max(abs(q["cambio_media_sin_escalado_pp"]) for q in contrasts),
        clases_t_sin_escalado_conservadas=sum(q["clase_t_base"] == q["clase_t_sin_escalado"] for q in contrasts),
        malla_max_por_perfil={p: {key: q[key] for key in ("incremento_local_pct", "escenario_RSS_pct",
                                                         "escenario_suma_positiva_pct")} for p, q in by_profile.items()},
        paso_mediano_V=span(peaks, "paso_mediano_V"),
        estres={str(100 * b): dict(
            max_cambio_media_pp=max(abs(q["cambio_pp"]) for q in stress if q["tipo"] == "media" and abs(q["sesgo_rel_pct"]) == 100 * b),
            max_cambio_delta_pp=max(abs(q["cambio_pp"]) for q in stress if q["tipo"] == "contraste" and abs(q["sesgo_rel_pct"]) == 100 * b),
            max_eta_inst_pct=max(q["valor"] for q in stress if q["tipo"] == "traza" and abs(q["sesgo_rel_pct"]) == 100 * b),
            muestras_mayor_100=sum(q["n_muestras_mayor_100"] for q in stress
                                   if q["tipo"] == "traza" and abs(q["sesgo_rel_pct"]) == 100 * b))
                for b in STRESS})
    assert all(q["clase_t"] == next(x["clase_t_base"] for x in contrasts
                                   if x["perfil"] == q["perfil"] and x["contraste"] == q["algoritmo_o_contraste"])
               for q in stress if q["tipo"] == "contraste")
    after = {path.relative_to(ROOT).as_posix(): digest(path) for path in paths.values()}
    assert after == initial
    proof = dict(sha256_entradas_originales=initial, sha256_script=digest(Path(__file__)),
                 sha256_salidas={p.relative_to(ROOT).as_posix(): digest(p) for p in files},
                 entradas_originales_modificadas=0, scipy_version=scipy.__version__,
                 escalado_bloques=blocks,
                 hipotesis=dict(GUM="Linealización; k=2. Mitades de intervalo rectangulares o triangulares.",
                               ganancias_y_R_mitades=GAINS, offsets_absolutos_V_A=OFFSET_ABS,
                               offsets_diferenciales_supuestos_V_A=OFFSET_DIFF, mitad_LSB_V_A=HALF_LSB,
                               deriva_termica_mitad_rel=thermal, deriva_bloque_mitad_rel=drift,
                               diferencias="Las escalas Tipo B y los IC de cinco bloques se informan por separado.",
                               signos="Inversiones: 32 asignaciones con simetría bajo la nula o intercambiabilidad de etiquetas; se publican ambas direcciones unilaterales, sin selección de una dirección.",
                               fluke="Límite combinado aditivo; para En se expanden a k=2 los límites por instrumento como rectangulares e independientes. Rangos asumidos, sin certificado de calibración.",
                               offset="Offset fijo de bus, 7.5 mV según S3, multiplicado por la diferencia de sensibilidades. Se añade un cambio intrabloque hipotético de 2.5 mV y 1 mA y se modela la cuantización sin correlación.",
                               termica="Pruebas puntuales de duración y corriente frente a picos I-V y ocho trazas. No hay temperatura del shunt durante las 175 corridas.",
                               bootstrap="Percentiles empíricos exploratorios; 5^5 remuestreos ordenados.",
                               malla="Ajuste local en puntos medidos; RSS exploratoria; sin cobertura del máximo continuo.",
                               estres="Sesgo común en todos los denominadores, capturas fijas. 0.3% es una convención."),
                 resumen=summary)
    target = HERE / "validacion_hipotesis_M5_M6.json"
    target.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
