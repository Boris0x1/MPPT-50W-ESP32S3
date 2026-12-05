"""Reproduce NEW-1 from archived readings; never correct the historical CSVs.

Python 3, numpy, scipy and matplotlib. Run from any directory.
The inverse affine transform is a conditional sensitivity calculation, not a
retrospective accredited calibration. Aggregate energies do not identify offsets.
"""
from pathlib import Path
from collections import defaultdict
import csv
import hashlib
import itertools
import json
import math

import numpy as np
from scipy.stats import t as student

H = Path(__file__).resolve().parent
R = H.parents[2]
PROFILES = ("E1", "U2", "X1", "X3", "X5")
FINAL = "Combinación+ final"
PAIRS = (
    ("Meng V/I+", "Meng V/I original"),
    (FINAL, "P&O ajustado (h=0.004)"),
    (FINAL, "Sondeo previo"),
    (FINAL, "Combinación+ sin sondeo"),
)
CHANNELS = {
    "Tension_DC": dict(symbol="V", unit="V", lsb=0.00125, gain=0.001, offset=0.0075),
    "Corriente_DC": dict(symbol="I", unit="A", lsb=0.00025, gain=0.001, offset=0.001),
}
SOURCE_NAMES = {i: next((R / "datos").glob(f"{i}_*.csv")) for i in range(1, 9)}
NEW = H / "17_Caracterizacion_Instrumental_NEW1.csv"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, rows):
    assert rows, name
    with (H / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def dump(name, obj):
    (H / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def interval(values):
    a = np.asarray(values, dtype=float)
    m = float(a.mean())
    h = float(student.ppf(0.975, len(a)-1) * a.std(ddof=1) / math.sqrt(len(a)))
    return m, m-h, m+h


def classification(values):
    m, low, high = interval(values)
    return int(np.sign(m)), bool(low > 0 or high < 0)


def bounds(kind, x, cm_v=None):
    """Same summed manufacturer half-width convention as S3 section 6.3.

    These are conditional specification limits, not calibration uncertainties.
    For the new current sweep the simultaneous bus voltage is absent: bound
    CMRR over the declared 0--25 V domain instead of inventing a bus reading.
    """
    x = abs(x)
    if kind == "Tension_DC":
        return 0.001*x + 0.0075 + 0.00125/2, 0.0005*x + 0.010
    gi = max(abs((1+s*0.001)/(1+q*0.01)-1) for s, q in itertools.product((-1, 1), repeat=2))
    cm = (13.0 if cm_v is None else abs(cm_v-12.0)) * 10**(-126/20) / 0.01
    return x*gi + (0.001 + 0.00025/2 + cm)/0.99, 0.002*x + 0.020


def fit_channel(rows, kind):
    spec = CHANNELS[kind]
    x = np.array([float(q["valor_fluke87v"]) for q in rows])
    y = np.array([float(q["valor_ina226"]) for q in rows])
    X = np.column_stack((x, np.ones(len(x))))
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    residual = y-X@beta
    syx = float(np.sqrt(residual @ residual/(len(x)-2)))
    covariance = syx**2 * np.linalg.inv(X.T@X)
    e = y-x
    nonzero = x != 0
    return dict(
        canal=spec["symbol"], unidad=spec["unit"], n=len(rows),
        a=float(beta[0]), b=float(beta[1]),
        se_a=float(np.sqrt(covariance[0, 0])), se_b=float(np.sqrt(covariance[1, 1])),
        cov_a_b=float(covariance[0, 1]),
        R2=float(1 - residual@residual / ((y-y.mean())@(y-y.mean()))),
        s_yx=syx, residuo_linealidad_max_abs=float(np.abs(residual).max()),
        error_lectura_max_abs=float(np.abs(e).max()),
        error_lectura_max_rel_pct=float((100*np.abs(e[nonzero]/x[nonzero])).max()),
        x_min=float(x.min()), x_max=float(x.max()),
        lsb=spec["lsb"],
        error_cuantizacion_max=float(max(abs(float(q["raw_lsb_ina226"])*spec["lsb"]-float(q["valor_ina226"])) for q in rows)),
        error_identidad_diferencia_max=float(max(abs(float(q["error_absoluto"])-(float(q["valor_ina226"])-float(q["valor_fluke87v"]))) for q in rows)),
        error_identidad_relativo_max=float(max(abs(float(q["error_relativo_pct"])-100*(float(q["valor_ina226"])-float(q["valor_fluke87v"]))/float(q["valor_fluke87v"])) for q in rows if float(q["valor_fluke87v"]) != 0)),
        entradas_ols="Referencia tratada como fija; errores estándar condicionales, sin acreditar la referencia.",
    )


def point_summary(rows, kind):
    answer = []
    for idx in sorted({int(q["punto_idx"]) for q in rows}):
        part = [q for q in rows if int(q["punto_idx"]) == idx]
        x = np.array([float(q["valor_fluke87v"]) for q in part])
        y = np.array([float(q["valor_ina226"]) for q in part])
        d = y-x
        bi, bf = bounds(kind, float(x.mean()))
        uc = math.hypot(bi, bf)/math.sqrt(3)
        answer.append(dict(
            canal=CHANNELS[kind]["symbol"], punto_idx=idx,
            consigna_nominal=float(part[0]["consigna_nominal"]), n=len(part),
            referencia_media=float(x.mean()), INA_media=float(y.mean()),
            diferencia_media=float(d.mean()), DE_INA=float(y.std(ddof=1)),
            DE_referencia=float(x.std(ddof=1)), DE_diferencia=float(d.std(ddof=1)),
            u_A_media_INA=float(y.std(ddof=1)/math.sqrt(len(y))),
            u_A_media_referencia=float(x.std(ddof=1)/math.sqrt(len(x))),
            u_A_media_diferencia=float(d.std(ddof=1)/math.sqrt(len(d))),
            limite_INA=bi, limite_Fluke=bf, U_combinada_especificaciones_k2=2*uc,
            E_n_especificaciones=float(abs(d.mean())/(2*uc)),
            dentro_suma_limites=bool(abs(d.mean()) <= bi+bf),
            dentro_En_uno=bool(abs(d.mean()) <= 2*uc),
            modelo="Límites sumados por instrumento, rectangulares e independientes entre instrumentos; igual convención que S3; Tipo A informado aparte.",
        ))
    return answer


def gain_sensitivity(campaign, av, ai):
    by_key = {(q["perfil"], int(q["repeticion_independiente"]), q["algoritmo"]): q for q in campaign}
    A = np.array([float(q["E_PV_capturada_J"]) for q in campaign])
    B = np.array([float(q["E_GMPP_barrido_IV_J"]) for q in campaign])
    eta = 100*A/B
    groups = defaultdict(list)
    for j, q in enumerate(campaign):
        groups[q["perfil"], q["algoritmo"]].append(j)
    group0 = np.array([eta[ix].mean() for ix in groups.values()])
    baseline = []
    for profile in PROFILES:
        for aa, bb in PAIRS:
            qa = [by_key[profile, k, aa] for k in range(1, 6)]
            qb = [by_key[profile, k, bb] for k in range(1, 6)]
            ea = np.array([float(q["E_PV_capturada_J"]) for q in qa])
            eb = np.array([float(q["E_PV_capturada_J"]) for q in qb])
            ba = np.array([float(q["E_GMPP_barrido_IV_J"]) for q in qa])
            bbref = np.array([float(q["E_GMPP_barrido_IV_J"]) for q in qb])
            assert np.array_equal(ba, bbref), (profile, aa, bb)
            baseline.append((profile, aa, bb, ea, eb, ba))
    max_eta = max_group = max_delta = max_ratio = 0.0
    invariant = True
    for gv, gi in itertools.product(np.linspace(0.95, 1.05, 21), repeat=2):
        c = gv*gi
        new_eta = 100*(A*c)/(B*c)
        max_eta = max(max_eta, float(np.abs(new_eta-eta).max()))
        max_group = max(max_group, float(np.abs(np.array([new_eta[ix].mean() for ix in groups.values()])-group0).max()))
        for profile, aa, bb, ea, eb, ref in baseline:
            d0 = 100*(ea-eb)/ref
            d1 = 100*((ea*c)-(eb*c))/(ref*c)
            r0 = 100*(ea/eb-1)
            r1 = 100*((ea*c)/(eb*c)-1)
            max_delta = max(max_delta, float(np.abs(d0-d1).max()))
            max_ratio = max(max_ratio, float(np.abs(r0-r1).max()))
            invariant &= classification(d0) == classification(d1)
            invariant &= classification(r0) == classification(r1)
    c = 1/(av*ai)
    rows = []
    for profile, aa, bb, ea, eb, ref in baseline:
        d0, d1 = 100*(ea-eb)/ref, 100*((ea*c)-(eb*c))/(ref*c)
        rat0, rat1 = 100*(ea/eb-1), 100*((ea*c)/(eb*c)-1)
        dm, low, high = interval(d0)
        rm, rl, rh = interval(rat0)
        rows.append(dict(
            perfil=profile, A=aa, B=bb, n=5, delta_eta_pp=dm, IC95_inf_pp=low, IC95_sup_pp=high,
            razon_energias_pct=rm, IC95_razon_inf_pct=rl, IC95_razon_sup_pct=rh,
            delta_corregida_solo_ganancias_pp=float(d1.mean()),
            desplazamiento_solo_ganancias_pp=float(d1.mean()-dm),
            signo_e_IC95_invariantes=classification(d0) == classification(d1),
            razon_signo_e_IC95_invariantes=classification(rat0) == classification(rat1),
            correccion_afin_175_evaluable=False,
        ))
    return rows, dict(
        ganancias_por_canal=[0.95, 1.05], pares_ganancias=441, eficiencias=175, grupos=35,
        contrastes=20, razones_energia=20, error_max_eta_pp=max_eta,
        error_max_media_pp=max_group, error_max_diferencia_pp=max_delta,
        error_max_razon_pct=max_ratio, signo_y_IC95_invariantes=bool(invariant),
        contraste_solo_ganancias_invariantes=sum(q["signo_e_IC95_invariantes"] for q in rows),
        ganancia_inversa_OLS_comun=c,
        hipotesis="El mismo factor fijo multiplica numerador y denominador de cada cociente; no incluye offsets ni derivas variables.",
    )


def affine_traces(traces, iv, fits):
    av, bv = fits["V"]["a"], fits["V"]["b"]
    ai, bi = fits["I"]["a"], fits["I"]["b"]
    curves = defaultdict(list)
    for q in iv:
        curves[q["Perfil"], q["Ventana_Tiempo_s"]].append(q)
    peaks = defaultdict(list)
    peak_rows = []
    for (profile, win), rows in curves.items():
        v = np.array([float(q["V_barrido_V"]) for q in rows])
        i = np.array([float(q["I_barrido_A"]) for q in rows])
        p = np.array([float(q["P_calculada_W"]) for q in rows])
        pc = (p-bi*v-bv*i+bv*bi)/(av*ai)
        k, kc = int(p.argmax()), int(pc.argmax())
        peaks[profile].append((float(p[k]), float(pc[kc]), win))
        peak_rows.append(dict(perfil=profile, ventana=win, P_max_original_W=float(p[k]), P_max_afin_W=float(pc[kc]),
                              indice_pico_original=k, indice_pico_afin=kc, V_original_pico=float(v[k]),
                              I_original_pico=float(i[k]), pico_dentro_dominio_corriente=bool(i[k] <= fits["I"]["x_max"]),
                              curvas_sinteticas_generadas=False))
    cols = (
        ("P&O ajustado (h=0.004)", "PO_004", "PO_A", "PO"),
        ("Meng V/I+", "MengVI_Plus", "MengPlus_A", "MengPlus"),
        (FINAL, "Comb_Plus", "Comb_A", "Comb"),
        ("Combinación+ sin sondeo", "Comb_Plus_SinSondeo", "SinSondeo_A", "SinSondeo"),
    )
    output = []
    for profile in sorted({q["Perfil"] for q in traces}):
        part = [q for q in traces if q["Perfil"] == profile]
        t = np.array([float(q["t_rel_s"]) for q in part])
        ref = np.array([float(q["GMPP_barrido_IV_W"]) for q in part])
        ref_corr, mapping_error = [], 0.0
        for p in ref:
            original, corrected, win = min(peaks[profile], key=lambda z: abs(z[0]-p))
            mapping_error = max(mapping_error, abs(original-p))
            assert abs(original-p) < 1e-4, (profile, p, original)
            ref_corr.append(corrected)
        B0, B1 = float(np.trapezoid(ref, t)), float(np.trapezoid(ref_corr, t))
        for algo, vp, ip, ident in cols:
            v = np.array([float(q[f"V_{vp}_V"]) for q in part])
            i = np.array([float(q[f"I_{ip}"]) for q in part])
            p = np.array([float(q[f"P_{vp}_W"]) for q in part])
            # Use the archived power so the baseline is the published integral.
            pc = (p-bi*v-bv*i+bv*bi)/(av*ai)
            A0, A1 = float(np.trapezoid(p, t)), float(np.trapezoid(pc, t))
            eta0, eta1 = 100*A0/B0, 100*A1/B1
            output.append(dict(
                perfil=profile, algoritmo=algo, ensayo=part[0][f"ID_{ident}_CSV1"], repeticion=3,
                muestras=len(part), E_PV_original_J=A0, E_PV_afin_J=A1,
                E_GMPP_original_J=B0, E_GMPP_afin_J=B1,
                eta_original_pct=eta0, eta_afin_pct=eta1, desplazamiento_eta_pp=eta1-eta0,
                integral_V_dt=float(np.trapezoid(v, t)), integral_I_dt=float(np.trapezoid(i, t)),
                diferencia_mapeo_pico_max_W=mapping_error,
                muestras_fuera_dominio_V=int(np.count_nonzero((v<fits["V"]["x_min"]) | (v>fits["V"]["x_max"]))),
                muestras_fuera_dominio_I=int(np.count_nonzero((i<fits["I"]["x_min"]) | (i>fits["I"]["x_max"]))),
                hipotesis="Sensibilidad retrospectiva condicional: coeficientes posteriores transferibles y misma cadena para captura y barrido; no ajuste aplicado al original.",
            ))
    pairs = []
    for profile in ("X1", "X3"):
        by_algo = {q["algoritmo"]: q for q in output if q["perfil"] == profile}
        for bb in ("P&O ajustado (h=0.004)", "Combinación+ sin sondeo"):
            a, b = by_algo[FINAL], by_algo[bb]
            d0, d1 = a["eta_original_pct"]-b["eta_original_pct"], a["eta_afin_pct"]-b["eta_afin_pct"]
            pairs.append(dict(perfil=profile, A=FINAL, B=bb, repeticion=3, n_pares_disponibles=1,
                              delta_original_pp=d0, delta_afin_pp=d1, desplazamiento_delta_pp=d1-d0,
                              signo_invariante=bool(np.sign(d0)==np.sign(d1)),
                              IC95_afin_n5_evaluable=False))
    return output, pairs, peak_rows


def budget(fits, point_rows, thermal):
    """Keep mutually exclusive budgets separate: no manufacturer+OLS duplication."""
    out = []
    V, I = 18.25, 2.74
    def add(model, quantity, ident, source, typ, limit, distribution, divisor, u, sensitivity, unit, included, cancel, document):
        out.append(dict(
            modelo=model, magnitud=quantity, ID=ident, fuente=source, tipo=typ,
            valor_limite=limit, distribucion=distribution, divisor=divisor,
            incertidumbre_estandar=u, coeficiente_sensibilidad=sensitivity,
            aporte_estandar_salida=abs(u*sensitivity) if isinstance(u, (int, float)) and isinstance(sensitivity, (int, float)) else "", unidad_salida=unit,
            incluido_en_este_modelo=included, cancelacion_ganancia_estable_A_B=cancel,
            documento_fuente=document,
            regla_no_duplicacion="Cada modelo se evalúa por separado; las filas OLS y Fluke no entran al presupuesto físico histórico.",
        ))
    for kind, refval, other in (("Tension_DC", V, I), ("Corriente_DC", I, V)):
        spec = CHANNELS[kind]
        sym = spec["symbol"]
        entries = [(sym+"G", "Ganancia INA226", refval*0.001, math.sqrt(3), True),
                   (sym+"O", "Offset INA226", spec["offset"], math.sqrt(3), False),
                   (sym+"Q", "Cuantización INA226", spec["lsb"], math.sqrt(12), False)]
        if sym == "I":
            entries += [("IR", "Tolerancia fija R010 ±1 %", I*0.01, math.sqrt(3), True),
                        ("IT", "Envolvente térmica CSV 6: 0,051 %", I*0.00051, math.sqrt(3), False),
                        ("ICM", "Modo común: CMRR mínimo 126 dB referido a 12 V", abs(V-12)*10**(-126/20)/0.01, math.sqrt(3), False)]
        for ident, name, lim, div, cancel in entries:
            for quantity, sensitivity, unit in ((sym, 1, spec["unit"]), ("P_abs", other, "W")):
                add("primario_INA_R010_sin_Fluke", quantity, ident, name, "B", lim,
                    "rectangular" if div == math.sqrt(3) else "cuantización uniforme",
                    div, lim/div, sensitivity, unit, True, cancel, "TI INA226 SBOS547C; R010; CSV 6")
    for point in point_rows:
        sym = point["canal"]
        add("repetibilidad_complementaria_descriptiva", sym, f"{sym}A{point['punto_idx']}",
            "DE de diferencias pareadas / sqrt(5)", "A", point["DE_diferencia"], "muestral",
            math.sqrt(5), point["u_A_media_diferencia"], 1, CHANNELS["Tension_DC" if sym=="V" else "Corriente_DC"]["unit"],
            True, False, "CSV 17; cinco repeticiones por punto. No sumar a s_yx del mismo ajuste.")
        add("repetibilidad_lectura_INA_descriptiva_NO_suma", sym, f"{sym}Y{point['punto_idx']}",
            "DE de lectura INA / sqrt(5)", "A", point["DE_INA"], "muestral",
            math.sqrt(5), point["u_A_media_INA"], 1, CHANNELS["Tension_DC" if sym=="V" else "Corriente_DC"]["unit"],
            False, False, "CSV 17; variación del canal en cada consigna, distinta de la dispersión de diferencias pareadas. No añadir a s_yx.")
    for ident, name, limit in (("SHUNT_T", "Envolvente térmica relativa CSV 6", .00051),
                               ("PREPOST", "Deriva pre/post máxima CSV 7", .0013)):
        add("residuos_relativos_NO_suma_con_03pct", "eta_E", ident, name, "B", limit,
            "rectangular", math.sqrt(3), limit/math.sqrt(3), 100, "pp para eta=100 %",
            True, False, "CSV 6 / CSV 7; fuentes residuales, sin duplicarlas con la convención GMPP.")
    for sym, value in (("V", V), ("I", I)):
        f = fits[sym]
        a, b = f["a"], f["b"]
        y = a*value+b
        ca, cb = -(y-b)/a**2, -1/a
        var = ca**2*f["se_a"]**2 + cb**2*f["se_b"]**2 + 2*ca*cb*f["cov_a_b"]
        ufit = math.sqrt(max(0, var))
        bf = (0.0005*value+0.010) if sym=="V" else (0.002*value+0.020)
        unit = "V" if sym=="V" else "A"
        add("alternativo_OLS_condicional_NO_primario", sym, sym+"OLS", "Ganancia y offset OLS con cov(a,b)", "A",
            "Matriz de covarianza OLS, 43 grados de libertad", "OLS condicional", 1, ufit, 1, unit,
            True, False, "ajustes_lineales_NEW1.csv; NO suma de tolerancias de ganancia INA/R010")
        add("alternativo_OLS_condicional_NO_primario", sym, sym+"SYX", "Dispersión de predicción de una lectura nueva", "A",
            f["s_yx"], "dispersión residual", 1, f["s_yx"]/a, 1, unit, True, False,
            "s_yx contiene dispersión y cuantización observadas: NO añadir Tipo A ni otro LSB")
        add("alternativo_OLS_condicional_NO_primario", sym, sym+"F", "Exactitud nominal Fluke, persistente", "B",
            bf, "rectangular, bajo condiciones del manual", math.sqrt(3), bf/math.sqrt(3), 1, unit, True, True,
            "Manual Fluke 87V: no certificado individual; no división adicional por sqrt(45)")
        for q in list(out):
            if q["modelo"] == "alternativo_OLS_condicional_NO_primario" and q["magnitud"] == sym:
                power = dict(q, magnitud="P_abs", coeficiente_sensibilidad=I if sym=="V" else V,
                             unidad_salida="W")
                power["aporte_estandar_salida"] = power["incertidumbre_estandar"]*power["coeficiente_sensibilidad"]
                out.append(power)
    add("parametro_fisico_documentado_NO_suma", "R_shunt", "R010", "Tolerancia nominal del shunt", "B",
        0.01*0.01, "rectangular", math.sqrt(3), 0.01*0.01/math.sqrt(3), 1, "ohm",
        False, True, "R010=0,01 ohm ±1 %; la contribución está ya incluida en IR del modelo primario.")
    for quantity in ("eta_E", "E_A/E_B"):
        add("cociente_solo_ganancias_comunes", quantity, "CANCEL", "Ganancias estables comunes a ambas energías", "B",
            "a_V*a_I común", "hipótesis explícita de factor común", 1, 0, 1, "pp" if quantity=="eta_E" else "1",
            True, True, "CSV 1; sensibilidad_ganancias_20_contrastes_NEW1.csv")
        add("cociente_offsets_solo_8_trazas", quantity, "OFF", "Offsets afines no se cancelan en general", "A/B",
            "requiere integral V dt e integral I dt de ambas energías", "sensibilidad condicional, no cota universal",
            "", "", "", "pp" if quantity=="eta_E" else "1", False, False, "sensibilidad_afin_8_trazas_NEW1.csv")
    add("convencion_GMPP_separada", "eta_E", "REF", "Referencia adoptada 0,30 % (k=2)", "B",
        0.003, "convención metodológica", 2, 0.0015, 100, "pp por eta=100 %",
        True, False, "S3/F28; NO sumar de nuevo el presupuesto instrumental ya cubierto por esta convención")
    for quantity in ("V", "I", "P_abs", "eta_E"):
        for sym in ("V", "I"):
            f = fits[sym]
            add("parametros_OLS_documentados_NO_suma", quantity, sym+"a", "Ganancia OLS "+sym, "A",
                f["a"], "OLS condicional", 1, f["se_a"], "derivada conjunta con cov(a,b)", "1", False, True,
                "ajustes_lineales_NEW1.csv")
            add("parametros_OLS_documentados_NO_suma", quantity, sym+"b", "Offset OLS "+sym, "A",
                f["b"], "OLS condicional", 1, f["se_b"], "derivada conjunta con cov(a,b)", "V" if sym=="V" else "A", False, False,
                "ajustes_lineales_NEW1.csv")
    write("presupuesto_incertidumbre_NEW1.csv", out)
    pv = sum(float(q["aporte_estandar_salida"])**2 for q in out if q["modelo"]=="primario_INA_R010_sin_Fluke" and q["magnitud"]=="P_abs")
    primary = dict(V_operacion=V, I_operacion=I, P_operacion_W=V*I,
                   U_abs_potencia_k2_pct=200*math.sqrt(pv)/(V*I),
                   cov_V_I_primario=0, alcance="Ejemplo nominal; independencia entre fuentes declarada; sistemáticos persistentes, sin reducción por N.")
    alt_u = {}
    for sym in ("V", "I"):
        alt_u[sym] = math.sqrt(sum(float(q["aporte_estandar_salida"])**2 for q in out if q["modelo"]=="alternativo_OLS_condicional_NO_primario" and q["magnitud"]==sym))
    alternative = dict(uV=alt_u["V"], uI=alt_u["I"],
                       U_abs_potencia_k2_pct_rho0=200*math.hypot(I*alt_u["V"], V*alt_u["I"])/(V*I),
                       U_abs_potencia_k2_pct_cota_rho1=200*(I*alt_u["V"]+V*alt_u["I"])/(V*I),
                       alcance="Escenario alternativo condicionado a exactitud nominal del Fluke y transferibilidad del ajuste posterior. No sustituye al primario ni certifica cobertura.")
    return out, primary, alternative


def figure(rows, fits):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "pdf.fonttype": 42})
    fig, axes = plt.subplots(2, 2, figsize=(8.0, 5.1), gridspec_kw={"height_ratios": [2, 1]}, layout="constrained")
    for j, kind in enumerate(CHANNELS):
        p = [q for q in rows if q["magnitud"]==kind]
        x = np.array([float(q["valor_fluke87v"]) for q in p])
        y = np.array([float(q["valor_ina226"]) for q in p])
        f = fits[CHANNELS[kind]["symbol"]]
        unit = CHANNELS[kind]["unit"]
        xx = np.linspace(0, max(x), 200)
        axes[0, j].plot(xx, xx, color="#999999", lw=1, ls="--", label="Identidad")
        axes[0, j].scatter(x, y, s=16, alpha=0.75, color="#12617b", label="Lecturas archivadas")
        axes[0, j].plot(xx, f["a"]*xx+f["b"], color="#b9572b", lw=1.2, label="Ajuste OLS")
        axes[0, j].set(xlabel=f"Fluke 87V ({unit})", ylabel=f"INA226 ({unit})",
                       title="(a) Tensión" if j==0 else "(b) Corriente")
        axes[0, j].legend(fontsize=7, loc="upper left", frameon=False)
        axes[1, j].axhline(0, color="#666666", lw=0.8)
        axes[1, j].scatter(x, 1000*(y-f["a"]*x-f["b"]), s=16, alpha=0.75, color="#12617b")
        axes[1, j].set(xlabel=f"Fluke 87V ({unit})", ylabel="Residuo OLS (mV)" if j==0 else "Residuo OLS (mA)")
        for ax in axes[:, j]:
            ax.grid(alpha=0.18)
            ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(H/"fig_caracterizacion_NEW1.pdf", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(H/"fig_caracterizacion_NEW1.png", dpi=300)
    plt.close(fig)


def latex_tables(results):
    """Only derived tables: the historical reconciled numerical tables are intact."""
    def n(value, digits=6):
        return f"{value:.{digits}f}".replace(".", "{,}")
    fits = results["ajustes"]
    lines = [
        r"\begin{table}[H]\centering\small",
        r"\caption{Caracterización complementaria posterior (CSV 17): ajuste INA226 $=a\,x_F+b$. Los errores estándar OLS son condicionales a la referencia tratada como fija. El offset, $s_{yx}$ y el residuo se expresan en mV para tensión y mA para corriente.}\label{tab:s3_NEW1_ajustes}",
        r"\setlength{\tabcolsep}{4pt}\begin{tabular}{lrrrrr}\toprule",
        r"Canal & $a\pm\mathrm{SE}(a)$ & $b\pm\mathrm{SE}(b)$ & $R^2$ & $s_{yx}$ & $\max|r|$\\\midrule",
    ]
    for sym, name in (("V", "Tensión"), ("I", "Corriente")):
        f = fits[sym]
        lines.append(name+" & $"+n(f["a"],8)+r"\pm"+n(f["se_a"],8)+"$ & $"+
                     n(1000*f["b"],4)+r"\pm"+n(1000*f["se_b"],4)+"$ & $"+
                     n(f["R2"],9)+"$ & $"+n(1000*f["s_yx"],4)+"$ & $"+
                     n(1000*f["residuo_linealidad_max_abs"],4)+r"$\\")
    lines += [r"\bottomrule\end{tabular}\end{table}"]
    (H/"tabla_ajustes_NEW1.tex").write_text("\n".join(lines)+"\n", encoding="utf-8")
    primary, alt = results["presupuesto_primario_ejemplo"], results["presupuesto_alternativo_OLS_ejemplo"]
    lines = [
        r"\begin{table}[H]\centering\small",
        r"\caption{Modelos separados del presupuesto complementario NEW-1. Las escalas de potencia corresponden al ejemplo de 18,25 V y 2,74 A, $k=2$. Las filas no se suman entre sí.}\label{tab:s3_NEW1_presupuesto}",
        r"\begin{tabular}{@{}p{5.0cm}p{3.1cm}p{6.5cm}@{}}\toprule",
        r"Modelo / magnitud & Resultado & Interpretación\\\midrule",
        r"Primario INA226--R010; potencia & $"+n(primary["U_abs_potencia_k2_pct"],4)+r"\%$ & Límites nominales y envolvente térmica; sin Fluke ni ajuste OLS.\\[3pt]",
        r"Alternativo OLS/Fluke; potencia & $"+n(alt["U_abs_potencia_k2_pct_rho0"],4)+r"\%$ / $"+n(alt["U_abs_potencia_k2_pct_cota_rho1"],4)+r"\%$ & $\rho_{VI}=0$ / cota $\rho_{VI}=1$; condicionado al manual y a la transferencia posterior.\\[3pt]",
        r"Convención GMPP relativa & $0{,}30\%$ & Hipótesis metodológica; separada de los modelos absolutos.\\[3pt]",
        r"Ganancias fijas comunes; $\eta_E$ & $<10^{-12}$ pp & 175 eficiencias y 20 contrastes invariantes; no incluye offsets.\\[3pt]",
        r"Sensibilidad afín; ocho trazas & $"+n(results["sensibilidad_afin"]["max_desplazamiento_eta_pp"],6)+r"$ pp & Cambio máximo de $\eta_E$, condicionado a transferir los coeficientes posteriores.\\[3pt]",
        r"Sensibilidad afín; cuatro pares & $"+n(results["sensibilidad_afin"]["max_desplazamiento_delta_pp_rep3"],6)+r"$ pp & Cambio máximo de $\Delta\eta_E$ en repetición 3; sin IC95 afín con $n=5$.\\",
        r"\bottomrule\end{tabular}\end{table}",
    ]
    (H/"tabla_presupuesto_NEW1.tex").write_text("\n".join(lines)+"\n", encoding="utf-8")


def main():
    inputs = [NEW, *SOURCE_NAMES.values(), H/"procedencia_NEW1.json"]
    before = {p.relative_to(R).as_posix(): sha(p) for p in inputs}
    records, campaign, traces, iv = read(NEW), read(SOURCE_NAMES[1]), read(SOURCE_NAMES[3]), read(SOURCE_NAMES[4])
    assert len(records)==90 and len(campaign)==175 and len(iv)==1500
    fits, points = {}, []
    for kind in CHANNELS:
        rows = [q for q in records if q["magnitud"]==kind]
        assert len(rows)==45
        f = fit_channel(rows, kind)
        fits[f["canal"]] = f
        points += point_summary(rows, kind)
    write("ajustes_lineales_NEW1.csv", list(fits.values()))
    write("repetibilidad_18_puntos_NEW1.csv", points)
    historical = []
    for q in read(SOURCE_NAMES[5]):
        v, i = float(q["V_Multimetro_Fluke87V_V"]), float(q["I_Multimetro_Fluke87V_A"])
        dv, di = abs(float(q["V_INA226_ESP32_V"])-v), abs(float(q["I_INA226_ESP32_A"])-i)
        vi, vf = bounds("Tension_DC", v)
        ii, iff = bounds("Corriente_DC", i, v)
        historical.append(dict(punto=q["Punto_Prueba"], V_F=v, I_F=i, diferencia_abs_V=dv, diferencia_abs_I=di,
                               E_n_V=dv/(2*math.hypot(vi, vf)/math.sqrt(3)),
                               E_n_I=di/(2*math.hypot(ii, iff)/math.sqrt(3)),
                               dentro_suma_limites=bool(dv<=vi+vf and di<=ii+iff)))
    write("compatibilidad_4_puntos_historicos_NEW1.csv", historical)
    grow, gsummary = gain_sensitivity(campaign, fits["V"]["a"], fits["I"]["a"])
    write("sensibilidad_ganancias_20_contrastes_NEW1.csv", grow)
    affine, pairs, peaks = affine_traces(traces, iv, fits)
    write("sensibilidad_afin_8_trazas_NEW1.csv", affine)
    write("sensibilidad_afin_4_pares_rep3_NEW1.csv", pairs)
    write("sensibilidad_afin_15_picos_NEW1.csv", peaks)
    thermal = read(SOURCE_NAMES[6])
    budget_rows, primary, alternative = budget(fits, points, thermal)
    figure(records, fits)
    results = dict(
        naturaleza="Caracterización instrumental complementaria posterior; no calibración contemporánea acreditada.",
        fecha_mediciones_declarada=[records[0]["fecha_hora_utc5"], records[-1]["fecha_hora_utc5"]],
        certificado_acreditado_fluke_archivado=False, serie_fluke_archivada=False,
        filas=len(records), puntos_nominales=18, repeticiones_por_punto=5,
        ajustes=fits, puntos_En_menor_igual_uno=sum(q["dentro_En_uno"] for q in points),
        E_n_max=max(q["E_n_especificaciones"] for q in points),
        E_n_modelo="Cociente con k=2 calculado bajo límites nominales rectangulares, no En de certificados de calibración.",
        termica=dict(max_6s_pct=max(float(q["Deriva_Relativa_Ensayo_pct"]) for q in thermal if float(q["Duracion_Pulso_s"])==6),
                     max_60s_pct=max(float(q["Deriva_Relativa_Ensayo_pct"]) for q in thermal if float(q["Duracion_Pulso_s"])==60),
                     envolvente_adoptada_pct=0.051),
        historico=historical, ganancias=gsummary, presupuesto_primario_ejemplo=primary,
        presupuesto_alternativo_OLS_ejemplo=alternative,
        sensibilidad_afin=dict(
            trazas_completas=len(affine), corridas_resumidas_no_identificables=175-len(affine),
            curvas_referencia_evaluadas=len(peaks), pares_rep3_evaluables=len(pairs),
            pares_rep3_con_signo_invariante=sum(q["signo_invariante"] for q in pairs),
            max_desplazamiento_eta_pp=max(abs(q["desplazamiento_eta_pp"]) for q in affine),
            max_desplazamiento_delta_pp_rep3=max(abs(q["desplazamiento_delta_pp"]) for q in pairs),
            IC95_afin_20_contrastes_no_identificable=True,
            muestras_fuera_dominio_fit=sum(q["muestras_fuera_dominio_V"]+q["muestras_fuera_dominio_I"] for q in affine),
            picos_fuera_dominio_I=sum(not q["pico_dentro_dominio_corriente"] for q in peaks),
            formula="E_corr=(E-b_I*integral(V dt)-b_V*integral(I dt)+b_V*b_I*T)/(a_V*a_I)",
            alcance="Solo ocho trazas y quince curvas originales; coeficientes posteriores supuestos transferibles. Cuatro diferencias de repetición 3 no permiten IC95 pareado con n=5.",
        ),
        condiciones_y_limites=[
            "Las columnas error_absoluto contienen diferencias con signo; el error relativo es indefinido en referencia cero.",
            "OLS trata x como fijo; se conservan se_a, se_b y cov(a,b). La incertidumbre del Fluke no desaparece al aumentar repeticiones.",
            "Especificaciones Fluke condicionales al manual (incluido estado de calibración no acreditado en el archivo). No se demuestra cobertura física ni trazabilidad acreditada.",
            "La condición de corriente nula del barrido de tensión fue declarada por el usuario y no medida simultáneamente en CSV 17. No se establece la causa del punto histórico de 5,01 V.",
            "El presupuesto físico histórico INA226–R010 no usa CSV 5 ni CSV 17. El escenario OLS se muestra separado, sin sumar de nuevo tolerancias ya absorbidas por el ajuste.",
            "Las ganancias fijas comunes se cancelan; los offsets no. No se afirma invariancia afín de los veinte IC95 históricos.",
        ],
        fuentes_sha256=before, originales_modificados=0,
    )
    assert before == {p.relative_to(R).as_posix(): sha(p) for p in inputs}
    dump("resultados_caracterizacion_NEW1.json", results)
    latex_tables(results)
    print(json.dumps({k: results[k] for k in ("filas", "puntos_En_menor_igual_uno", "E_n_max", "ajustes", "sensibilidad_afin")}, ensure_ascii=False))
    return results


if __name__ == "__main__":
    main()
