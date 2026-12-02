"""Independent M5 calculation from archived measurements and declared Type-B models."""
from collections import defaultdict
from decimal import Decimal, ROUND_CEILING
from itertools import product
from pathlib import Path
import csv
import json
import sys

import numpy as np
from pypdf import PdfReader
from scipy.stats import shapiro, t as student_t


root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
f28 = Path("validacion_experimental/observacion_5")
manifest = json.loads((root / f28 / "validacion_hipotesis_M5_M6.json").read_text(encoding="utf-8"))
summary = manifest["resumen"]
sources = [root / path for path in manifest["sha256_entradas_originales"]]
assert {int(p.name.split("_")[0]) for p in sources} == {1, 3, 4, 5, 6, 7}


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def audit_equal(real, expected):
    np.testing.assert_allclose(real, expected, rtol=8e-12, atol=5e-12)


def column(data, name):
    return np.fromiter((float(row[name]) for row in data), dtype=float)


data = {int(p.name.split("_")[0]): records(p) for p in sources}
decomp = records(root / f28 / "descomposicion_cancelacion_vs_03pct_M5_M6.csv")

# Shunt thermal envelope, with four decimal places in milliohms at either endpoint.
thermal = defaultdict(list)
upper = []
h = Decimal("0.00005")
for row in data[6]:
    r0 = Decimal(row["R_shunt_t0_mOhm"])
    rt = Decimal(row["R_shunt_t6s_mOhm"])
    thermal[float(row["Duracion_Pulso_s"])].append(float(100 * (rt-r0) / r0))
    upper.append(100 * ((rt+h)/(r0-h) - 1))
envelope = max(upper).quantize(Decimal(".001"), rounding=ROUND_CEILING)
audit_equal(float(envelope), summary["dominio_transferencia_termica"]["envolvente_termica_adoptada_pct"])
audit_equal(max(thermal[6]), summary["dominio_transferencia_termica"]["deriva_max_6s_pct"])
audit_equal(max(thermal[60]), summary["dominio_transferencia_termica"]["deriva_max_60s_pct"])
thermal_rel = float(envelope) / 100
drift_by_profile = defaultdict(float)
for row in data[7]:
    profile = row["Perfil"]
    drift_by_profile[profile] = max(drift_by_profile[profile], float(row["Deriva_Pre_Post_Barrido_pct"])/100)
    assert all(component in row["Hardware_Adquisicion"] for component in ("INA226","R010"))
drift = max(drift_by_profile.values())

# Manufacturer limits under the ranges assumed in S3, with two combination rules.
fluke = []
gain_current_bound = (1.001/0.99) - 1
for row in data[5]:
    vf, af = (float(row[k]) for k in ("V_Multimetro_Fluke87V_V","I_Multimetro_Fluke87V_A"))
    v, a = (float(row[k]) for k in ("V_INA226_ESP32_V","I_INA226_ESP32_A"))
    delta = np.abs(np.array([vf - v, af - a]))
    cm = abs(vf - 12.) / (0.01 * 10**(126/20))
    ina = np.array([vf/1000 + .0075 + .00125/2,
                    af*gain_current_bound + (.001+.00025/2+cm)/.99])
    meter = np.array([vf*.0005 + .01, af*.002 + 2*.01])
    en = delta / (2*np.sqrt((ina**2+meter**2)/3))
    audit_equal(en, summary["fluke_En_por_punto"][row["Punto_Prueba"]])
    fluke.append(dict(punto=row["Punto_Prueba"], V_Fluke=vf, diferencia_V_mV=float(delta[0]*1000),
                      limite_aditivo_V_mV=float((ina+meter)[0]*1000), En_V=float(en[0]), En_I=float(en[1]),
                      dentro_limites=bool(np.all(delta<=ina+meter)), dentro_En=bool(np.all(en<=1))))
    if vf == 5.01:
        narrower_bound_mV = (ina[0]+vf*.0005+.001)*1000
        narrower_en = delta[0]/(2*np.sqrt((ina[0]**2+(vf*.0005+.001)**2)/3))

n_additive = sum(row["dentro_limites"] for row in fluke)
n_en = sum(row["dentro_En"] for row in fluke)
assert (n_additive, n_en) == (summary["fluke_pares_en_envolvente"], summary["fluke_pares_En_le_1"])

