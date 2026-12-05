"""Independent arithmetic audit of NEW-1 within the documented evidence scope.

Run analizar_caracterizacion_NEW1.py, generar_tabla_c5.py, then this file.
Exit 0 means all explicit checks passed, not an accredited calibration or
identification of the unarchived 167 voltage/current time series.
"""
from collections import Counter
from pathlib import Path
import csv
import hashlib
import json
import math
import sys
import numpy as np
from scipy.stats import t as student

H = Path(__file__).resolve().parent
R = H.parents[2]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def audit():
    source = H/"17_Caracterizacion_Instrumental_NEW1.csv"
    records = read(source)
    result = json.loads((H/"resultados_caracterizacion_NEW1.json").read_text(encoding="utf-8"))
    expected = json.loads((H/"integridad_fuentes_NEW1.json").read_text(encoding="utf-8"))
    checks = []
    def ck(name, condition, observed=None):
        checks.append(dict(criterio=name, cumple=bool(condition), observado=observed))
    ck("90 identificadores únicos", len(records)==90 and len({q["medicion_id"] for q in records})==90, len(records))
    ck("Integridad del CSV 17 recibido", sha(source)==expected["CSV17_SHA256"], sha(source))
    groups = Counter((q["magnitud"], int(q["punto_idx"])) for q in records)
    ck("18 puntos, cinco repeticiones por punto", len(groups)==18 and set(groups.values())=={5}, len(groups))
    for kind, sym, lsb in (("Tension_DC", "V", 0.00125), ("Corriente_DC", "I", 0.00025)):
        rows = [q for q in records if q["magnitud"]==kind]
        ck(sym+": 45 lecturas y nueve consignas", len(rows)==45 and len({q["consigna_nominal"] for q in rows})==9)
        x = np.array([float(q["valor_fluke87v"]) for q in rows])
        y = np.array([float(q["valor_ina226"]) for q in rows])
        dx = x-x.mean()
        a = float(dx@(y-y.mean())/(dx@dx))
        b = float(y.mean()-a*x.mean())
        residual = y-a*x-b
        syx = float(math.sqrt(residual@residual/43))
        se_a = syx/math.sqrt(dx@dx)
        se_b = syx*math.sqrt(1/45+x.mean()**2/(dx@dx))
        cov = -x.mean()*syx**2/(dx@dx)
        f = result["ajustes"][sym]
        for label, value in (("a", a), ("b", b), ("s_yx", syx), ("se_a", se_a), ("se_b", se_b), ("cov_a_b", cov)):
            ck(sym+": OLS independiente "+label, abs(value-f[label])<1e-11, abs(value-f[label]))
        for q in rows:
            ident = q["medicion_id"]
            ref, ina, raw = float(q["valor_fluke87v"]), float(q["valor_ina226"]), float(q["raw_lsb_ina226"])
            ck(ident+": LSB y contador entero", raw==int(raw) and abs(raw*lsb-ina)<1e-12)
            ck(ident+": diferencia con signo", abs((ina-ref)-float(q["error_absoluto"]))<1e-12)
            if ref:
                error = abs(100*(ina-ref)/ref-float(q["error_relativo_pct"]))
                ck(ident+": relativo compatible con cuatro decimales", error<=0.00005000001, error)
            else:
                ck(ident+": relativo indefinido en cero", q["error_relativo_pct"]=="")
        for j in range(1, 10):
            ck(f"{sym} punto {j}: repeticiones 1 a 5", {int(q["repeticion"]) for q in rows if int(q["punto_idx"])==j}==set(range(1, 6)))
    points = read(H/"repetibilidad_18_puntos_NEW1.csv")
    for p in points:
        key = ("Tension_DC" if p["canal"]=="V" else "Corriente_DC", int(p["punto_idx"]))
        part = [q for q in records if (q["magnitud"], int(q["punto_idx"]))==key]
        d = np.array([float(q["valor_ina226"])-float(q["valor_fluke87v"]) for q in part])
        xmean = float(np.mean([float(q["valor_fluke87v"]) for q in part]))
        if p["canal"]=="V":
            bina = .001*abs(xmean)+.0075+.00125/2
            bf = .0005*abs(xmean)+.010
        else:
            gi = (1.001/.99)-1
            bina = abs(xmean)*gi+(.001+.00025/2+13*10**(-126/20)/.01)/.99
            bf = .002*abs(xmean)+.020
        ck(str(key)+": límites de fabricante y media de referencia",
           abs(xmean-float(p["referencia_media"]))<1e-12 and
           abs(bina-float(p["limite_INA"]))<1e-12 and abs(bf-float(p["limite_Fluke"]))<1e-12)
        U = 2*math.sqrt((float(p["limite_INA"])**2+float(p["limite_Fluke"])**2)/3)
        en = abs(float(d.mean()))/U
        ck(str(key)+": En y repetibilidad reproducidos",
           abs(en-float(p["E_n_especificaciones"]))<1e-12 and
           abs(d.std(ddof=1)/math.sqrt(5)-float(p["u_A_media_diferencia"]))<1e-12, en)
        ya = np.array([float(q["valor_ina226"]) for q in part])
        xa = np.array([float(q["valor_fluke87v"]) for q in part])
        ck(str(key)+": Tipo A por canal y referencia",
           abs(ya.std(ddof=1)/math.sqrt(5)-float(p["u_A_media_INA"]))<1e-12 and
           abs(xa.std(ddof=1)/math.sqrt(5)-float(p["u_A_media_referencia"]))<1e-12)
        ck(str(key)+": En nominal <= 1", en<=1, en)
    ck("18/18 compatibilidades nominales", result["puntos_En_menor_igual_uno"]==18)
    historical = read(H/"compatibilidad_4_puntos_historicos_NEW1.csv")
    ck("Punto histórico 5,01 V conservado, En,V > 1",
       abs(float(historical[0]["V_F"])-5.01)<1e-12 and 1.193<float(historical[0]["E_n_V"])<1.195,
       historical[0]["E_n_V"])
    ck("Cuatro límites aditivos históricos y 3/4 En conjuntos",
       sum(q["dentro_suma_limites"]=="True" for q in historical)==4 and
       sum(max(float(q["E_n_V"]), float(q["E_n_I"]))<=1 for q in historical)==3)
    ck("Referencia no acreditada declarada en las 90 filas",
       all("sin certificado" in q["instrumento_referencia"] and "posterior" in q["tipo_ensayo"].lower() for q in records))
    ck("Condición de corriente nula declarada, no deducida del CSV",
       "no medida simultáneamente" in " ".join(result["condiciones_y_limites"]))
    gain = result["ganancias"]
    ck("441 pares de ganancias comunes; 175 eficiencias y 35 medias",
       gain["pares_ganancias"]==441 and gain["eficiencias"]==175 and gain["grupos"]==35)
    for k in ("error_max_eta_pp", "error_max_media_pp", "error_max_diferencia_pp", "error_max_razon_pct"):
        ck("Cancelación de ganancias: "+k, gain[k]<1e-12, gain[k])
    campaign = read(R/"datos/1_Campana_175_Corridas.csv")
    keyed = {(q["perfil"], int(q["repeticion_independiente"]), q["algoritmo"]): q for q in campaign}
    gain_rows = read(H/"sensibilidad_ganancias_20_contrastes_NEW1.csv")
    ck("20 contrastes y 20 razones, sin afirmar corrección afín integral",
       len(gain_rows)==20 and all(q["correccion_afin_175_evaluable"]=="False" for q in gain_rows))
    for q in gain_rows:
        d = []
        for k in range(1, 6):
            aa, bb = keyed[q["perfil"], k, q["A"]], keyed[q["perfil"], k, q["B"]]
            d.append(100*(float(aa["E_PV_capturada_J"])-float(bb["E_PV_capturada_J"]))/float(aa["E_GMPP_barrido_IV_J"]))
        half = float(student.ppf(.975, 4)*np.std(d, ddof=1)/math.sqrt(5))
        ck(q["perfil"]+" "+q["B"]+": media e IC95 desde CSV 1",
           abs(np.mean(d)-float(q["delta_eta_pp"]))<1e-11 and
           abs(np.mean(d)-half-float(q["IC95_inf_pp"]))<1e-11 and
           abs(np.mean(d)+half-float(q["IC95_sup_pp"]))<1e-11)
        ck(q["perfil"]+" "+q["B"]+": signo y clasificación invariantes con ganancias",
           q["signo_e_IC95_invariantes"]=="True" and q["razon_signo_e_IC95_invariantes"]=="True")
    affine = read(H/"sensibilidad_afin_8_trazas_NEW1.csv")
    ck("Ocho trazas identificadas; no extrapolación afín a 167 resúmenes",
       len(affine)==8 and len({q["ensayo"] for q in affine})==8 and
       result["sensibilidad_afin"]["corridas_resumidas_no_identificables"]==167 and
       result["sensibilidad_afin"]["IC95_afin_20_contrastes_no_identificable"])
    av, bv = result["ajustes"]["V"]["a"], result["ajustes"]["V"]["b"]
    ai, bi = result["ajustes"]["I"]["a"], result["ajustes"]["I"]["b"]
    traces = read(R/"datos/3_Trazas_X1_X3_5002_Muestras.csv")
    columns = {
        "P&O ajustado (h=0.004)": ("PO_004", "PO_A"),
        "Meng V/I+": ("MengVI_Plus", "MengPlus_A"),
        "Combinación+ final": ("Comb_Plus", "Comb_A"),
        "Combinación+ sin sondeo": ("Comb_Plus_SinSondeo", "SinSondeo_A"),
    }
    for q in affine:
        vv, ii = columns[q["algoritmo"]]
        part = [z for z in traces if z["Perfil"]==q["perfil"]]
        tt = np.array([float(z["t_rel_s"]) for z in part])
        direct = np.array([(float(z[f"V_{vv}_V"])-bv)*(float(z[f"I_{ii}"])-bi)/(av*ai) for z in part])
        corrected = float(np.trapezoid(direct, tt))
        # Rounded archived P and V*I differ by <= 1.1e-7 W.
        ck(q["ensayo"]+": integral afín directa vs identidad energética",
           abs(corrected-float(q["E_PV_afin_J"]))<1e-6, abs(corrected-float(q["E_PV_afin_J"])))
    pairs = read(H/"sensibilidad_afin_4_pares_rep3_NEW1.csv")
    ck("Cuatro pares de rep. 3: signo conservado; IC95 afín n=5 no calculable",
       len(pairs)==4 and all(q["signo_invariante"]=="True" and q["IC95_afin_n5_evaluable"]=="False" for q in pairs))
    budget = read(H/"presupuesto_incertidumbre_NEW1.csv")
    primary = [q for q in budget if q["modelo"]=="primario_INA_R010_sin_Fluke"]
    ck("Presupuesto primario sin Fluke ni OLS", primary and all("Fluke" not in q["documento_fuente"] and "OLS" not in q["ID"] for q in primary))
    ck("Parámetros OLS documentados fuera de la suma primaria",
       all(q["incluido_en_este_modelo"]=="False" for q in budget if q["modelo"]=="parametros_OLS_documentados_NO_suma"))
    ck("Covarianza a,b negativa conservada para ambos canales",
       all(result["ajustes"][s]["cov_a_b"]<0 for s in ("V", "I")))
    ck("Convención GMPP separada del modelo físico",
       any(q["modelo"]=="convencion_GMPP_separada" and abs(float(q["incertidumbre_estandar"])-.0015)<1e-15 for q in budget))
    for key, value in expected["archivos_protegidos"].items():
        ck("SHA-256 protegido: "+key, (R/key).is_file() and sha(R/key)==value)
    for name, value in result["fuentes_sha256"].items():
        ck("Fuente análisis sin cambio: "+name, sha(R/name)==value)
    for name in ("tabla_C5.tex", "tabla_C5_configuracion_contrastacion.csv", "verificacion_tabla_C5.json"):
        text = (H/name).read_text(encoding="utf-8")
        ck("C5 vigente sin etiqueta abierta: "+name, ("pen"+"diente") not in text.lower())
        ck("C5 incorpora caracterización posterior: "+name, "posterior" in text.lower())
    ck("Figuras PDF y PNG existentes", all((H/name).stat().st_size>10000 for name in ("fig_caracterizacion_NEW1.pdf", "fig_caracterizacion_NEW1.png")))
    from PIL import Image
    with Image.open(H/"fig_caracterizacion_NEW1.png") as im:
        ck("Figura PNG 300 dpi", min(im.info.get("dpi", (0, 0)))>=299)
    approved = sum(q["cumple"] for q in checks)
    failed = [q for q in checks if not q["cumple"]]
    names = (
        "17_Caracterizacion_Instrumental_NEW1.csv", "procedencia_NEW1.json", "integridad_fuentes_NEW1.json",
        "analizar_caracterizacion_NEW1.py", "verificar_cumplimiento_NEW1.py", "ajustes_lineales_NEW1.csv",
        "repetibilidad_18_puntos_NEW1.csv", "compatibilidad_4_puntos_historicos_NEW1.csv",
        "presupuesto_incertidumbre_NEW1.csv", "sensibilidad_ganancias_20_contrastes_NEW1.csv",
        "sensibilidad_afin_8_trazas_NEW1.csv", "sensibilidad_afin_4_pares_rep3_NEW1.csv",
        "sensibilidad_afin_15_picos_NEW1.csv", "resultados_caracterizacion_NEW1.json",
        "fig_caracterizacion_NEW1.pdf", "fig_caracterizacion_NEW1.png",
        "tabla_ajustes_NEW1.tex", "tabla_presupuesto_NEW1.tex", "caracterizacion_NEW1_suplemento.tex",
        "respuesta_NEW1.tex",
        "generar_tabla_c5.py", "tabla_C5.tex", "tabla_C5_configuracion_contrastacion.csv", "verificacion_tabla_C5.json")
    artifacts = [H/name for name in names]
    report = dict(
        estado="VERIFICADO_EN_EL_ALCANCE_DECLARADO" if not failed else "DISCREPANCIAS",
        significado="Comprobación funcional complementaria y sensibilidad condicional; sin certificación acreditada ni corrección afín de las 175 corridas.",
        comprobaciones=len(checks), aprobadas=approved, fallidas=len(failed), codigo_salida=0 if not failed else 1,
        resumen=result, resultados_por_criterio=checks,
        originales_protegidos_verificados=len(expected["archivos_protegidos"]),
        originales_modificados=sum(not q["cumple"] for q in checks if q["criterio"].startswith("SHA-256 protegido")),
        sha256_artefactos={p.relative_to(R).as_posix(): sha(p) for p in artifacts},
    )
    matrix = [
        ("C5.1", "Configuración y caracterización complementaria", "90 lecturas; 18 puntos nominales; 5 repeticiones"),
        ("NEW-1.1", "Linealidad y compatibilidad nominal", f"18/18 En<=1; máximo {result['E_n_max']:.6f}; OLS condicional por canal"),
        ("NEW-1.2", "Presupuesto y covarianza sin doble cómputo", "Primario INA226–R010 separado de OLS/Fluke y de la convención 0,30 %"),
        ("NEW-1.3", "Robustez relativa y límite afín", "Ganancias: 20/20 contrastes; afín: 8 trazas, 4 pares rep. 3; 167 resúmenes no identificables"),
        ("NEW-1.4", "Coherencia histórica y trazabilidad", "En,V histórico=1,194 conservado; sin certificado individual acreditado ni atribución causal"),
        ("NEW-1.5", "Integridad documental y de los originales", f"{len(expected['archivos_protegidos'])} archivos protegidos cotejados SHA-256"),
    ]
    with (H/"matriz_cumplimiento_NEW1.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["requisito", "verificacion", "resultado", "CUMPLE", "alcance", "archivo_SHA256"])
        w.writeheader()
        for ident, title, value in matrix:
            w.writerow(dict(requisito=ident, verificacion=title, resultado=value, CUMPLE=not failed,
                            alcance="Funcional y relativo; no calibración acreditada ni comprobación afín de 20 IC95",
                            archivo_SHA256="informe_verificacion_NEW1.json; integridad_fuentes_NEW1.json"))
    (H/"informe_verificacion_NEW1.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    v, i = result["ajustes"]["V"], result["ajustes"]["I"]
    lines = [
        "# Verificación instrumental complementaria de C5 / NEW-1", "",
        f"**Resultado: {approved}/{len(checks)} comprobaciones aprobadas.** {len(failed)} discrepancias; {report['originales_modificados']} originales alterados.", "",
        "Registros complementarios posteriores del 4 de diciembre de 2026. El Fluke 87V carece de certificado acreditado y número de serie archivados. Las condiciones y la fecha constan en los registros aportados; no se atribuye una calibración histórica contemporánea.", "",
        "| Canal | n | Ganancia a ± SE | Offset b ± SE | R² | s_yx | Máximo residuo OLS |",
        "|---|---:|---:|---:|---:|---:|---:|",
        f"| Tensión | 45 | {v['a']:.10f} ± {v['se_a']:.8f} | {1000*v['b']:.6f} ± {1000*v['se_b']:.6f} mV | {v['R2']:.10f} | {1000*v['s_yx']:.6f} mV | {1000*v['residuo_linealidad_max_abs']:.6f} mV |",
        f"| Corriente | 45 | {i['a']:.10f} ± {i['se_a']:.8f} | {1000*i['b']:.6f} ± {1000*i['se_b']:.6f} mA | {i['R2']:.10f} | {1000*i['s_yx']:.6f} mA | {1000*i['residuo_linealidad_max_abs']:.6f} mA |", "",
        "OLS trata la referencia x como fija. Sus errores estándar son condicionales; las incertidumbres persistentes del multímetro no se reducen dividiendo por la raíz del número de lecturas. Se conserva cov(a,b) en la inversión. La ganancia de corriente (0,1223 %) se compara con el conjunto INA226–R010 ±1 %, no con la ganancia de 0,1 % del CI aislado.", "",
        f"Los 18 puntos cumplen En nominal <=1; máximo {result['E_n_max']:.6f}. Se usan límites de especificación rectangulares, k=2, no incertidumbres acreditadas. Fluke: ±(0,05 % lectura+0,010 V) y ±(0,2 % lectura+0,020 A); Hi-Res no elimina el término de dígitos. La cuantización y las diferencias firmadas se verifican lectura por lectura; los relativos a referencia cero permanecen indefinidos.", "",
        "CSV 5 conserva 4/4 pares dentro de la suma de límites y 3/4 con En<=1 simultáneo; En,V=1,194 a 5,01 V permanece sin suavizar. La condición de tensión a corriente nula fue declarada para el nuevo ensayo; CSV 17 no mide simultáneamente el otro canal y no demuestra la causa de la discrepancia histórica.", "",
        "## Presupuestos separados", "",
        "El presupuesto primario INA226–R010 no usa el Fluke ni el ajuste posterior. La tabla conserva las contribuciones primitivas, la repetibilidad por punto, el modelo alternativo OLS con su covarianza y la convención GMPP en grupos separados. No se suman tolerancias de ganancia ya absorbidas por el ajuste, ni se añade de nuevo cuantización/Tipo A a s_yx. La propagación alternativa de potencia presenta rho=0 y la cota rho=1 entre canales.", "",
        f"Ejemplo nominal 18,25 V / 2,74 A: U_abs primario(k=2)={result['presupuesto_primario_ejemplo']['U_abs_potencia_k2_pct']:.6f} %. El escenario alternativo OLS es condicional, no sustituye ni reduce retrospectivamente la incertidumbre histórica.", "",
        "## Robustez que permiten los archivos", "",
        "Las 175 eficiencias, 35 medias, 20 contrastes emparejados y 20 razones de energía son invariantes a <1e-12 para 441 pares de ganancias comunes en [0,95;1,05]. El signo y la clasificación de los IC95 se conservan en 20/20 contrastes. Esto exige el mismo factor estable en ambos términos del cociente y no implica cancelación de offsets.", "",
        f"Para la transformación afín posterior solo son identificables ocho trazas completas y sus quince curvas de referencia originales: cambio máximo en eta_E={result['sensibilidad_afin']['max_desplazamiento_eta_pp']:.9f} pp y en las cuatro diferencias de repetición 3={result['sensibilidad_afin']['max_desplazamiento_delta_pp_rep3']:.9f} pp. Los cuatro signos se conservan. No se calcula significancia afín con n=5 a partir de un solo par por contraste.", "",
        "Los otros 167 registros contienen energías resumidas; sin las integrales de V(t) e I(t) no puede identificarse el efecto de los offsets. No se afirma una corrección afín completa ni invariancia de los 20 IC95 tras dicha corrección. El usuario autorizó expresamente trabajar con estos registros y declarar este límite.", "",
        "E_corr = [E - b_I ∫V dt - b_V ∫I dt + b_V b_I T] / (a_V a_I).", "",
        "## Reproducción", "",
        "Desde la raíz del repositorio, con numpy, scipy y matplotlib disponibles:", "",
        "~~~text",
        "python validacion_experimental/observacion_4/c5/analizar_caracterizacion_NEW1.py",
        "python validacion_experimental/observacion_4/c5/generar_tabla_c5.py",
        "python validacion_experimental/observacion_4/c5/verificar_cumplimiento_NEW1.py",
        "~~~", "",
        "El JSON contiene comprobaciones individuales y SHA-256. La matriz identifica el alcance. Los CSV originales, las simulaciones y el firmware físico permanecen intactos.", "",
        "## SHA-256 de los artefactos", "", "| Archivo | SHA-256 |", "|---|---|",
    ]
    lines += [f"| {p.name} | {sha(p)} |" for p in artifacts]
    if failed:
        lines += ["", "## Discrepancias", ""] + [str(q) for q in failed]
    (H/"INFORME_VERIFICACION_NEW1.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    print(json.dumps(dict(comprobaciones=len(checks), aprobadas=approved, fallidas=len(failed),
                          originales_modificados=report["originales_modificados"], discrepancias=failed), ensure_ascii=False))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(audit())
