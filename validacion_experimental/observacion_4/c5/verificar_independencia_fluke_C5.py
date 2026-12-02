"""Comprueba las cifras de campaña y el presupuesto de S3 sin leer el CSV 5."""
from collections import defaultdict
import csv
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import shutil
from statistics import mean, stdev
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[3]
CAMPAIGN = Path("validacion_experimental/campana_175_revision/datos")
M5 = Path("validacion_experimental/observacion_5")
PAIRS = {
    "Adaptive Meng / Meng V/I": ("Meng V/I+", "Meng V/I original"),
    "Final / P&O": ("Combinación+ final", "P&O ajustado (h=0.004)"),
    "Final / P&O with probing": ("Combinación+ final", "Sondeo previo"),
    "Final / sin sondeo periódico": ("Combinación+ final", "Combinación+ sin sondeo"),
}
TRACES = (
    ("PO_004", "PO", "PO"),
    ("MengVI_Plus", "MengPlus", "MengPlus"),
    ("Comb_Plus", "Comb", "Comb"),
    ("Comb_Plus_SinSondeo", "SinSondeo", "SinSondeo"),
)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def grouped(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    return groups


def integrate(time, signal):
    return math.fsum((t1-t0)*(v1+v0)/2 for t0,t1,v0,v1 in zip(time,time[1:],signal,signal[1:]))


def check_s3(files):
    """Reejecuta el presupuesto original en una carpeta sin datos del Fluke."""
    scripts = [M5/name for name in ("integrar_registros_cierre.py", "auditoria_integral.py", "propagar_gum_trazas.py")]
    metadata = [M5/name for name in ("verificacion.json", "fuentes_cierre_bloques.json")]
    outputs = [M5/name for name in ("presupuesto_actualizado_8_trazas.csv", "presupuesto_actualizado_diferencias.csv")]
    with TemporaryDirectory(prefix="c5_sin_fluke_") as location:
        work = Path(location)
        for relative in [*files,*scripts,*metadata]:
            dest = work/relative
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/relative,dest)
        # El script histórico pedía las copias de Descargas. En esta ejecución
        # se emplea la copia archivada, con la misma huella documentada.
        meta_path = work/metadata[1]
        sources = json.loads(meta_path.read_text(encoding="utf-8"))
        for item in sources.values():
            archived = work/item["copy"]
            assert digest(archived)==item["sha256"], archived
            item["source"] = str(archived)
        meta_path.write_text(json.dumps(sources),encoding="utf-8")
        assert not list(work.rglob("*Fluke*.csv"))
        result = subprocess.run([sys.executable,"-B","-X","utf8",str(work/scripts[0])],
                                cwd=work,capture_output=True,text=True,encoding="utf-8")
        if result.returncode:
            raise RuntimeError(result.stderr or result.stdout)
        counts = {}
        for relative in outputs:
            measured, archived = read(work/relative),read(ROOT/relative)
            assert len(measured)==len(archived)
            differences = []
            for row, supplied in zip(measured,archived):
                assert row.keys()==supplied.keys()
                for name, value in row.items():
                    if value != supplied[name]:
                        differences.append(abs(float(value)-float(supplied[name])))
                        assert math.isclose(float(value),float(supplied[name]),rel_tol=1e-11,abs_tol=2e-10),name
            counts[relative.name] = {"filas":len(measured),"max_diferencia_numerica":max(differences,default=0.0)}
    return counts, [*scripts,*metadata,*outputs]


