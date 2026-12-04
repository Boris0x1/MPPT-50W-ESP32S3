"""Auditoría M2 de solo lectura: reintegra MAT conservados, sin simular.

Desde cualquier directorio: python simulacion_unificada/revision_mayor2/verificar_cumplimiento_M2.py
Dependencias: Python >=3.10, numpy y scipy. No importa ni ejecuta scripts históricos.
Solo escribe los tres informes derivados situados junto a este script.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from scipy.io import loadmat

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STUDY = ROOT / "simulacion_unificada"
CLASSIC = STUDY / "revision_docente"
EXT = STUDY / "mejora_control"
NAMES = dict(zip(
    ["E1_escalones_articulo", "E2_rampa20_articulo", "E3_rampa50_articulo", "U2_rampa",
     "PSC_fuerte", "PSC_moderado", "PSC_dinamico", "X1_escalones_y_carga",
     "X3_lobulo_remoto", "X5_lobulos_secundarios"],
    ["E1", "E2", "E3", "U2", "PSC-F", "PSC-M", "PSC-D", "X1", "X3", "X5"]))
A = {"U2", "PSC-M", "X1"}
E = {"E1", "E2", "E3", "PSC-F", "PSC-D", "X3", "X5"}
CONTROLS = ["PO", "INC", "Meng_ext", "Combinacion_ext"]
LABELS = ["P&O", "INC", "Adaptive Meng", "Adaptive Meng with probing (conventional return)"]
COLUMNS = ["PO_h004", "INC_h004", "Meng_mas", "Combinacion_mas_previa"]
FIELDS = ["controlador", "candidatos", "perfiles_A", "celdas_ajuste", "parametro",
          "seleccionado", "media_A_pct", "perfiles_E", "celdas_E", "media_E_pct",
          "media_10_pct", "congelamiento_verificado", "desarrollo_posterior_separado"]
TOL = 1e-8  # pp, reintegración IEEE-754; publicación cotejada a 0,001 pp.
checks, sources, cache, profile_data = [], {}, {}, {}
summary, scores, cells = [], [], []
stats = {}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def relative(path):
    return path.relative_to(ROOT).as_posix()


def resolve(base, name):
    path = (base / name.replace("\\", "/")).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError("Ruta fuera del repositorio: " + name)
    return path


def track(path, expected=None):
    digest = sha(path)
    name = relative(path)
    sources.setdefault(name, {"sha256_antes": digest, "bytes": path.stat().st_size})
    if expected is not None:
        check("sha256:" + name + ":" + expected, digest == expected,
              {"esperado": expected, "obtenido": digest})
    return digest


def read_json(path):
    track(path)
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_csv(path):
    track(path)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def check(ident, ok, detail=None):
    # Un mismo archivo puede estar citado en varios registros, sin duplicar el test.
    if any(c["criterio"] == ident for c in checks):
        if not ok:
            next(c for c in checks if c["criterio"] == ident)["aprobado"] = False
        return
    checks.append({"criterio": ident, "aprobado": bool(ok), "detalle": detail})


def near(a, b):
    return math.isfinite(float(a)) and abs(float(a) - float(b)) <= TOL


def canonical_code(text):
    return text.lstrip("\ufeff").replace("\r\n", "\n").strip()


def audit_mat(row, folder, algorithm=None, parameter=None, code_path=None):
    path = resolve(folder, row["archivo"])
    track(path, row["sha256"])
    name = relative(path)
    if name not in cache:
        d = loadmat(path, simplify_cells=True)["data"]
        t, y, ref = (np.asarray(d[k], dtype=float) for k in ["t", "y", "reference"])
        valid = (t.ndim == ref.ndim == 1 and y.shape[0] == t.size == ref.size
                 and np.all(np.diff(t) > 0) and np.isfinite(y[:, 0]).all()
                 and np.isfinite(ref).all() and np.isfinite(t).all())
        check("dominio_MAT:" + name, valid)
        dt = np.diff(t)
        epv = float(np.sum(dt * (y[:-1, 0] + y[1:, 0]) / 2))
        egmpp = float(np.sum(dt * (ref[:-1] + ref[1:]) / 2))
        if egmpp <= 0:
            raise ValueError("Referencia no positiva: " + name)
        cfg = np.asarray(d["config"], dtype=float).reshape(-1)
        plant = d["panel"]
        ref_fingerprint = hashlib.sha256(t.tobytes() + ref.tobytes()).hexdigest()
        key = d.get("perfil", row["perfil"])
        if key not in profile_data:
            profile_data[key] = (ref_fingerprint, plant)
        check("referencia_y_panel_comunes:" + name,
              profile_data[key] == (ref_fingerprint, plant))
        cache[name] = dict(archivo=name, sha256=row["sha256"], muestras=int(t.size),
                           E_PV_J=epv, E_GMPP_J=egmpp, eta_E_pct=100 * epv / egmpp,
                           perfil=key, config=cfg.tolist(),
                           paso_electrico_s=float(d["paso_electrico_s"]),
                           codigo=canonical_code(d["controller_code"]),
                           modelo_sha256=d.get("modelo_sha256", d.get("modelo_base_sha256")))
    m = cache[name]
    check("eta_del_registro:" + name, near(m["eta_E_pct"], row["eta_E"]),
          {"recalculada": m["eta_E_pct"], "archivada": float(row["eta_E"])})
    if "energia_J" in row:
        check("energias_del_registro:" + name,
              near(m["E_PV_J"], row["energia_J"]) and near(m["E_GMPP_J"], row["referencia_J"]))
    if algorithm is not None:
        cfg = m["config"]
        check("parametro_y_condiciones:" + name,
              near(cfg[2], parameter) and cfg[10] == {"PO": 0, "INC": 1, "Meng_ext": 7, "Combinacion_ext": 8}[algorithm]
              and np.allclose(cfg[4:9], [.4, 0, .7, .02, 10], rtol=0, atol=1e-12)
              and m["paso_electrico_s"] == 2e-6)
    if code_path is not None:
        check("codigo_embebido:" + name,
              m["codigo"] == canonical_code(code_path.read_text(encoding="utf-8-sig")))
    return m


def tex_numbers(line):
    return [float(re.search(r"-?\d+,\d+", cell)[0].replace(",", "."))
            for cell in line.split("&")[1:]]


def run():
    plan = read_json(CLASSIC / "protocolo.json")
    frozen = read_json(CLASSIC / "seleccion_congelada.json")
    xp = read_json(EXT / "protocolo_diseno.json")
    xf = read_json(EXT / "seleccion_congelada.json")
    design = read_json(EXT / "diseno_congelado.json")
    final_freeze = read_json(EXT / "cierre_definitivo.json")
    return_plan = read_json(EXT / "protocolo_retorno.json")
    historical = read_json(HERE / "comparacion_controlada.json")
    principal = read_csv(HERE / "comparacion_principal.csv")
    evolution = read_csv(HERE / "evolucion_retorno.csv")
    classic = read_json(CLASSIC / "resultados.json")
    tuning = read_json(EXT / "ajuste.json")
    following = read_json(EXT / "evaluacion.json")
    development = read_json(EXT / "retorno_completo.json")
    complete = read_csv(EXT / "resultados_completos.csv")
    integrals = read_csv(ROOT / "revision_trazabilidad_20261119/integrales_MAT_recalculadas.csv")
    r9 = read_json(EXT / "reservado_final.json")
    r9_plan = read_json(EXT / "perfil_reservado_R9.json")
    check("protocolo_clasicos_congelado", frozen["protocolo_sha256"] == track(CLASSIC / "protocolo.json"))
    check("protocolo_extensiones_congelado", xf["protocolo_sha256"] == track(EXT / "protocolo_diseno.json"))
    base_code, ext_code, final_code = (STUDY / "mppt_unificado_50w.m",
                                     EXT / "mppt_extendido_50w.m", EXT / "mppt_combinacion_mejorada_50w.m")
    track(base_code, plan["controlador_sha256"])
    track(ext_code, xf["codigo_sha256"])
    track(final_code, final_freeze["codigo_sha256"]["Combinacion_ext"])
    track(STUDY / "MPPT_50W_Unificado.slx", plan["modelo_sha256"])
    check("version_inicial_por_cierre_no_por_rendimiento",
          design["codigo_sha256"] == xf["codigo_sha256"] != final_freeze["codigo_sha256"]["Combinacion_ext"])
    check("mismos_perfiles_A_E",
          plan["perfiles_ajuste"] == xp["ajuste"] == historical["perfiles_ajuste"]
          and plan["perfiles_evaluacion"] == xp["evaluacion"] == historical["perfiles_posteriores"]
          and {NAMES[x] for x in plan["perfiles_ajuste"]} == A
          and {NAMES[x] for x in plan["perfiles_evaluacion"]} == E and not A & E)
    check("candidatos_declarados", plan["pasos"] == [.001, .002, .004, .008]
          and xp["ganancias"] == [.008, .016, .024, .032])
    check("desempate_declarado", "1e-9" in plan["criterio"] and "menor paso" in plan["criterio"])
    check("visibilidad_previa_conservada", "conocidos" in plan["alcance"]
          and "conocidos" in xp["alcance"] and historical["perfiles_independientes_del_desarrollo"] is False)
    # Revisa los 208 hashes históricos, no solo la selección favorable a la propuesta.
    integral_by_path = {}
    for q in integrals:
        p = resolve(ROOT, q["archivo"])
        track(p, q["sha256"])
        integral_by_path[relative(p)] = q
    check("208_integrales_archivadas", len(integral_by_path) == len(integrals) == 208)
    # Los CSV experimentales se leen como bytes exclusivamente para controlar integridad.
    for p in ROOT.rglob("*.csv"):
        if re.match(r"[1-8]_", p.name):
            track(p)
    selected_rows, main_paths = {}, set()
    for i, alg in enumerate(CONTROLS):
        is_classic = i < 2
        param = "paso" if is_classic else "ganancia"
        group = classic if is_classic else tuning
        key = "variante" if is_classic else "control"
        candidates = plan["pasos"] if is_classic else xp["ganancias"]
        folder, code = (CLASSIC, base_code) if is_classic else (EXT, ext_code)
        candidate_means = []
        for candidate in candidates:
            rows = [q for q in group if q[key] == alg and q[param] == candidate
                    and (not is_classic or q["fase"] == "ajuste")]
            check(f"celdas_A:{alg}:{candidate}", len(rows) == 3
                  and {NAMES[q["perfil"]] for q in rows} == A)
            values = []
            for q in rows:
                m = audit_mat(q, folder, alg, candidate, code)
                # Las seis trazas originales reutilizadas no incluyen ese campo.
                # Se conserva la ausencia; sus hashes y la referencia/panel comunes
                # se contrastan aparte, sin inventar metadatos dentro de los MAT.
                check("modelo_congelado:" + m["archivo"],
                      m["modelo_sha256"] == plan["modelo_sha256"]
                      or (m["modelo_sha256"] is None and is_classic and candidate == .002
                          and m["archivo"].startswith("simulacion_unificada/datos/final__")))
                values.append(m["eta_E_pct"])
                main_paths.add(m["archivo"])
                cells.append(dict(controlador=LABELS[i], fase="A", parametro=candidate,
                                  perfil=NAMES[q["perfil"]], archivo=m["archivo"], eta_E_pct=m["eta_E_pct"]))
            mean = math.fsum(values) / len(values)
            candidate_means.append(mean)
            scores.append(dict(controlador=LABELS[i], parametro=candidate, media_A_pct=mean,
                               peso_por_perfil=1 / 3, perfiles=sorted(A)))
        best = min(c for c, mean in zip(candidates, candidate_means)
                   if max(candidate_means) - mean <= 1e-9)
        manifest = frozen if is_classic else xf
        check("seleccion_maxima:" + alg, best == manifest["seleccion"][alg]
              == [.004, .004, .032, .024][i], {"seleccion": best, "medias_A": candidate_means})
        original_scores = {s[param]: s["media_eta_E"] for s in manifest["puntuaciones"] if s["control"] == alg}
        check("puntuaciones_congeladas:" + alg,
              all(near(original_scores[c], v) for c, v in zip(candidates, candidate_means)))
        hist_budget = historical["presupuesto"][i]
        check("presupuesto_historico:" + alg, hist_budget["candidatos"] == candidates
              and hist_budget["seleccion"] == best and hist_budget["celdas_seleccion"] == 12
              and not hist_budget["seleccion_por_escenario"]
              and all(near(a, b) for a, b in zip(hist_budget["medias_candidatos"], candidate_means)))
        rows = [q for q in (classic if is_classic else tuning + following)
                if q[key] == alg and q[param] == best and (is_classic or q["variante"] == "Completo")]
        check("diez_perfiles_un_parametro:" + alg,
              len(rows) == 10 and {q["perfil"] for q in rows} == set(NAMES))
        table = {}
        for q in rows:
            m = audit_mat(q, folder, alg, best, code)
            table[NAMES[q["perfil"]]] = m["eta_E_pct"]
            main_paths.add(m["archivo"])
            if NAMES[q["perfil"]] in E:
                check("fase_E_congelada:" + m["archivo"], q["fase" if is_classic else "etapa"] == "evaluacion")
                cells.append(dict(controlador=LABELS[i], fase="E", parametro=best,
                                  perfil=NAMES[q["perfil"]], archivo=m["archivo"], eta_E_pct=m["eta_E_pct"]))
        selected_rows[alg] = table
        summary.append(dict(controlador=LABELS[i], candidatos=";".join(map(str, candidates)),
                            perfiles_A=";".join(sorted(A)), celdas_ajuste=12, parametro=param,
                            seleccionado=best, media_A_pct=math.fsum(table[p] for p in sorted(A)) / 3,
                            perfiles_E=";".join(sorted(E)), celdas_E=7,
                            media_E_pct=math.fsum(table[p] for p in sorted(E)) / 7,
                            media_10_pct=math.fsum(table.values()) / 10,
                            congelamiento_verificado=True, desarrollo_posterior_separado=True))
    check("48_A_28_E_76_MAT", len([c for c in cells if c["fase"] == "A"]) == 48
          and len([c for c in cells if c["fase"] == "E"]) == 28 and len(main_paths) == 76)
    check("grupo_principal_solo_cuatro", len(principal) == 10
          and list(principal[0]) == ["perfil", "fase"] + COLUMNS)
    for row in principal:
        check("comparacion_principal:" + row["perfil"], row["fase"] == ("A" if row["perfil"] in A else "E")
              and all(near(row[col], selected_rows[alg][row["perfil"]]) for alg, col in zip(CONTROLS, COLUMNS)))
    tex = EXT / "tabla_comparativa.tex"
    track(tex)
    tex_text = tex.read_text(encoding="utf-8-sig")
    tex_lines = tex_text.splitlines()
    def tex_row(prefix):
        return tex_numbers(next(line for line in tex_lines if line.startswith(prefix)))
    for i, row in enumerate(summary):
        check("media_E_publicada:" + CONTROLS[i], f'{row["media_E_pct"]:.3f}'
              == ["93.532", "93.530", "94.605", "95.783"][i])
        check("Tabla9_medias:" + CONTROLS[i],
              abs(row["media_E_pct"] - tex_row(r"\midrule Media E")[i]) <= .0005
              and abs(row["media_10_pct"] - tex_row(r"\midrule Media 10")[i]) <= .0005)
    for p in NAMES.values():
        check("Tabla9_perfil:" + p,
              all(abs(selected_rows[alg][p] - tex_row(p + " (")[i]) <= .0005 for i, alg in enumerate(CONTROLS)))
    # Evolución posterior: el cambio de código no se atribuye al presupuesto escalar común.
    dev = {}
    for q in development:
        m = audit_mat(q, EXT, "Combinacion_ext", .024, final_code)
        dev[NAMES[q["perfil"]]] = m["eta_E_pct"]
    check("diez_ejecuciones_desarrollo_separadas", len(dev) == len(evolution) == 10
          and historical["presupuesto_equivalente_combinacion_final"] is False
          and "X5" in return_plan["motivo"] and "X3" in return_plan["motivo"])
    for row in evolution:
        p = row["perfil"]
        check("evolucion_retorno:" + p,
              near(row["previa"], selected_rows["Combinacion_ext"][p]) and near(row["final"], dev[p])
              and near(row["delta_retorno_pp"], dev[p] - selected_rows["Combinacion_ext"][p]))
    stats["evolucion_media_10_pct"] = dict(convencional=summary[3]["media_10_pct"], acelerado=math.fsum(dev.values()) / 10)
    check("medias_desarrollo_publicadas", f'{summary[3]["media_10_pct"]:.3f}' == "95.562"
          and f'{math.fsum(dev.values()) / 10:.3f}' == "95.581")
    for q in complete:
        audit_mat(q, EXT)
    check("resultados_completos_preservados", len(complete) == 69)
    psc = next(q for q in read_json(STUDY / "metricas.json")
               if q["perfil"] == "PSC_dinamico" and q["variante"] == "INC" and q["etapa"] == "final")
    # metricas.json usa nombres relativos a datos/, no a la raíz del estudio.
    psc_mat = audit_mat(psc, STUDY / "datos")
    check("adverso_X5", near(selected_rows["Combinacion_ext"]["X5"], 98.58960180128592)
          and near(selected_rows["PO"]["X5"], 98.79510917053432)
          and selected_rows["Combinacion_ext"]["X5"] < selected_rows["PO"]["X5"])
    check("adverso_PSC_D", f'{psc_mat["eta_E_pct"]:.3f}' == "95.054"
          and psc_mat["config"][2] == .002
          and psc_mat["eta_E_pct"] > selected_rows["Combinacion_ext"]["PSC-D"])
    r9_values = {}
    for q in r9:
        m = audit_mat(q, EXT)
        r9_values[q["control"]] = m["eta_E_pct"]
    r9_tex = ROOT / "docs/fuentes_latex/Suplemento_R9.tex"
    track(r9_tex)
    check("R9_documentado_S1", "S1" in r9_tex.read_text(encoding="utf-8-sig")
          and "caso adverso" in r9_tex.read_text(encoding="utf-8-sig")
          and r9_values["Combinacion_ext"] < r9_values["PO"]
          and r9_plan["cierre_sha256"] == track(EXT / "cierre_definitivo.json"))
    stats["casos_adversos"] = dict(X5_convencional_pct=selected_rows["Combinacion_ext"]["X5"],
                                   X5_PO_pct=selected_rows["PO"]["X5"],
                                   PSC_D_INC_h002_pct=psc_mat["eta_E_pct"], R9=r9_values)
    # Contrasta la evidencia ligada al JSON histórico, incluidos los diez MAT de desarrollo.
    linked_paths = set()
    for q in historical["evidencia"]:
        p = resolve(ROOT, q["archivo"])
        track(p, q["sha256"])
        name = relative(p)
        linked_paths.add(name)
        check("evidencia_JSON_recalculada:" + name, name in cache and near(cache[name]["eta_E_pct"], q["eta_E"]))
    check("86_MAT_en_JSON_76_principales_10_desarrollo", len(linked_paths) == 86
          and main_paths < linked_paths and len(linked_paths - main_paths) == 10)
    deltas = []
    for name, m in cache.items():
        q = integral_by_path.get(name)
        check("integral_independiente:" + name, q is not None and near(m["eta_E_pct"], q["eta_E_pct"])
              and near(m["E_PV_J"], q["E_PV_J"]) and near(m["E_GMPP_J"], q["E_GMPP_J"]))
        if q:
            deltas.append(abs(m["eta_E_pct"] - float(q["eta_E_pct"])))
    stats.update(MAT_principales=76, MAT_vinculados_JSON=len(linked_paths),
                 MAT_reintegrados=len(cache), MAT_SHA256_integrales=len(integral_by_path),
                 MAT_principales_reutilizados_sin_hash_modelo_embebido=sum(
                     cache[name]["modelo_sha256"] is None for name in main_paths),
                 maxima_discrepancia_reintegracion_pp=max(deltas), nuevas_simulaciones=0)


def outputs():
    for name, entry in sources.items():
        entry["sha256_despues"] = sha(ROOT / name)
    changed = [name for name, x in sources.items() if x["sha256_antes"] != x["sha256_despues"]]
    check("integridad_lectura_sin_modificaciones", not changed, changed)
    passed = sum(c["aprobado"] for c in checks)
    ok = passed == len(checks)
    # Una fila no se etiqueta verificada si ha fallado cualquier criterio del informe.
    if not ok:
        for row in summary:
            row["congelamiento_verificado"] = row["desarrollo_posterior_separado"] = False
    table_path = HERE / "tabla_verificacion_M2.csv"
    with table_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(summary)
    md = ["# Verificación automática de cumplimiento de M2", "",
          f'**Resultado:** {passed}/{len(checks)} comprobaciones aprobadas; código de salida {0 if ok else 1}.', "",
          "## Alcance comprobado", "",
          "Se verifica la igualdad del ajuste escalar explícito de cuatro controladores congelados: "
          "cuatro candidatos en los mismos tres perfiles A (U2, PSC-M, X1), con peso 1/3, "
          "y un parámetro conservado en los siete perfiles E. Son 48 + 28 = 76 celdas, "
          "reconstruidas leyendo los MAT existentes. No se ejecutan simulaciones.", "",
          "No demuestra igualdad del esfuerzo histórico total de desarrollo, un óptimo global del espacio "
          "de parámetros, ni validación externa ciega. Los perfiles eran conocidos. "
          "El retorno acelerado desarrollado con X5/X3 se conserva como desarrollo separado.", "",
          "## Resultados recalculados", "",
          "| Controlador | Selección | Media A (%) | Media E (%) | Media 10 (%) |",
          "|---|---:|---:|---:|---:|"]
    for row in summary:
        md.append(f'| {row["controlador"]} | {row["seleccionado"]:.3f} | {row["media_A_pct"]:.9f} | '
                  f'{row["media_E_pct"]:.9f} | {row["media_10_pct"]:.9f} |')
    md += ["", "## Procedimiento y casos adversos", "",
           "El script reintegra por trapecios la potencia promediada y la referencia GMPP, "
           "relee las configuraciones y el código incluido en los MAT principales, comprueba "
           "los cierres y aplica el desempate de 10^-9 pp a favor del menor parámetro. "
           "Contrasta cada media con los CSV históricos y la fuente de la Tabla 9, a 0,001 pp.", "",
           "Seis MAT originales reutilizados a h=0,002 no incluyen un campo de hash del modelo. "
           "Se mantiene ese campo ausente: se verifican sus hashes archivados, código, configuración, "
           "panel y referencia temporal común. El modelo fuente se contrasta con el hash del protocolo; "
           "no se añade información a los MAT ni se atribuye a ellos un metadato inexistente.", "",
           "Se mantienen X5: 98,5896018013 % del retorno convencional < 98,7951091705 % de P&O; "
           "PSC-D: INC a 0,002 obtiene 95,0541562769 %; y el caso adverso R9 del suplemento S1. "
           "La evolución de la media de diez perfiles del retorno convencional al acelerado es "
           "95,5615362339 % → 95,5810127278 % y no se atribuye al presupuesto escalar común.", "",
           "## Reproducción", "", "Requisitos: Python >= 3.10, NumPy y SciPy (python -m pip install numpy scipy).", "",
           "Desde la raíz del repositorio:", "", "```text",
           "python simulacion_unificada/revision_mayor2/verificar_cumplimiento_M2.py", "```", "",
           "Solo se regeneran este informe, tabla_verificacion_M2.csv e informe_verificacion_M2.json. "
           "El JSON contiene cada comprobación, las 76 celdas, las puntuaciones de los 16 candidatos, "
           "las integrales recalculadas y los SHA-256 antes/después de todas las entradas.", "",
           "## Errores o discrepancias", ""]
    md += ["Ninguna."] if ok else [f'- {x["criterio"]}: {x["detalle"]}' for x in checks if not x["aprobado"]]
    md_path = HERE / "INFORME_VERIFICACION_M2.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    report = dict(version="1.0", fecha_incorporacion="2026-12-04", correcta=ok,
                  estado="Cumplimiento verificado del protocolo de ajuste escalar común" if ok else "Verificación con discrepancias",
                  comprobaciones=len(checks), aprobadas=passed, errores=len(checks) - passed,
                  porcentaje_aprobado=100 * passed / len(checks), codigo_salida=0 if ok else 1,
                  alcance=dict(equivalencia_ajuste_escalar=True, igualdad_desarrollo_historico=False,
                               validacion_externa_ciega=False, retorno_acelerado_grupo_principal=False,
                               perfiles_ajuste=sorted(A), perfiles_evaluacion=sorted(E),
                               celdas_ajuste=48, celdas_evaluacion=28,
                               peso_perfil_ajuste=1 / 3, desempate_pp=1e-9),
                  resumen_controladores=summary, puntuaciones_candidatos=scores,
                  celdas=cells, resultados=stats, criterios=checks,
                  entradas_SHA256=sources, archivos_originales_modificados=changed,
                  integrales_recalculadas=[{k: v for k, v in m.items() if k != "codigo"} for m in cache.values()],
                  salidas_SHA256={p.name: sha(p) for p in [table_path, md_path]})
    (HERE / "informe_verificacion_M2.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(dict(correcta=ok, aprobadas=passed, comprobaciones=len(checks),
                          errores=len(checks) - passed, **stats), ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        track(Path(__file__).resolve())
        run()
    except Exception as error:
        check("ejecucion_completa", False, f"{type(error).__name__}: {error}")
    raise SystemExit(outputs())