# Recover the peaks from the independent I-V sweeps and align their five time windows.
iv = defaultdict(list)
for row in data[4]:
    iv[row["Perfil"], row["Ventana_Tiempo_s"]].append(row)
assert len(iv) == 15 and all(len(rows)==100 for rows in iv.values())
windows = defaultdict(list)
for (profile, label), rows in iv.items():
    peak = max(rows, key=lambda row: float(row["P_calculada_W"]))
    v, a, power = [float(peak[k]) for k in ("V_barrido_V","I_barrido_A","P_calculada_W")]
    lower, upper_time = (float(value) for value in label.split(" - "))
    windows[profile].append((lower,upper_time,a,v,power))

header_fields = [
    ("P&O ajustado (h=0.004)", "PO_004", "PO", "PO"),
    ("Meng V/I+", "MengVI_Plus", "MengPlus", "MengPlus"),
    ("Combinación+ final", "Comb_Plus", "Comb", "Comb"),
    ("Combinación+ sin sondeo", "Comb_Plus_SinSondeo", "SinSondeo", "SinSondeo"),
]
instruments = np.array([.001,.001,.01])
offset = np.array([.0075,.001])
offset_change = np.array([.0025,.001])
half_step = np.array([.00125,.00025]) / 2
trace_results = {}
s3_bounds = []
nominal = []
for profile in ("X1","X3"):
    rows = [row for row in data[3] if row["Perfil"]==profile]
    time = column(rows,"t_rel_s")
    dt = np.diff(time)
    w = np.r_[dt[0],dt[:-1]+dt[1:],dt[-1]]/2
    ref_points = np.zeros((len(time),3))
    covered = np.zeros(len(time),dtype=int)
    for start,end,i,v,p in windows[profile]:
        mask=(time>=start) & ((time<end) | ((time==end)&(time==time[-1])))
        ref_points[mask] = i,v,p
        covered += mask
    assert np.all(covered==1)
    reference = column(rows, "GMPP_barrido_IV_W")
    audit_equal(ref_points[:,2], reference)
    B = w @ reference
    SB = w @ ref_points[:,:2] / B
    trace_capture = {}
    for alg,pcol,icol,idcol in header_fields:
        i = column(rows,f"I_{icol}_A")
        v = column(rows,f"V_{pcol}_V")
        power = column(rows,f"P_{pcol}_W")
        assert np.max(abs(power-v*i))<2e-6
        A = w @ power
        eta = 100*A/B
        trial, = {row[f"ID_{idcol}_CSV1"] for row in rows}
        SA = np.array([w@i,w@v])/A
        trace_capture[alg] = (eta, SA, i, v)
        # Difference quotient of the fixed common additive term, using the exact energy ratio.
        eps = 1e-5
        slope_num = (eta*(1+eps*SA)/(1+eps*SB)-eta*(1-eps*SA)/(1-eps*SB))/(2*eps)
        np.testing.assert_allclose(slope_num,eta*(SA-SB),rtol=2e-5,atol=3e-9)
        np.testing.assert_allclose(100*(1.01*A)/(1.01*B),eta,rtol=1e-15)
        trace_results[trial] = (SA,SB,eta)
    # Recompute S3's conservative limits without using F28 threshold constants.
    eta_f,s_f,i_f,v_f = trace_capture["Combinación+ final"]
    eta_p,s_p,i_p,v_p = trace_capture["P&O ajustado (h=0.004)"]
    delta = eta_f - eta_p
    for degrees,scenario in ((0,"stable_CI"),(165,"rated_CI_difference")):
        u_cm = 24 / (10**(126/20) * .01*np.sqrt(3))
        u_R, u_D = np.array([thermal_rel,drift_by_profile[profile]])/np.sqrt(3)
        u_qv,u_qi = 2*half_step/np.sqrt(12)
        fixed = (eta_f*s_f - eta_p*s_p - delta*SB)*offset/np.sqrt(3)
        shared = [*fixed, delta*u_R, -delta*SB[1]*u_cm]
        for start,end,_,_,_ in windows[profile]:
            window = (time>=start) & ((time<end) | ((time==end)&(time==time[-1])))
            d_ref = w[window] @ ref_points[window,:2] / B
            shared.extend(-delta*d_ref*np.array([u_qv,u_qi]))
        terms = list(shared)
        for sign, eta_, sens, arr_i, arr_v in ((1,eta_f,s_f,i_f,v_f),(-1,eta_p,s_p,i_p,v_p)):
            terms.extend(sign*np.r_[100/B*u_qv*w*arr_i, 100/B*u_qi*w*arr_v])
            terms.extend(sign*eta_*np.array([-u_R,sens[1]*u_cm,-u_D]))
            x_v,x_i = degrees*np.array([40e-6,0.1e-6/.01])/np.sqrt(3)
            x_g = degrees*50e-6/np.sqrt(3)
            terms.extend(sign*eta_*np.array([x_g,x_g,sens[0]*x_v,sens[1]*x_i]))
        s3_bounds.append(dict(perfil=profile, escenario=scenario, diferencia_trazas_pp=float(delta),
                              U_diagonal_k2_pp=float(2*np.linalg.norm(terms)),
                              cota_k2_pp=float(2*np.abs(terms).sum())))