def verify():
    files = {}
    for number in (1,2,3,4,6,7):
        directory = CAMPAIGN if number <= 4 else M5
        path, = (ROOT/directory).glob(f"{number}_*.csv") if number != 6 else (
            ROOT/directory/"6_Caracterizacion_Termica_Shunt_R010.csv",)
        files[number] = path.relative_to(ROOT)
    campaign, stats, traces, iv = (read(ROOT/files[n]) for n in (1,2,3,4))
    assert (len(campaign),len(stats),len(traces),len(iv))==(175,35,5002,1500)
    by_id = {row["ensayo_id"]:row for row in campaign}
    by_block = {(row["perfil"],int(row["repeticion_independiente"]),row["algoritmo"]):i
                for i,row in enumerate(campaign)}
    assert len(by_id)==len(by_block)==175
    energies = [(float(row["E_PV_capturada_J"]),float(row["E_GMPP_barrido_IV_J"])) for row in campaign]
    assert all(a>0 and b>0 for a,b in energies)
    groups = grouped(range(len(campaign)),lambda i:(campaign[i]["perfil"],campaign[i]["algoritmo"]))
    assert len(groups)==35 and all(len(g)==5 for g in groups.values())
    paired_rel = M5/"validacion_libre_denominador_y_rep3_M6.csv"
    contrasts = read(ROOT/paired_rel)
    keys = [(row["perfil"],row["contraste"]) for row in contrasts]
    assert len(keys)==len(set(keys))==20
    pairs = [[(by_block[profile,r,PAIRS[name][0]],by_block[profile,r,PAIRS[name][1]]) for r in range(1,6)]
             for profile,name in keys]
    assert all(energies[a][1]==energies[b][1] for pair in pairs for a,b in pair)

    def metrics(gain):
        scaled = [(gain*a,gain*b) for a,b in energies]
        efficiencies = [100*a/b for a,b in scaled]
        means = [mean(efficiencies[i] for i in idx) for idx in groups.values()]
        deltas = [mean(efficiencies[a]-efficiencies[b] for a,b in pair) for pair in pairs]
        ratios = [mean(scaled[a][0]/scaled[b][0] for a,b in pair) for pair in pairs]
        return efficiencies,means,deltas,ratios

    original = metrics(1.0)
    eta_round = max(abs(value-float(row["eta_E_pct"])) for value,row in zip(original[0],campaign))
    assert eta_round<2e-6
    stats_round = []
    for row in stats:
        idx = groups[row["Perfil"],row["Algoritmo"]]
        values = [original[0][i] for i in idx]
        captured = [energies[i][0] for i in idx]
        checks = {"eta_E_Media_pct":mean(values),"eta_E_SD_pct":stdev(values),
                  "eta_E_IC95_pp":2.7764451051977987*stdev(values)/math.sqrt(5),
                  "E_PV_Media_J":mean(captured),"E_PV_SD_J":stdev(captured)}
        stats_round.extend(abs(value-float(row[name])) for name,value in checks.items())
    assert max(stats_round)<3e-6
    for row,delta,ratio in zip(contrasts,original[2],original[3]):
        assert abs(delta-float(row["delta_eta_media_pp"]))<1e-12
        assert abs(100*(ratio-1)-float(row["razon_directa_media_pct"]))<1e-12

    errors = [0.0]*4
    grid = [n/1000 for n in range(950,1051,5)]
    for gv,gi in product(grid,repeat=2):
        for i,(observed,baseline) in enumerate(zip(metrics(gv*gi),original)):
            errors[i] = max(errors[i],max(abs(a-b) for a,b in zip(observed,baseline)))
    assert max(errors)<1e-12

    curves = grouped(iv,lambda row:(row["Perfil"],row["Ventana_Tiempo_s"]))
    assert len(curves)==15 and all(len(v)==100 for v in curves.values())
    iv_error = max(abs(float(r["V_barrido_V"])*float(r["I_barrido_A"])-float(r["P_calculada_W"])) for r in iv)
    assert iv_error<2e-6
    peaks = {key:max(float(r["P_calculada_W"]) for r in rows) for key,rows in curves.items()}
    trace_ids, integration_errors, trace_power_errors = set(),[],[]
    for profile,rows in grouped(traces,lambda row:row["Perfil"]).items():
        time = [float(row["t_rel_s"]) for row in rows]
        reference = [float(row["GMPP_barrido_IV_W"]) for row in rows]
        for (p,window),peak in peaks.items():
            if p != profile:
                continue
            start,end = map(float,window.split(" - "))
            selected = [value for t,value in zip(time,reference) if start<=t<end or t==end==time[-1]]
            assert selected and max(abs(value-peak) for value in selected)<1e-8
        b = integrate(time,reference)
        for p_col,i_col,id_col in TRACES:
            ident, = {row[f"ID_{id_col}_CSV1"] for row in rows}
            trace_ids.add(ident)
            power = [float(r[f"P_{p_col}_W"]) for r in rows]
            trace_power_errors.append(max(abs(p-float(r[f"V_{p_col}_V"])*float(r[f"I_{i_col}_A"]))
                                          for r,p in zip(rows,power)))
            run = by_id[ident]
            integration_errors.extend([abs(integrate(time,power)-float(run["E_PV_capturada_J"])),
                                       abs(b-float(run["E_GMPP_barrido_IV_J"]))])
    assert len(trace_ids)==8 and max(trace_power_errors)<2e-7 and max(integration_errors)<1e-7

    budget, audited = check_s3(files.values())
    return {
        "correcciones_fluke_aplicadas_a_campana":False,
        "reproduccion_sin_csv_5":{
            "alcance":"Los resultados archivados se reproducen a la precisión de exportación sin parámetros derivados del contraste estático.",
            "corridas_sin_ajuste":len(campaign),"trazas_sin_ajuste":len(trace_ids),
            "curvas_sin_ajuste":len(curves),
            "corridas_con_ajuste_desde_csv_5":0,"trazas_con_ajuste_desde_csv_5":0,"curvas_con_ajuste_desde_csv_5":0,
            "residuo_max_eta_exportada_pp":eta_round,"residuo_max_estadisticas_exportadas":max(stats_round),
            "residuo_max_integrales_J":max(integration_errors),
            "residuo_max_trazas_P_igual_VI_W":max(trace_power_errors),"residuo_max_barridos_P_igual_VI_W":iv_error,
        },
        "dependencia_presupuesto_GUM_S3_respecto_a_fluke":False,
        "reproduccion_presupuesto_s3":{
            "tablas":budget,
            "entradas_fisicas":"Máximos del INA226 SBOS547C, R010 nominal ±1 %, registro térmico CSV 6 y deriva pre/post del CSV 7; sensibilidades evaluadas con las trazas y máximos I–V.",
        },
        "invariancia_relativa_cancelacion_ganancia":{
            "alcance":"El factor común positivo g_V*g_I se cancela algebraicamente. La malla numérica comprueba el redondeo, con ganancias iguales en cada par de energías del cociente.",
            "rango_por_canal":[grid[0],grid[-1]],"pares_ganancia":len(grid)**2,
            "corridas":len(campaign),"grupos":len(groups),"contrastes":len(contrasts),"razones":len(contrasts),
            "tolerancia":1e-12,"max_diferencias":dict(zip(("eta_E_pp","media_eta_E_pp","delta_eta_E_pp","razon_E_A_E_B"),errors)),
        },
        "reclamo_exactitud_absoluta_certificada":False,
        "estado_cierre_C5_NEW1":"Cerrada en el alcance metodologico declarado (comprobacion funcional sin reclamo de calibracion acreditada)",
        "elementos_pendientes_verificacion":[],
        "sha256_fuentes_verificacion":{p.as_posix():digest(ROOT/p) for p in [*files.values(),paired_rel,*audited]},
    }


if __name__=="__main__":
    print(json.dumps(verify(),ensure_ascii=False,indent=2))
