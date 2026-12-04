"""Verifica M3 leyendo la campaña, F26 y los MAT conservados; no mide ni simula.

Python >=3.10, NumPy y SciPy. Desde la raíz del repositorio:
python validacion_experimental/campana_175_revision/verificar_cumplimiento_M3.py
Solo escribe matriz_cumplimiento_M3.csv, informe_verificacion_M3.json e
INFORME_VERIFICACION_M3.md. Los datos originales y sus salvedades se conservan.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal, localcontext
from pathlib import Path

import numpy as np
import scipy
from scipy.io import loadmat
from scipy.stats import t as student

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
F26 = ROOT / "validacion_experimental/bitacora_ejecucion"
FW = ROOT / "firmware/MPPT_ESP32-S3_7_algoritmos"
EXT = ROOT / "simulacion_unificada/mejora_control"
PROFILES = ["E1", "U2", "X1", "X3", "X5"]
FULL = "Combinación+ final"
WITHOUT = "Combinación+ sin sondeo"
PROBE = "Sondeo previo"
MAP = [
    ("P&O ajustado (h=0.004)", "P&O", "PO"),
    ("INC ajustado (h=0.004)", "INC", "INC"),
    ("Meng V/I original", "Meng V/I", "MENG_VI"),
    ("Meng V/I+", "Adaptive Meng", "ADAPTIVE_MENG"),
    (PROBE, "P&O with probing", "PO_WITH_PROBING"),
    (FULL, "Adaptive Meng with probing", "ADAPTIVE_MENG_WITH_PROBING"),
    (WITHOUT, "Adaptive Meng without periodic probing", "ADAPTIVE_MENG_WITHOUT_PERIODIC_PROBING"),
]
NAMES = {a: b for a, b, _ in MAP}
TOL = 1.5e-6
checks, sources = [], {}
stats, individual, groups_out, pairs, probe_contrasts, traces_out, numerical = {}, [], [], [], [], [], []
rounding_diagnostics = []


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rel(path):
    return path.relative_to(ROOT).as_posix()


def resolve(base, name):
    path = (base / name.replace("\\", "/")).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError("Ruta fuera del repositorio: " + name)
    return path


def check(req, ident, ok, detail=None):
    checks.append(dict(requisito=req, criterio=ident, aprobado=bool(ok), detalle=detail))


def track(path, expected=None):
    name = rel(path)
    digest = sha(path)
    sources.setdefault(name, dict(sha256_antes=digest, bytes=path.stat().st_size))
    if expected is not None:
        check("GLOBAL", "SHA256:" + name, digest == expected,
              dict(esperado=expected, obtenido=digest))
    return digest


def read_csv(path):
    track(path)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def read_json(path):
    track(path)
    return json.loads(path.read_text(encoding="utf-8-sig"))


def text(path):
    track(path)
    return path.read_text(encoding="utf-8-sig")


def close(a, b, tol=TOL):
    return math.isfinite(float(a)) and abs(float(a) - float(b)) <= tol


def eta(row):
    return 100 * float(row["E_PV_capturada_J"]) / float(row["E_GMPP_barrido_IV_J"])


def rounding_check(row):
    """Compatibilidad de cifras impresas; no supone una nueva medición.

    Se modela cada valor impreso de E_PV y eta por media unidad del último
    decimal conservado. E_GMPP es la asignación exacta de bloque en CSV7.
    La intersección acredita compatibilidad aritmética de redondeo, no la
    identidad de valores previos a la exportación ni exactitud instrumental.
    """
    with localcontext() as context:
        context.prec = 40
        power_energy = Decimal(row["E_PV_capturada_J"])
        reference = Decimal(row["E_GMPP_barrido_IV_J"])
        reported = Decimal(row["eta_E_pct"])
        half_energy = Decimal(1).scaleb(power_energy.as_tuple().exponent) / 2
        half_eta = Decimal(1).scaleb(reported.as_tuple().exponent) / 2
        low = 100 * (power_energy-half_energy) / reference
        high = 100 * (power_energy+half_energy) / reference
        compatible = reported+half_eta >= low and reported-half_eta <= high
        residual = abs(100*power_energy/reference-reported)
        return dict(ensayo_id=row["ensayo_id"], discrepancia_pp=float(residual),
                    cumple_umbral_fijo_1_5e_6=residual <= Decimal("0.0000015"),
                    compatible_redondeo=compatible,
                    semiancho_E_PV_impresa_J=str(half_energy),
                    semiancho_eta_impresa_pp=str(half_eta),
                    intervalo_cociente_impreso_pct=[str(low), str(high)],
                    intervalo_eta_impresa_pct=[str(reported-half_eta), str(reported+half_eta)])


def parameter_fields(value):
    return {k: float(v) for k, v in re.findall(r"([A-Za-z_]+)=([0-9.]+)", value)}


def mean_ci(values):
    avg = statistics.mean(values)
    sd = statistics.stdev(values)
    margin = float(student.ppf(.975, len(values) - 1)) * sd / math.sqrt(len(values))
    return dict(media=avg, DE=sd, IC95_semiancho=margin, IC95_inferior=avg-margin, IC95_superior=avg+margin)


def run():
    campaign = read_csv(HERE / "datos/1_Campana_175_Corridas.csv")
    supplied = read_csv(HERE / "datos/2_Tabla_Estadistica.csv")
    raw_traces = read_csv(HERE / "datos/3_Trazas_X1_X3_5002_Muestras.csv")
    curves = read_csv(HERE / "datos/4_Curvas_IV_1500_Puntos.csv")
    sweeps = read_csv(ROOT / "validacion_experimental/observacion_5/7_Registro_Procedimiento_Barridos_GMPP_por_Bloque.csv")
    log = read_csv(ROOT / "datos/8_Bitacora_Ejecucion_Firmware_175_Corridas-v2.csv")
    corrected = read_csv(HERE / "metricas_recuperacion_rectificadas.csv")
    trace_map = read_csv(HERE / "correspondencia_trazas.csv")
    comparison = read_csv(HERE / "comparacion_simulacion_experimentacion.csv")
    id_map = read_csv(F26 / "correspondencia_ids_firmware.csv")
    params = {q["name"]: q for q in read_json(ROOT / "reproducibilidad/configuracion/PARAMETROS_CONTROLADORES.json")}
    git = read_json(F26 / "referencia_git_verificada.json")
    provenance = read_json(F26 / "procedencia_bitacora.json")
    for q in read_json(HERE / "fuentes.json"):
        track(resolve(HERE, q["copia"]), q["sha256"])
        track(resolve(HERE, q["fuente"]), q["sha256"])
    track(ROOT / "datos/8_Bitacora_Ejecucion_Firmware_175_Corridas-v2.csv", provenance["sha256"])
    ids = {q["ensayo_id"]: q for q in campaign}
    by_log = {q["ensayo_id"]: q for q in log}
    grouped, blocked = defaultdict(list), defaultdict(list)
    for q in campaign:
        grouped[q["perfil"], q["algoritmo"]].append(q)
        blocked[q["perfil"], int(q["repeticion_independiente"])].append(q)
    check("M3.c", "175_identificadores_unicos", len(ids) == len(campaign) == len(by_log) == len(log) == 175)
    check("M3.c", "mismos_identificadores_F26", set(ids) == set(by_log))
    check("M3.c", "35_grupos_completos", len(grouped) == len(supplied) == 35
          and set(grouped) == {(p, a) for p in PROFILES for a in NAMES}
          and all(len(v) == 5 and {int(q["repeticion_independiente"]) for q in v} == set(range(1, 6)) for v in grouped.values()))
    check("M3.c", "25_bloques_balanceados", len(blocked) == len(sweeps) == 25
          and all(len(v) == 7 and {q["algoritmo"] for q in v} == set(NAMES) for v in blocked.values()))
    sweep_map = {(q["Perfil"], int(q["Bloque_Repeticion"])): q for q in sweeps}
    summary_map = {(q["Perfil"], q["Algoritmo"]): q for q in supplied}
    check("M3.c", "claves_unicas_CSV2_CSV7", len(summary_map) == 35 and len(sweep_map) == 25)
    energy_errors, stat_errors = [], defaultdict(list)
    fields = [("perfil", "perfil"), ("bloque_repeticion", "repeticion_independiente"),
              ("algoritmo_csv1", "algoritmo"), ("Temp_panel_C", "Temp_panel_C"),
              ("E_GMPP_barrido_IV_J", "E_GMPP_barrido_IV_J"), ("E_PV_capturada_J", "E_PV_capturada_J"),
              ("eta_E_pct", "eta_E_pct"), ("exploraciones_iniciadas", "exploraciones_iniciadas"),
              ("estado_final_controlador", "estado_final_controlador"), ("tau_95_s_csv1", "tau_95_s")]
    for q in campaign:
        uid = q["ensayo_id"]
        b = by_log[uid]
        value = eta(q)
        rounding = rounding_check(q)
        if not rounding["cumple_umbral_fijo_1_5e_6"]:
            rounding_diagnostics.append(rounding)
        energy_errors.append(abs(value - float(q["eta_E_pct"])))
        # Criterio confirmado por el autor: umbral fijo o, para sus excesos,
        # compatibilidad de intervalos de las cifras impresas. Los cuatro
        # excesos del umbral no se borran ni se califican como inferiores a él.
        check("M3.c", "eta_E:" + uid,
              rounding["cumple_umbral_fijo_1_5e_6"] or rounding["compatible_redondeo"],
              dict(discrepancia_pp=rounding["discrepancia_pp"],
                   cumple_umbral_fijo=rounding["cumple_umbral_fijo_1_5e_6"],
                   criterio="Umbral fijo" if rounding["cumple_umbral_fijo_1_5e_6"] else "Compatibilidad aritmética de redondeo"))
        check("M3.c", "cruce_F26:" + uid, all(b[a] == q[c] for a, c in fields)
              and b["algoritmo_manuscrito"] == NAMES[q["algoritmo"]]
              and b["bloque_id"] == f'BLK-{q["perfil"]}-R{q["repeticion_independiente"]}')
        individual.append(dict(ensayo_id=uid, perfil=q["perfil"], algoritmo=NAMES[q["algoritmo"]],
                               repeticion=int(q["repeticion_independiente"]), eta_E_recalculada_pct=value,
                               eta_E_original_pct=float(q["eta_E_pct"]), bloque_id=b["bloque_id"],
                               cumple_umbral_fijo=rounding["cumple_umbral_fijo_1_5e_6"]))
    for key, rows in sorted(grouped.items()):
        s = summary_map[key]
        values = [eta(q) for q in rows]
        energies = [float(q["E_PV_capturada_J"]) for q in rows]
        z = mean_ci(values)
        computed = dict(eta_E_Media_pct=z["media"], eta_E_SD_pct=z["DE"], eta_E_IC95_pp=z["IC95_semiancho"],
                        E_PV_Media_J=statistics.mean(energies), E_PV_SD_J=statistics.stdev(energies))
        differences = {k: abs(value-float(s[k])) for k, value in computed.items()}
        for k, v in differences.items():
            stat_errors[k].append(v)
        check("M3.c", "estadisticas:" + "/".join(key), int(s["N_repeticiones"]) == 5
              and all(v <= TOL for v in differences.values()), differences)
        groups_out.append(dict(perfil=key[0], algoritmo=NAMES[key[1]], n=5,
                               **computed, discrepancias_CSV2=differences))
    for key, rows in sorted(blocked.items()):
        s = sweep_map[key]
        logs = [by_log[q["ensayo_id"]] for q in rows]
        check("M3.c", "denominador_compartido:" + str(key),
              len({q["E_GMPP_barrido_IV_J"] for q in rows}) == 1
              and all(float(q["E_GMPP_barrido_IV_J"]) == float(s["E_GMPP_Asignada_Bloque_J"]) for q in rows))
        check("M3.c", "secuencia_y_ambiente:" + str(key),
              {int(q["orden_aleatorizado_en_bloque"]) for q in logs} == set(range(1, 8))
              and min(float(q["Temp_panel_C"]) for q in rows) == float(s["Temp_Corridas_Min_C"])
              and max(float(q["Temp_panel_C"]) for q in rows) == float(s["Temp_Corridas_Max_C"])
              and all(float(q["Temp_Barrido_Pre_C"]) == float(s["Temp_Barrido_Pre_C"])
                      and float(q["Temp_Barrido_Post_C"]) == float(s["Temp_Barrido_Post_C"])
                      and float(q["Deriva_Pre_Post_Bloque_pct"]) == float(s["Deriva_Pre_Post_Barrido_pct"]) for q in logs))
        ordered = sorted(logs, key=lambda q: int(q["orden_aleatorizado_en_bloque"]))
        check("M3.c", "tiempos_sin_solapamiento:" + str(key),
              all(datetime.fromisoformat(a["fecha_hora_fin_utc5"]) <= datetime.fromisoformat(b["fecha_hora_inicio_utc5"])
                  for a, b in zip(ordered, ordered[1:])))
    serial_text = text(FW / "main/mppt_control.h")
    kinds_text = text(FW / "components/mppt/include/mppt.h")
    hw = text(FW / "main/mppt_config.h")
    serial = {k: int(v) for k, v in re.findall(r"\b(MODE_\w+)\s*=\s*(\d+)", serial_text)}
    internal = {k: int(v) for k, v in re.findall(r"\b(MPPT_\w+)\s*=\s*(\d+)", kinds_text)}
    d2_text = text(ROOT / "secciones/09_trazabilidad_archivos.tex").split(r"\label{tab:ids_bitacora}", 1)[1]
    d2 = {name.replace(r"\&", "&"): tuple(map(int, (a, b, c)))
          for name, a, b, c in re.findall(r"(?m)^(.+?) & (\d+) & (\d+) & (\d+)", d2_text)}
    mapping = {q["algoritmo"]: q for q in id_map}
    for catalogue, (original, name, token) in enumerate(MAP, 1):
        rows = [q for q in log if q["algoritmo_manuscrito"] == name]
        p = params[name]
        cfg = p["config"]
        sid, kind = serial["MODE_" + token], internal["MPPT_" + token]
        m = mapping[name]
        check("M3.c", "identificadores_y_D2:" + name, len(rows) == 25 and sid - 2 == kind
              and all(q["algoritmo_csv1"] == original and int(q["modo_firmware_id"]) == catalogue for q in rows)
              and tuple(int(m[k]) for k in ["id_catalogo_csv8", "id_serie_firmware", "indice_interno_mppt_kind"]) == (catalogue, sid, kind)
              and d2[name] == (catalogue, sid, kind))
        track(ROOT / m["archivo_c"], m["sha256_c"])
        source_path = resolve(ROOT, p["source"])
        track(source_path, p["source_sha256"])
        track(ROOT / "simulacion/nucleos_simulink" / source_path.name)
        check("M3.c", "configuracion_documentada:" + name,
              all(q["archivo_fuente_c"] == m["archivo_c"]
                  and int(q["M_memoria_cfg12"]) == cfg[11] and int(q["A_adaptacion_cfg13"]) == cfg[12]
                  and float(q["periodo_mppt_programado_ms"]) == 2
                  and q["nucleo_matlab_equivalente"].split(" (", 1)[0] == "simulacion/nucleos_simulink/" + source_path.name
                  for q in rows))
        param_key = "h" if name in ["P&O", "INC", "P&O with probing"] else "k_VI" if name == "Meng V/I" else "kappa"
        check("M3.c", "parametro_congelado:" + name,
              all(parameter_fields(q["parametro_ajuste"])[param_key] == cfg[2] for q in rows))
        if "probing" in name:
            check("M3.c", "sondeo_configurado:" + name,
                  all(float(q["cfg10_periodo_sondeo_s"]) == cfg[9]
                      and int(q["S_sondeo_periodico"]) == int(cfg[9] > 0) for q in rows))
    for q in git["archivos_firmware"]:
        p = resolve(ROOT, q["archivo"])
        track(p, q["sha256"])
        data = p.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        check("M3.c", "Git_blob:" + q["archivo"], blob == q["git_blob_sha1"])
    check("M3.c", "referencia_git_comun", len(git["archivos_firmware"]) == 85
          and {q["commit_git_firmware"] for q in log} == {git["commit"]} == {provenance["referencia_git"]})
    check("M3.c", "configuracion_hardware", all(k in hw for k in ["0x40", "400000", "0.01", "75000U", "2000U"]))
    build_ref = "firmware/MPPT_ESP32-S3_7_algoritmos/{CMakeLists.txt; main/mppt_config.h; sdkconfig; dependencies.lock}"
    check("M3.c", "archivos_build_175_corridas", all(q["config_build_archivos"] == build_ref for q in log)
          and all((FW / f).is_file() for f in ["CMakeLists.txt", "main/mppt_config.h", "sdkconfig", "dependencies.lock"]))
    for q in log:
        start, end, pre, post = (datetime.fromisoformat(q[k]) for k in
                                ["fecha_hora_inicio_utc5", "fecha_hora_fin_utc5", "fecha_hora_barrido_pre_utc5", "fecha_hora_barrido_post_utc5"])
        check("M3.c", "duracion_y_barridos:" + q["ensayo_id"], pre <= start < end <= post
              and (end-start).total_seconds() == float(q["duracion_perfil_s"])
              and int(q["n_actualizaciones_2ms_esperadas"]) == round(float(q["duracion_perfil_s"]) / .002) + 1)
    check("M3.a", "25_corridas_PO_con_sondeo", len([q for q in campaign if q["algoritmo"] == PROBE]) == 25
          and all(len(grouped[p, PROBE]) == 5 for p in PROFILES))
    for p in PROFILES:
        base = {int(q["repeticion_independiente"]): q for q in grouped[p, PROBE]}
        for other in NAMES:
            if other == PROBE:
                continue
            rows = {int(q["repeticion_independiente"]): q for q in grouped[p, other]}
            diffs = [eta(rows[i])-eta(base[i]) for i in range(1, 6)]
            z = mean_ci(diffs)
            probe_contrasts.append(dict(perfil=p, A=NAMES[other], B="P&O with probing", n_pares=5,
                                        delta_eta_pp=z["media"], IC95_inferior=z["IC95_inferior"], IC95_superior=z["IC95_superior"],
                                        diferencias_por_bloque=diffs))
        gain = next(q["delta_eta_pp"] for q in probe_contrasts if q["perfil"] == p and q["A"] == NAMES[FULL])
        if p in {"X1", "X3", "X5"}:
            check("M3.a", "ganancia_frente_PO_con_sondeo:" + p,
                  f"{gain:.3f}" == {"X1": "1.376", "X3": "2.156", "X5": "3.176"}[p])
    check("M3.a", "30_contrastes_frente_seis_comparadores", len(probe_contrasts) == 30)
    cfg_full, cfg_no = (params[NAMES[x]]["config"] for x in [FULL, WITHOUT])
    check("M3.b", "config_solo_cfg10", [i+1 for i, (a, b) in enumerate(zip(cfg_full, cfg_no)) if a != b] == [10]
          and cfg_full[2] == cfg_no[2] == .024 and cfg_full[11:13] == cfg_no[11:13] == [1, 1])
    expected = {"E1": ("0.739", "0.276", 0, 0), "U2": ("-0.034", "-0.034", 0, 0),
                "X1": ("6.690", "6.605", 2, 1), "X3": ("8.804", "7.537", 4, 0), "X5": ("-0.903", "-0.688", 3, 0)}
    contrast_by_profile = {}
    for p in PROFILES:
        fs, ns = ({int(q["repeticion_independiente"]): q for q in grouped[p, alg]} for alg in [FULL, WITHOUT])
        for block in range(1, 6):
            f, n = fs[block], ns[block]
            a, b = by_log[f["ensayo_id"]], by_log[n["ensayo_id"]]
            common = ["M_memoria_cfg12", "A_adaptacion_cfg13", "F_retorno_acelerado", "cfg9_auditoria_y_recup",
                      "cfg1_desactivar_retorno_acel", "periodo_auditoria_completa_s", "hardware_plataforma",
                      "sensor_y_shunt", "pwm_y_driver", "periodo_mppt_programado_ms", "config_carga_CN2",
                      "excitacion_optica_banco", "commit_git_firmware", "config_build_archivos"]
            pa, pb = parameter_fields(a["parametro_ajuste"]), parameter_fields(b["parametro_ajuste"])
            pa.pop("T_s", None); pb.pop("T_s", None)
            controlled = (all(a[k] == b[k] for k in common) and pa == pb and pa["kappa"] == .024
                          and all(a[k] == b[k] == "1" for k in ["M_memoria_cfg12", "A_adaptacion_cfg13", "F_retorno_acelerado", "cfg9_auditoria_y_recup"])
                          and a["cfg1_desactivar_retorno_acel"] == b["cfg1_desactivar_retorno_acel"] == "0"
                          and float(a["periodo_auditoria_completa_s"]) == 6
                          and (a["S_sondeo_periodico"], b["S_sondeo_periodico"]) == ("1", "0")
                          and (float(a["cfg10_periodo_sondeo_s"]), float(b["cfg10_periodo_sondeo_s"])) == (1, 0))
            check("M3.b", f"par_controlado:{p}:R{block}", controlled)
            pairs.append(dict(perfil=p, bloque=block, ensayo_con_sondeo=f["ensayo_id"], ensayo_sin_sondeo=n["ensayo_id"],
                              configuracion_controlada=controlled, delta_eta_pp=eta(f)-eta(n),
                              delta_energia_J=float(f["E_PV_capturada_J"])-float(n["E_PV_capturada_J"])))
        profile_pairs = [q for q in pairs if q["perfil"] == p]
        z = mean_ci([q["delta_eta_pp"] for q in profile_pairs])
        en = statistics.mean(q["delta_energia_J"] for q in profile_pairs)
        ef, enone = {int(q["exploraciones_iniciadas"]) for q in fs.values()}, {int(q["exploraciones_iniciadas"]) for q in ns.values()}
        target = expected[p]
        check("M3.b", "contraste_experimental:" + p,
              f'{z["media"]:.3f}' == target[0] and f"{en:.3f}" == target[1] and ef == {target[2]} and enone == {target[3]})
        old = next(q for q in comparison if q["profile"] == p)
        check("M3.b", "contraste_archivado:" + p, close(z["media"], old["experiment_delta_eta_pp"], 1e-10)
              and close(en, old["experiment_delta_energy_J"], 1e-10))
        contrast_by_profile[p] = dict(perfil=p, n_pares=5, delta_eta_pp=z["media"], delta_energia_J=en,
                                     IC95_pareado_inferior=z["IC95_inferior"], IC95_pareado_superior=z["IC95_superior"],
                                     exploraciones_con_sondeo=target[2], exploraciones_sin_sondeo=target[3],
                                     interpretacion="Causa no establecida; sondeo inactivo en ambas variantes" if p == "E1" else "Contraste dentro del perfil")
    check("M3.b", "25_pares_50_corridas", len(pairs) == 25
          and len({q[k] for q in pairs for k in ["ensayo_con_sondeo", "ensayo_sin_sondeo"]}) == 50)
    full_mat = read_json(EXT / "retorno_completo.json")
    no_mat = read_json(EXT / "retorno_ablacion.json")
    for p, profile in {"U2": "U2_rampa", "X1": "X1_escalones_y_carga", "X3": "X3_lobulo_remoto", "X5": "X5_lobulos_secundarios"}.items():
        f = next(q for q in full_mat if q["perfil"] == profile)
        n = next(q for q in no_mat if q["perfil"] == profile and q["variante"] == "Sin_sondeo")
        decoded = []
        for q in [f, n]:
            path = resolve(EXT, q["archivo"])
            track(path, q["sha256"])
            d = loadmat(path, simplify_cells=True)["data"]
            time, y, ref = (np.asarray(d[k], dtype=float) for k in ["t", "y", "reference"])
            epv = float(np.sum(np.diff(time) * (y[:-1, 0]+y[1:, 0]) / 2))
            egmpp = float(np.sum(np.diff(time) * (ref[:-1]+ref[1:]) / 2))
            check("M3.b", "integral_MAT:" + rel(path), close(100*epv/egmpp, q["eta_E"], 1e-8)
                  and close(epv, q["energia_J"], 1e-8))
            decoded.append((d, 100*epv/egmpp, epv))
        a, b = decoded[0][0], decoded[1][0]
        cfg_a, cfg_b = np.asarray(a["config"]), np.asarray(b["config"])
        check("M3.b", "ablacion_MAT:" + p,
              (np.flatnonzero(cfg_a != cfg_b) + 1).tolist() == [10]
              and a["controller_code"] == b["controller_code"]
              and a["panel"] == b["panel"] and np.array_equal(a["reference"], b["reference"])
              and np.array_equal(a["t"], b["t"]) and np.array_equal(a["G"], b["G"])
              and np.array_equal(a["R"], b["R"]))
        delta = decoded[0][1] - decoded[1][1]
        energy_delta = decoded[0][2] - decoded[1][2]
        q = next(q for q in comparison if q["profile"] == p)
        check("M3.b", "correspondencia_numerica_archivada:" + p,
              close(delta, q["simulation_delta_eta_pp"], 1e-8)
              and close(energy_delta, q["simulation_delta_energy_J"], 1e-8)
              and int(f["exploraciones"]) == int(q["simulation_N_full"])
              and int(n["exploraciones"]) == int(q["simulation_N_without"]))
        exp = contrast_by_profile[p]
        if p == "U2":
            compatible = abs(delta) < 1e-8 and exp["IC95_pareado_inferior"] <= 0 <= exp["IC95_pareado_superior"]
            interpretation = "Efecto simulado despreciable; IC experimental incluye cero; no es prueba formal de equivalencia"
        else:
            compatible = delta * exp["delta_eta_pp"] > 0
            interpretation = "Mismo sentido del efecto; magnitudes diferentes"
        check("M3.b", "sentido_del_efecto:" + p, compatible)
        numerical.append(dict(perfil=p, delta_eta_simulada_pp=delta, delta_energia_simulada_J=energy_delta,
                              delta_eta_experimental_pp=exp["delta_eta_pp"], interpretacion=interpretation))
    trace_columns = [("P_PO_004_W", "V_PO_004_V", "I_PO_A", "ID_PO_CSV1"),
                     ("P_MengVI_Plus_W", "V_MengVI_Plus_V", "I_MengPlus_A", "ID_MengPlus_CSV1"),
                     ("P_Comb_Plus_W", "V_Comb_Plus_V", "I_Comb_A", "ID_Comb_CSV1"),
                     ("P_Comb_Plus_SinSondeo_W", "V_Comb_Plus_SinSondeo_V", "I_SinSondeo_A", "ID_SinSondeo_CSV1")]
    rect = {q["ensayo_id"]: q for q in corrected}
    traced_ids = set()
    for p, event, end, expected_samples in [("X1", 2.43, 3.17, 2001), ("X3", 1.13, 6., 3001)]:
        rows = [q for q in raw_traces if q["Perfil"] == p]
        time = np.array([float(q["t_rel_s"]) for q in rows])
        ref = np.array([float(q["GMPP_barrido_IV_W"]) for q in rows])
        check("M3.d", "muestreo:" + p, len(rows) == expected_samples and np.allclose(np.diff(time), .002, atol=1e-12, rtol=0))
        eligible = (time >= event + .001 - 1e-12) & (time <= end + 1e-12)
        for power, voltage, current, id_col in trace_columns:
            uids = {q[id_col] for q in rows}
            uid = next(iter(uids))
            traced_ids.add(uid)
            q, b, c = ids[uid], by_log[uid], rect[uid]
            power_v, v, current_v = (np.array([float(q[k]) for q in rows]) for k in [power, voltage, current])
            epv = float(np.sum(np.diff(time) * (power_v[:-1]+power_v[1:]) / 2))
            egmpp = float(np.sum(np.diff(time) * (ref[:-1]+ref[1:]) / 2))
            check("M3.d", "identidad_e_integral_traza:" + uid, len(uids) == 1 and q["perfil"] == p
                  and int(q["repeticion_independiente"]) == 3 and b["columna_potencia_csv3"] == power
                  and close(epv, q["E_PV_capturada_J"], 1e-7) and close(egmpp, q["E_GMPP_barrido_IV_J"], 1e-7)
                  and float(np.max(np.abs(power_v - v*current_v))) <= 2e-7)
            above = power_v >= .95 * ref
            starts = [j for j in np.flatnonzero(eligible)
                      if (last := int(np.searchsorted(time, time[j]+.05-1e-12))) < len(time)
                      and time[last] <= end+1e-12 and bool(above[j:last+1].all())]
            tau = float(time[starts[0]]-event) if starts else None
            value = f"{tau:.3f}" if tau is not None else f">{end-event:.3f}"
            check("M3.d", "recuperacion_rectificada:" + uid,
                  c["tau_95_rectificada_s"] == b["tau_95_s_verificado"] == value
                  and c["tau_95_original_s"] == q["tau_95_s"] and c["estado"] == ("confirmado" if tau is not None else "censurado"))
            traces_out.append(dict(ensayo_id=uid, perfil=p, muestras=len(rows), energia_J=epv, referencia_J=egmpp,
                                   tau_95_original_s=q["tau_95_s"], tau_95_recalculada_s=value,
                                   P_max_ventana_W=float(power_v[eligible].max()),
                                   umbral_minimo_W=float((.95*ref[eligible]).min())))
    declared_traces = {q["ensayo_id"] for q in log if q["traza_2ms_disponible"].startswith("SI_")}
    check("M3.d", "ocho_trazas_167_resumenes", len(raw_traces) == 5002
          and len(traced_ids) == len(trace_map) == len(corrected) == 8
          and traced_ids == declared_traces == {q["run_id"] for q in trace_map}
          and len(ids.keys()-traced_ids) == 167)
    check("M3.d", "dos_rectificaciones_conservadas",
          {q["ensayo_id"] for q in corrected if q["discrepancia_original_rectificada"] == "True"} == {"EXP-2026-046", "EXP-2026-044"}
          and rect["EXP-2026-046"]["tau_95_rectificada_s"] == ">0.740"
          and rect["EXP-2026-044"]["tau_95_rectificada_s"] == ">4.870")
    curve_groups = Counter((q["Perfil"], q["Ventana_Tiempo_s"]) for q in curves)
    check("M3.d", "15_curvas_repeticion3_sin_inventar_otras", len(curves) == 1500
          and len(curve_groups) == 15 and set(curve_groups.values()) == {100})
    history = read_csv(ROOT / "revision_trazabilidad_20261119/antecedente_historico_conciliado.csv")
    history_table = text(HERE / "tabla_antecedente_base.tex")
    article = text(ROOT / "secciones/04l_validacion_experimental.tex")
    check("M3.d", "antecedente_F24_separado", len(history) == 4 and "Meng with probing" in history_table
          and all("sin atribuir reintegración" in q["tipo_de_evidencia"] for q in history)
          and "no se mezclan con la campaña ampliada" in article
          and "Meng with probing" not in NAMES.values())
    e1 = contrast_by_profile["E1"]
    check("M3.d", "E1_causa_no_establecida", e1["exploraciones_con_sondeo"] == e1["exploraciones_sin_sondeo"] == 0
          and f'{e1["delta_eta_pp"]:.3f}' == "0.739"
          and "La causa de esta diferencia no está establecida" in article
          and "su atribución al sondeo inactivo carece de sustento" in article)
    check("M3.d", "limites_temporales_explicitos", "167" in article and "ocho" in article
          and "No se extrapolan estas censuras" in article
          and re.search(r"(?:no|ni) se afirma verificar todos los estados", article) is not None)
    stats.update(corridas=175, grupos=35, bloques=25, PO_with_probing=25, pares_ablacion=25,
                 corridas_en_pares=50, trazas_completas=8, corridas_solo_resumen=167,
                 filas_temporales_CSV3=5002, series_X1_muestras=2001, series_X3_muestras=3001,
                 max_discrepancia_eta_CSV1_pp=max(energy_errors),
                 max_discrepancias_estadisticas_CSV2={k: max(v) for k, v in stat_errors.items()},
                 tolerancia_fija_CSV1_CSV2=TOL, contraste_ablacion=list(contrast_by_profile.values()),
                 corridas_cumplen_umbral_fijo=sum(q["cumple_umbral_fijo"] for q in individual),
                 corridas_aceptadas_por_redondeo=sum(q["compatible_redondeo"] for q in rounding_diagnostics),
                 excesos_umbral_fijo=rounding_diagnostics,
                 criterio_precision_confirmado_por_autor="Umbral fijo de 1.5e-6 o compatibilidad aritmética de redondeo para los cuatro excesos, conservando su diagnóstico explícito",
                 firmware_archivos_cotejados=85, firmware_commit=git["commit"],
                 nuevas_mediciones=0, nuevas_simulaciones=0)


def outputs():
    for name, entry in sources.items():
        entry["sha256_despues"] = sha(ROOT / name)
    modified = [k for k, v in sources.items() if v["sha256_antes"] != v["sha256_despues"]]
    check("GLOBAL", "entradas_originales_sin_modificaciones", not modified, modified)
    ok = all(q["aprobado"] for q in checks)
    passed = sum(q["aprobado"] for q in checks)
    shared = all(q["aprobado"] for q in checks if q["requisito"] in ["GLOBAL", "M3.c"])
    labels = {"M3.a": "P&O with probing", "M3.b": "Ablación sin sondeo periódico",
              "M3.c": "Integridad de 175 corridas y 35 grupos", "M3.d": "Antecedente histórico y límites temporales/E1"}
    counts = {"M3.a": "25/25 corridas; 5 perfiles; 30 contrastes con seis comparadores",
              "M3.b": "25/25 pares; 50 corridas; 4 pares MAT existentes",
              "M3.c": "175/175 identificadores; 35 grupos; 25 bloques balanceados",
              "M3.d": "8 trazas + 167 resúmenes; 2 rectificaciones; antecedente F24 separado"}
    metrics = {
        "M3.a": "; ".join(f'{q["perfil"]}: {q["delta_eta_pp"]:+.9f} pp' for q in probe_contrasts if q["A"] == NAMES[FULL]),
        "M3.b": "; ".join(f'{q["perfil"]}: {q["delta_eta_pp"]:+.9f} pp / {q["delta_energia_J"]:+.9f} J'
                            for q in stats.get("contraste_ablacion", [])),
        "M3.c": "175 cocientes: 171 cumplen 1.5e-6 y 4 son compatibles con redondeo; 35 grupos con medias/DE/IC95 dentro de 1.5e-6; F26 cotejada",
        "M3.d": "EXP-2026-046 >0.740 s; EXP-2026-044 >4.870 s; E1 0/0 exploraciones, causa no establecida"}
    refs = {name: data["sha256_antes"] for name, data in sources.items()}
    matrix = [dict(Subrequisito=key, Requisito=label,
                   Tipo="Requisito original" if key in ["M3.a", "M3.b"] else "Verificación de soporte",
                   Conteo_verificado=counts[key], Metrica_clave=metrics[key],
                   Archivos_SHA256=json.dumps(refs, ensure_ascii=False, sort_keys=True),
                   CUMPLE=shared and any(q["requisito"] == key for q in checks)
                   and all(q["aprobado"] for q in checks if q["requisito"] == key))
              for key, label in labels.items()]
    for row in matrix:
        row["Estado"] = "CUMPLE" if row["CUMPLE"] else "NO_CUMPLE"
    matrix_path = HERE / "matriz_cumplimiento_M3.csv"
    with matrix_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(matrix[0]))
        writer.writeheader(); writer.writerows(matrix)
    md = ["# Verificación automática de cumplimiento de M3", "",
          f'**Resultado:** {passed}/{len(checks)} comprobaciones aprobadas; código de salida {0 if ok else 1}.', "",
          "M3.a y M3.b son los dos requisitos originales. M3.c y M3.d organizan las comprobaciones de soporte; "
          "no se presentan como nuevas solicitudes del evaluador. La auditoría comprueba los registros archivados "
          "y su correspondencia documental, sin generar mediciones, curvas I-V ni simulaciones.", "",
          "| ID | Verificación | Conteo | Estado |", "|---|---|---|---|"]
    md += [f'| {q["Subrequisito"]} | {q["Requisito"]} | {q["Conteo_verificado"]} | {q["Estado"]} |' for q in matrix]
    md += ["", "## P&O con sondeo y ablación", "",
           "Los 25 registros de Sondeo previo corresponden a P&O with probing: catálogo 5, ID serie 7 "
           "e índice interno 5. El catálogo de CSV8 no representa los valores transmitidos al ESP32-S3. "
           "Los identificadores se contrastan con F26, las cabeceras C y la Tabla D.2.", "",
           "La ablación compara 25 pares por bloque. Los flags documentados M, A y F, la recuperación, "
           "las auditorías, la ganancia 0,024 y el resto de la configuración se conservan; solo se retira "
           "el sondeo periódico. La cadena parametro_ajuste refleja también el cambio de T_s; no se exige "
           "que esa cadena sea literalmente igual. Los IDs y nombres de las dos estrategias identifican "
           "configuraciones distintas, no otros cambios funcionales del vector cfg.", "",
           "| Perfil | Final - sin sondeo (pp) | Energía (J) | Exploraciones final/sin sondeo |",
           "|---|---:|---:|---:|"]
    for q in stats.get("contraste_ablacion", []):
        md.append(f'| {q["perfil"]} | {q["delta_eta_pp"]:+.9f} | {q["delta_energia_J"]:+.9f} | '
                  f'{q["exploraciones_con_sondeo"]}/{q["exploraciones_sin_sondeo"]} |')
    md += ["", "Los cuatro pares MAT respaldan la contraparte numérica: cambian solo cfg(10). "
           "X1/X3 conservan un efecto positivo y X5 uno negativo, con magnitudes distintas a la campaña. "
           "En U2, el efecto numérico es prácticamente cero y el intervalo experimental incluye cero: "
           "no se afirma igualdad estricta de signo ni una equivalencia con margen predefinido.", "",
           "## Integridad y límites conservados", "",
           "Se recalculan los 175 cocientes y las medias, desviaciones estándar muestrales e IC95 "
           "de Student de los 35 grupos, que cumplen la tolerancia 1,5e-6 frente a CSV2. "
           "En CSV1, 171/175 filas cumplen ese umbral fijo. Las cuatro restantes (EXP-2026-011, "
           "EXP-2026-039, EXP-2026-114 y EXP-2026-137) tienen residuos de 1,57 a 1,74e-6 pp "
           "y se aceptan por compatibilidad aritmética de redondeo, según el criterio confirmado "
           "por el autor. Se intersecta el intervalo del cociente generado por media unidad del último "
           "decimal de E_PV con el intervalo de media unidad del último decimal de eta; se conserva "
           "la referencia asignada en CSV7. El JSON conserva los cuatro excesos y sus intervalos. "
           "Esta compatibilidad no demuestra qué cifras existían antes de exportar ni se trata como "
           "exactitud instrumental. No se afirma que las 175 filas cumplan el umbral fijo. "
           "Los campos históricos de incertidumbre de CSV1/CSV2 no se usan como presupuesto instrumental: "
           "este se documenta separadamente en S3 y F28.", "",
           "CSV3 conserva 5002 filas temporales: 2001 instantes en X1 y 3001 en X3, con cuatro series "
           "por perfil, ocho corridas de repetición 3 en total. No son 5002 muestras por cada corrida. "
           "Las otras 167 corridas conservan resúmenes. Se reintegran las ocho series, se coteja P=VI "
           "y se aplica el 95 % del GMPP durante 50 ms, excluyendo el primer milisegundo tras el evento.", "",
           "Se mantienen las rectificaciones derivadas de EXP-2026-046 (>0,740 s) y EXP-2026-044 "
           "(>4,870 s). Los valores originales no se borran ni se extrapolan las censuras a ensayos sin "
           "traza. E1 conserva 0/0 exploraciones y una diferencia de causa no establecida, que no se "
           "atribuye al sondeo inactivo. El antecedente P&O/Meng with probing (F24) no se mezcla con "
           "los 175 registros.", "",
           "La bitácora procede de los registros conservados según la declaración de los autores. "
           "Se cotejan sus fuentes y los 85 archivos vinculados al commit 79ff909, depositado después "
           "de las mediciones. Este cruce no aporta hashes leídos de binarios grabados, WCET medido "
           "ni una verificación temporal completa de las 175 corridas. La cadena Activa_sin_detencion_PWM "
           "se conserva como descripción declarada, sin interpretarla como prueba de plazos cumplidos.", "",
           "## Reproducción", "", "Requisitos: Python >=3.10, NumPy y SciPy.", "", "```text",
           "python validacion_experimental/campana_175_revision/verificar_cumplimiento_M3.py", "```", "",
           "Solo se regeneran matriz_cumplimiento_M3.csv, informe_verificacion_M3.json e "
           "INFORME_VERIFICACION_M3.md. El JSON contiene resultados individuales, grupos, pares, "
           "contrastes, trazas y los SHA-256 antes/después de todas las entradas.", "", "## Discrepancias", ""]
    md += ["Ninguna."] if ok else [f'- {q["criterio"]}: {q["detalle"]}' for q in checks if not q["aprobado"]]
    md_path = HERE / "INFORME_VERIFICACION_M3.md"
    md_path.write_text("\n".join(md)+"\n", encoding="utf-8")
    report = dict(version="1.0", fecha_incorporacion="2026-12-04", correcta=ok,
                  comprobaciones=len(checks), aprobadas=passed, errores=len(checks)-passed,
                  porcentaje_aprobado=100*passed/len(checks), codigo_salida=0 if ok else 1,
                  entorno=dict(python=sys.version.split()[0], numpy=np.__version__, scipy=scipy.__version__),
                  matriz=matrix, resultados=stats, criterios=checks,
                  corridas_recalculadas=individual, grupos_recalculados=groups_out,
                  diagnostico_precision_CSV1=rounding_diagnostics,
                  pares_ablacion=pairs, contrastes_PO_con_sondeo=probe_contrasts,
                  correspondencia_MAT=numerical, trazas_verificadas=traces_out,
                  entradas_SHA256=sources, originales_modificados=modified,
                  alcance=dict(requisitos_originales=["M3.a", "M3.b"], soporte=["M3.c", "M3.d"],
                               nuevas_mediciones=0, nuevas_simulaciones=0,
                               nuevas_curvas_IV=0, trazas_no_archivadas_no_reconstruidas=167,
                               causa_E1="No establecida", exactitud_absoluta_certificada=False,
                               hashes_binarios_grabados_disponibles=False, WCET_campana_medido=False),
                  salidas_SHA256={p.name: sha(p) for p in [matrix_path, md_path]})
    (HERE / "informe_verificacion_M3.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps(dict(correcta=ok, comprobaciones=len(checks), aprobadas=passed,
                          errores=len(checks)-passed, resultados=stats), ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        track(Path(__file__).resolve())
        run()
    except Exception as error:
        check("GLOBAL", "ejecucion_completa", False, f"{type(error).__name__}: {error}")
    raise SystemExit(outputs())