s3_rows = {(r["profile"],r["CI_thermal_scenario"]):r for r in records(root / f28 / "presupuesto_actualizado_diferencias.csv")}
for q in s3_bounds:
    expected = s3_rows[q["perfil"],q["escenario"]]
    audit_equal([q["diferencia_trazas_pp"],q["U_diagonal_k2_pp"],q["cota_k2_pp"]],
                [float(expected[k]) for k in ("delta_trace_pp","U_k2_diagonal_noncommon_condition_pp",
                                              "U_k2_arbitrary_correlation_noncommon_condition_pp")])

budget_rows=[row for row in decomp if row["tipo"]=="presupuesto_por_traza"]
assert len(budget_rows)==80
for q in budget_rows:
    SA,SB,eta = trace_results[q["ensayo"]]
    rho = float(q["rho_captura_referencia"])
    variance_divisor = {"rectangular":3, "triangular":6}[q["distribucion"]]
    terms = np.r_[instruments,thermal_rel,SA*offset,SA*half_step]
    absolute = 200*np.sqrt(terms@terms/variance_divisor)
    diagonal = np.r_[thermal_rel,drift,offset*(SA-SB),offset_change*np.maximum(SA,SB),
                      SA*half_step,SB*half_step]
    gain_var = np.array([1,-1]) @ np.array([[1,rho],[rho,1]]) @ np.array([1,-1])
    residual = 200*np.sqrt((diagonal@diagonal + gain_var*(instruments@instruments))/variance_divisor)
    audit_equal([absolute,residual], [float(q["U_abs_captura_k2_pct"]),float(q["U_res_diferencial_k2_pct"])])
    if rho == 1 and variance_divisor == 3:
        nominal.append((float(absolute),float(residual)))
spans=np.array([np.min(nominal,axis=0), np.max(nominal,axis=0)]).T
audit_equal(spans, [summary["abs_k2_pct"],summary["residual_k2_pct"]])

# Twenty paired estimates and the 200 illustrative covariance scenarios.
def eta(row):
    return 100*float(row["E_PV_capturada_J"])/float(row["E_GMPP_barrido_IV_J"])

