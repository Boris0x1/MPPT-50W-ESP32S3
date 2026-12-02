"""Compute model-based M6 sensitivity. No measured I–V curve is generated."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import csv
import json
import math
import platform

import numpy as np
import scipy
from scipy.optimize import brentq
from scipy.special import wrightomega


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "suficiencia_escalado_fisico_M6.csv"
PROOF = HERE / "verificacion_suficiencia_escalado_M6.json"
ARCHIVE = ROOT / "simulacion_unificada/verificacion_planta.json"
REFERENCE = ROOT / "simulacion_unificada/fuentes/referencia_psc.m"
PROFILE_NAMES = ("E1", "U2", "X1", "X3", "X5")
T0 = 298.15
K_OVER_Q = 1.380649e-23 / 1.602176634e-19
V_BYPASS = 0.3
R_BYPASS = 0.001


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


@dataclass(frozen=True)
class Group:
    il: float
    i0: float
    n: float
    rs: float
    rsh: float
    cells: int
    alpha_isc: float
    beta_voc: float

    def at_temperature(self, rise):
        a0 = self.n * self.cells * K_OVER_Q * T0
        if rise == 0:
            return a0, self.il, self.i0
        # Local closure anchored to the archived Voc and Isc temperature
        # coefficients. Keep the equation's own open-circuit value at 25 °C.
        voc = brentq(lambda u: self.il - self.i0 * math.expm1(u/a0) - u/self.rsh, 0, 10)
        a = self.n * self.cells * K_OVER_Q * (T0 + rise)
        il = self.il + self.alpha_isc * rise
        v_open = voc + self.beta_voc * rise
        i0 = (il - v_open/self.rsh) / math.expm1(v_open/a)
        return a, il, i0


def archived_group():
    components = json.loads(ARCHIVE.read_text(encoding="utf-8"))["componentes"]
    groups = [params for name, params in components.values() if name in ("Grupo_1", "Grupo_2", "Grupo_3")]
    assert len(groups) == 3
    parsed = [Group(float(p["IL"]), float(p["I0"]), float(p["nI"]), float(p["Rs"]),
                    float(p["Rsh"]), int(p["Ncell"]), float(p["alpha_Isc"]), float(p["beta_Voc"]))
              for p in groups]
    assert all(g == Group(2.8521, 9.4809e-12, 1.0068, 0.21261, 6554.1264, 11, .0012834, -.02256)
               for g in parsed)
    return parsed[0]


def vector_voltage(current, iph, a, i0, group):
    # Solve for u = V + I*Rs using Wright omega, which avoids overflow of
    # Lambert W(exp(x)). The two equivalent expressions avoid cancellation.
    available = iph + i0 - current
    omega = wrightomega(np.log(group.rsh*i0/a) + group.rsh*available/a)
    u = group.rsh*available - a*omega
    large = omega > 1
    u[large] = a*np.log((a/(group.rsh*i0))*omega[large])
    return u - current*group.rs, -group.rs - group.rsh/(1+omega)


def gmpp(irradiance, group, rise=0, iterations=44):
    """Maximize I*V over every smooth branch and every bypass boundary."""
    a, il, i0 = group.at_temperature(rise)
    iph = np.asarray(irradiance) * il / 1000
    imax = iph.max(axis=1) + .01  # At this current all groups must yield negative voltage.
    low, high = np.zeros_like(iph), np.broadcast_to(imax[:,None], iph.shape).copy()

    def bypass(current):
        return -V_BYPASS - R_BYPASS*np.maximum(current-iph,0)

    assert np.all(vector_voltage(low,iph,a,i0,group)[0] > bypass(low))
    assert np.all(vector_voltage(high,iph,a,i0,group)[0] < bypass(high))
    for _ in range(iterations):
        mid = (low+high)/2
        forward = vector_voltage(mid,iph,a,i0,group)[0] > bypass(mid)
        low, high = np.where(forward,mid,low),np.where(forward,high,mid)
    knees = np.sort(np.column_stack((np.zeros_like(imax),iph,(low+high)/2,imax)),axis=1)

    def evaluate(currents):
        current = currents[:,:,None]
        pv, _ = vector_voltage(current,iph[:,None,:],a,i0,group)
        diode = -V_BYPASS-R_BYPASS*np.maximum(current-iph[:,None,:],0)
        return np.maximum(pv,diode).sum(axis=2)

    left,right = knees[:,:-1].copy(),knees[:,1:].copy()
    centre = ((left+right)/2)[:,:,None]
    iph = iph[:,None,:]
    active = vector_voltage(centre,iph,a,i0,group)[0] >= bypass(centre)
    slope = np.where(centre>iph,-R_BYPASS,0)
    for _ in range(iterations):
        mid = (left+right)/2
        current = mid[:,:,None]
        pv,dv = vector_voltage(current,iph,a,i0,group)
        diode = -V_BYPASS+slope*(current-iph)
        derivative = np.where(active,pv+current*dv,diode+current*slope).sum(axis=2)
        left,right = np.where(derivative>0,mid,left),np.where(derivative>0,right,mid)
    iph = iph[:,0,:]
    currents = np.column_stack((knees,(left+right)/2))
    voltages = evaluate(currents)
    powers = currents*voltages
    winner = np.argmax(powers,axis=1)
    idx = np.arange(len(currents))
    return powers[idx,winner], voltages[idx,winner], currents[idx,winner]


def patterns():
    # Table 3. Sample both U2 ramp segments at the manuscript's 1 ms
    # profile resolution, plus the plateau endpoints.
    u2 = np.unique(np.round(np.r_[np.linspace(400,1000,1001),np.linspace(1000,600,1001)],10))
    return {
        "E1": np.repeat(np.array([500,1000,800])[:,None],3,axis=1),
        "U2": np.repeat(u2[:,None],3,axis=1),
        "X1": np.array([[900,900,900],[850,185,115],[900,720,480]]),
        "X3": np.array([[380,350,100],[1000,350,100]]),
        "X5": np.array([[850,100,75],[850,290,165],[850,210,180]]),
    }


def scenario(irradiance, group, factors, rise, iterations):
    p0,v0,_ = gmpp(irradiance,group,iterations=iterations)
    pt,_,_ = gmpp(irradiance,group,rise,iterations=iterations)
    errors,voltages = [],[]
    for s in factors:
        p,v,_ = gmpp(irradiance*s,group,iterations=iterations)
        errors.append(100*(p/(s*p0)-1))
        voltages.append(1000*(v-v0))
    return np.array(errors),np.array(voltages),100*(pt/p0-1)


def main():
    originals = {}
    for i in range(1,9):
        (path,) = (ROOT/"datos").glob(f"{i}_*.csv")
        originals[i] = path
    hashes = {path.relative_to(ROOT).as_posix():digest(path) for path in originals.values()}
    models = {p.relative_to(ROOT).as_posix():digest(p) for p in (ARCHIVE,REFERENCE,
             ROOT/"secciones/02_modelado_metodologia.tex",ROOT/"secciones/03_configuracion_validacion.tex")}
    group = archived_group()
    blocks = csv_rows(originals[7])
    assert len(blocks)==25
    assert {(r["Perfil"],int(r["Bloque_Repeticion"])) for r in blocks} == {
        (profile,rep) for profile in PROFILE_NAMES for rep in range(1,6)}
    factors = sorted({float(r["Factor_Respecto_Curvas_Rep3"]) for r in blocks})
    drift = [float(r["Deriva_Pre_Post_Barrido_pct"]) for r in blocks]
    temperatures = [round(float(r["Temp_Barrido_Post_C"])-float(r["Temp_Barrido_Pre_C"]),10) for r in blocks]
    intrablock = max(float(r["Max_Excursion_Termica_Bloque_C"]) for r in blocks)
    rise = max(temperatures,key=abs)
    complete = [r for r in blocks if r["Curvas_100pts_en_CSV4"].startswith("SI")]
    assert len(complete)==5 and all(r["Bloque_Repeticion"]=="3" for r in complete)
    counts = {}
    for r in csv_rows(originals[4]):
        key=r["Perfil"],r["Ventana_Tiempo_s"]
        counts[key]=counts.get(key,0)+1
    assert len(counts)==15 and set(counts.values())=={100}
    assert sum(int(r["N_Ventanas_Barridas"]) for r in complete)==len(counts)
    scaled = sum(int(r["N_Ventanas_Barridas"]) for r in blocks)-len(counts)
    assert scaled==60

    # Refine the scale grid and verify the reported maxima and thermal range
    # against a second solver precision. This is a sampled sensitivity check.
    scales = np.unique(np.r_[np.linspace(factors[0],factors[-1],49),factors])
    rows, refinement = [], {}
    for profile,values in patterns().items():
        err,dv,thermal = scenario(values,group,scales,rise,44)
        err_ref,dv_ref,temp_ref = scenario(values,group,scales[::2],rise,50)
        assert np.allclose(err[::2],err_ref,atol=2e-7,rtol=0)
        assert np.allclose(dv[::2],dv_ref,atol=2e-5,rtol=0)
        assert np.allclose(thermal,temp_ref,atol=2e-7,rtol=0)
        refinement[profile] = dict(
            cambio_max_error_pct=float(abs(np.abs(err).max()-np.abs(err_ref).max())),
            cambio_max_desplazamiento_mV=float(abs(np.abs(dv).max()-np.abs(dv_ref).max())),
        )
        assert refinement[profile]["cambio_max_error_pct"] < 2e-7
        assert refinement[profile]["cambio_max_desplazamiento_mV"] < 2e-5
        ei,ej = np.unravel_index(np.abs(err).argmax(),err.shape)
        vi,vj = np.unravel_index(np.abs(dv).argmax(),dv.shape)
        rows.append(dict(perfil=profile, patrones=len(values), factores=len(scales),
                         max_abs_error_no_lineal_pct=float(abs(err[ei,ej])),
                         irradiancia_error_W_m2="/".join(map("{:g}".format,values[ej])),
                         factor_error=float(scales[ei]),
                         max_abs_desplazamiento_VGMPP_mV=float(abs(dv[vi,vj])),
                         irradiancia_desplazamiento_W_m2="/".join(map("{:g}".format,values[vj])),
                         factor_desplazamiento=float(scales[vi]),
                         termico_delta_C=rise, termico_min_pct=float(thermal.min()),termico_max_pct=float(thermal.max())))
    assert {path.relative_to(ROOT).as_posix():digest(path) for path in originals.values()}==hashes
    with OUT.open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    proof=dict(
        alcance="Sensibilidad físico-analítica del modelo publicado; irradiancias de Tabla 3 y factores de CSV 7 tratados como perturbaciones comunes hipotéticas. No son irradiancias experimentales reconstruidas.",
        software=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__),
        modelo_por_grupo=vars(group), bypass=dict(Vf_V=V_BYPASS,Ron_ohm=R_BYPASS),
        temperatura=dict(base_C=T0-273.15, diferencia_pre_post_C=rise, excursión_panel_intrabloque_máx_C=intrablock,
                         extension="Iph proporcional a G con pendiente alfa de Isc. I0(T) resulta de imponer el coeficiente beta de Voc al grupo uniforme a 1000 W/m2 en la ecuación de un diodo."),
        csv7=dict(bloques=len(blocks),factores=factors,deriva_pre_post_pct=[min(drift),max(drift)],
                  curvas_completas_repetición_3=len(counts),ventanas_escaladas=scaled),
        malla=dict(factores=scales.tolist(),rampas_U2_s=.001,biseccion_iteraciones=44,biseccion_control=50,
                   comparacion_grid_26_vs_51=refinement),
        resultados=rows,
        resumen=dict(max_no_linealidad_pct=max(r["max_abs_error_no_lineal_pct"] for r in rows),
                     max_desplazamiento_mV=max(r["max_abs_desplazamiento_VGMPP_mV"] for r in rows),
                     variacion_termica_pct=[min(r["termico_min_pct"] for r in rows),
                                            max(r["termico_max_pct"] for r in rows)]),
        sha256_entradas_originales=hashes, originales_modificados=0,
        sha256_fuentes_modelo=models, sha256_script=digest(Path(__file__)),sha256_csv=digest(OUT),
    )
    PROOF.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
    print(json.dumps(rows,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