campaign = {(q["perfil"],int(q["repeticion_independiente"]),q["algoritmo"]):q for q in data[1]}
assert len(campaign)==175
final = "Combinación+ final"
pairs = {
    "Adaptive Meng / Meng V/I": ("Meng V/I+", "Meng V/I original"),
    "Final / P&O": (final, "P&O ajustado (h=0.004)"),
    "Final / P&O with probing": (final,"Sondeo previo"),
    "Final / sin sondeo periódico": (final,"Combinación+ sin sondeo"),
}
flips = np.array(list(product((1,-1),repeat=5)))
indices = np.array(list(product(range(5),repeat=5)))
contrasts, pairs_by_key = [], {}
for q in records(root / f28 / "validacion_normalidad_noparametrica_20_contrastes.csv"):
    key = q["perfil"],q["contraste"]
    a,b = [np.array([eta(campaign[q["perfil"],rep,control]) for rep in range(1,6)]) for control in pairs[q["contraste"]]]
    pairs_by_key[key]=(a,b)
    delta = a-b
    mu = delta.mean()
    u = student_t.ppf(.975,4)*delta.std(ddof=1)/np.sqrt(5)
    bootstrap=np.quantile(delta[indices].mean(axis=1),[.025,.975])
    sh = shapiro(delta)
    perm = flips@delta
    pv = float(np.count_nonzero(np.abs(perm)>=abs(delta.sum())-1e-12)/len(flips))
    audit_equal([mu,mu-u,mu+u,sh.statistic,sh.pvalue,pv,*bootstrap],
                [float(q[name]) for name in ("delta_eta_media_pp","delta_IC95_inf_pp","delta_IC95_sup_pp","Shapiro_W","Shapiro_p",
                                              "p_inversion_signos_bilateral","bootstrap_percentil_inf_pp","bootstrap_percentil_sup_pp")])
    audit_equal(delta, [float(q[f"delta_rep{k}_pp"]) for k in range(1,6)])
    contrasts.append(dict(perfil=key[0], contraste=key[1], media_pp=float(mu), IC95_pp=[float(mu-u),float(mu+u)],
                          minimo_pp=float(delta.min()), excluye_cero=bool(mu-u>0 or mu+u<0),
                          solo_un_signo=bool(np.all(delta>0) or np.all(delta<0)),p_Shapiro=float(sh.pvalue),p_exacto=pv))
assert len(contrasts)==20
cov_rows=[row for row in decomp if row["tipo"]=="covarianza_entre_controles"]
assert len(cov_rows)==200
for q in cov_rows:
    a,b=pairs_by_key[q["perfil"],q["contraste"]]
    rho=float(q["rho_controles"])
    u=.003*np.sqrt(a*a+b*b-2*rho*a*b)
    if q["distribucion"]=="triangular":
        u/=np.sqrt(2)
    audit_equal([u.max(),u.mean()], [float(q["U_k2_max_bloque_pp"]),float(q["U_k2_media_con_dependencia_pp"])])
selected=[q for q in contrasts if q["excluye_cero"]]
assert len(selected)==17 and all(q["solo_un_signo"] and q["p_exacto"]==.0625 for q in selected)
key_contrasts=[q for q in contrasts if q["perfil"] in ("X1","X3") and q["contraste"]=="Final / P&O"]
for row in key_contrasts:
    compare_bounds=[c["cota_k2_pp"] for c in s3_bounds if c["perfil"]==row["perfil"]]
    assert row["minimo_pp"]>max(compare_bounds)


# PDF comparison, with math spacing normalized after text extraction.
matches = {}
for path,pages in [
    ("docs/manuscrito/main.pdf",(18,)),("docs/respuestas/Respuestas_observaciones.pdf",(14,)),
    ("docs/suplementos/Suplemento_Incertidumbre.pdf",(17,18)),
]:
    pdf = PdfReader(root / path)
    merged = "".join("".join(pdf.pages[p-1].extract_text().split()) for p in pages)
    for token in ("1,172–1,179","0,173–0,186","0,570","0,606","0,051","1,194","20contrastes","0,0917","0,0625"):
        assert token in merged, (path,token)
    if 'respuestas' in path:
        assert '4/4pares' in merged and '3/4' in merged
    if 'manuscrito' in path:
        assert 'cuatropares' in merged and 'tres' in merged
        assert "F28" in pdf.pages[37].extract_text()
    matches[path] = list(pages)

report = dict(
    rangos_k2_pct=dict(absolute=spans[0].tolist(),residual=spans[1].tolist()),
    envolvente_termica_pct=float(envelope), deriva_max_6s_pct=max(thermal[6]), deriva_max_60s_pct=max(thermal[60]),
    cota_redondeo_termica_pct=float(max(upper)), Fluke=fluke,
    sensibilidad_Fluke_6V=dict(limite_aditivo_mV=float(narrower_bound_mV),En_V=float(narrower_en)),
    cotas_S3=s3_bounds, contrastes=len(contrasts), IC95_separados=len(selected),
    minimo_p_Shapiro=min(q["p_Shapiro"] for q in contrasts), p_exacto_principales=.0625,
    contrastes_X1_X3=key_contrasts, presupuestos_recalculados=len(budget_rows), escenarios_covarianza=len(cov_rows),
    paginas_cotejadas=matches,
)
print(json.dumps(report,ensure_ascii=False,indent=2))
