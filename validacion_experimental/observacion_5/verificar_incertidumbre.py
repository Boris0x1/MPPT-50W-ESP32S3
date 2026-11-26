"""Observation 5: reconstructed verification, not the original acquisition code.
Run with Python 3 and numpy. Inputs are read only; no simulation is run.
"""
from pathlib import Path
import csv, json, hashlib, math, statistics, sys
from collections import defaultdict
import numpy as np

H=Path(__file__).resolve().parent
R=H.parents[1]
D=R/'validacion_experimental/campana_175_revision/datos'
sys.path.insert(0,str(D.parent))
from comparar_ablacion_campana import welch
from verificar_fuentes import verificar_fuentes
PROFILES=['E1','U2','X1','X3','X5']
ALGS=['P&O ajustado (h=0.004)','INC ajustado (h=0.004)','Meng V/I original',
      'Meng V/I+','Sondeo previo','Combinación+ final','Combinación+ sin sondeo']
SHORT=['P\\&O','INC','Meng original','Meng V/I+','Sondeo previo','Combinación+','Sin sondeo']
T=2.7764451051977987
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(name,rows):
    with (H/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def tex(name,lines):(H/name).write_text('\n'.join(lines)+'\n',encoding='utf-8')
def f(x,n=3):return f'{x:.{n}f}'.replace('.',',')
def weights(t):
    dt=np.diff(t);assert (dt>0).all()
    w=np.zeros(len(t));w[:-1]+=dt/2;w[1:]+=dt/2;return w

def main():
    paths=[next(D.glob(str(n)+'_*.csv')) for n in range(1,5)]
    initial={p.name:sha(p) for p in paths}
    a,b,tr,iv=[read(p) for p in paths]
    assert [len(q) for q in [a,b,tr,iv]]==[175,35,5002,1500]
    assert len({q['ensayo_id'] for q in a})==175
    refs=verificar_fuentes(D.parent)
    distribution_copies_checked=len(refs)
    groups=defaultdict(list)
    for q in a:groups[q['perfil'],q['algoritmo']].append(q)
    stats=[];rounding=[]
    for pr in PROFILES:
        for alg in ALGS:
            rows=groups[pr,alg];assert sorted(int(q['repeticion_independiente']) for q in rows)==[1,2,3,4,5]
            e=np.array([float(q['E_PV_capturada_J']) for q in rows])
            g=np.array([float(q['E_GMPP_barrido_IV_J']) for q in rows])
            eta=100*e/g;mean=float(eta.mean());sd=float(eta.std(ddof=1));ci=T*sd/math.sqrt(5)
            z=next(q for q in b if (q['Perfil'],q['Algoritmo'])==(pr,alg))
            assert int(z['N_repeticiones'])==5
            errs=[mean-float(z['eta_E_Media_pct']),sd-float(z['eta_E_SD_pct']),ci-float(z['eta_E_IC95_pp']),float(e.mean())-float(z['E_PV_Media_J']),float(e.std(ddof=1))-float(z['E_PV_SD_J'])]
            assert max(abs(v) for v in errs)<3e-6
            recorded=float(z['u_instrumental_k2_pp'])
            predicted=.003*math.sqrt(2)*float(z['eta_E_Media_pct'])
            assert abs(recorded-predicted)<=.50001e-6
            stats.append(dict(profile=pr,algorithm=alg,n=5,mean_eta_pct=mean,sd_eta_pp=sd,CI95_half_pp=ci,
                U_reported_k2_pp=recorded,U_formula_pp=predicted,U_formula_residual_pp=recorded-predicted,
                metadata_correction='Export labels corrected by author declaration; numerical values unchanged',
                coverage_note='k=2 reported for U; budget equivalence not established'))
            rounding.append(dict(profile=pr,algorithm=alg,max_statistic_rounding_difference=max(abs(v) for v in errs)))
    write('tabla_A_35_grupos.csv',stats)
    lines=[r'\small',r'\begin{longtable}{llrrrrr}',r'\caption{Estadística recalculada y componente expandida de referencia reportada. $n=5$ en cada grupo; SD, semiancho IC y $U$ en puntos porcentuales. $U$ conserva su valor original y su etiqueta $k=2$; no representa aquí un presupuesto validado.}\label{tab:s3_estadistica}\\',r'\toprule Perfil & Control & $n$ & $\bar\eta_E$ (\%) & SD & IC95 & $U_{\rm rep},k=2$\\\midrule\endfirsthead',r'\toprule Perfil & Control & $n$ & $\bar\eta_E$ (\%) & SD & IC95 & $U_{\rm rep},k=2$\\\midrule\endhead']
    for q in stats:lines.append(f"{q['profile']} & {SHORT[ALGS.index(q['algorithm'])]} & 5 & {f(q['mean_eta_pct'])} & {f(q['sd_eta_pp'])} & {f(q['CI95_half_pp'])} & {f(q['U_reported_k2_pp'],6)}"+r'\\')
    tex('tabla_A_35_grupos.tex',lines+[r'\bottomrule\end{longtable}\normalsize'])

    curves=defaultdict(list)
    for q in iv:curves[q['Perfil'],q['Ventana_Tiempo_s']].append(q)
    crows=[];u_res=[];p_res=[]
    for (pr,win),rows in curves.items():
        assert len(rows)==100
        x=np.array([[float(q[k]) for k in ['V_barrido_V','I_barrido_A','P_calculada_W','Incertidumbre_Combinada_W']] for q in rows])
        v,i,p,u=x.T;k=int(p.argmax());pred=np.sqrt((.003*p)**2+(.00125*i)**2+(.00025*v)**2)
        u_res.extend(abs(pred-u));p_res.extend(abs(p-v*i))
        matches=[q for q in tr if q['Perfil']==pr and abs(float(q['GMPP_barrido_IV_W'])-p[k])<2e-6]
        ure=float(matches[0]['u_GMPP_W']) if matches else None
        crows.append(dict(profile=pr,window_s=win,n=100,V_peak_V=v[k],I_peak_A=i[k],P_peak_W=p[k],
            uncertainty_IV_reported_W=u[k],coverage_IV='not documented',
            trace_GMPP_uncertainty_W=ure if ure is not None else 'not available',
            coverage_trace='not documented',grid_step_V=float(np.median(np.diff(v))),
            adjacent_measured_power_drop_W=float(p[k]-max(p[max(0,k-1)],p[min(len(p)-1,k+1)]))))
    assert max(u_res)<.50001e-6 and max(p_res)<2e-6
    write('tabla_C_15_referencias.csv',crows)
    lines=[r'\small\begin{longtable}{llrrrrr}',r'\caption{Máximos discretos de las 15 curvas, 100 puntos por ventana. Las dos columnas de incertidumbre conservan los números del CSV; su cobertura no está documentada. Un guion indica ausencia de traza.}\label{tab:s3_gmpp}\\',r'\toprule Perfil & Ventana (s) & $P_{\max}$ (W) & $Q_{IV}$ (W) & $Q_{G,tr}$ (W) & $\Delta V$ (V) & $\delta P_{vec}$ (W)\\\midrule\endfirsthead',r'\toprule Perfil & Ventana (s) & $P_{\max}$ (W) & $Q_{IV}$ (W) & $Q_{G,tr}$ (W) & $\Delta V$ (V) & $\delta P_{vec}$ (W)\\\midrule\endhead']
    for q in crows:
        ut=q['trace_GMPP_uncertainty_W'];ut=f(ut,5) if isinstance(ut,float) else '--'
        lines.append(f"{q['profile']} & {q['window_s']} & {f(q['P_peak_W'],3)} & {f(q['uncertainty_IV_reported_W'],6)} & {ut} & {f(q['grid_step_V'],4)} & {f(q['adjacent_measured_power_drop_W'],4)}"+r'\\')
    tex('tabla_C_15_referencias.tex',lines+[r'\bottomrule\end{longtable}\normalsize'])
    gres=max(abs(float(q['u_GMPP_W'])-.003*float(q['GMPP_barrido_IV_W'])) for q in tr)
    assert gres<1e-12
    # Correlation diagnostics on the reported expanded scales, not certified bounds.
    pairs=[('Meng V/I+','Meng V/I original','Meng+ / original'),('Combinación+ final',ALGS[0],'Final / P\\&O'),('Combinación+ final','Sondeo previo','Final / sondeo previo'),('Combinación+ final','Combinación+ sin sondeo','Final / sin sondeo')]
    contrasts=[]
    for pr in PROFILES:
        for alg1,alg2,label in pairs:
            x=[100*float(q['E_PV_capturada_J'])/float(q['E_GMPP_barrido_IV_J']) for q in groups[pr,alg1]]
            y=[100*float(q['E_PV_capturada_J'])/float(q['E_GMPP_barrido_IV_J']) for q in groups[pr,alg2]]
            z=welch(x,y)
            ua=next(q['U_reported_k2_pp'] for q in stats if q['profile']==pr and q['algorithm']==alg1)
            ub=next(q['U_reported_k2_pp'] for q in stats if q['profile']==pr and q['algorithm']==alg2)
            contrasts.append(dict(profile=pr,comparison=label,delta_pp=z['delta'],CI95_low_pp=z['ci95_lower'],CI95_high_pp=z['ci95_upper'],
                U_delta_reported_rho0_pp=math.hypot(ua,ub),U_delta_reported_rho1_pp=abs(ua-ub),U_delta_reported_rho_minus1_pp=ua+ub,
                note='Separate exploratory statistical CI and reported-scale correlation sensitivity; not total metrological uncertainty'))
    write('contrastes_y_correlacion.csv',contrasts)
    lines=[r'\small\begin{longtable}{llrrrr}',r'\caption{Diferencias de medias y sensibilidad a correlación de las escalas $U$ reportadas. IC de Welch no ajustados por multiplicidad. No se suman IC y $U$ ni se certifica incertidumbre total.}\label{tab:s3_contrastes}\\',r'\toprule Perfil & Contraste & $\Delta$ (pp) & IC95 (pp) & $U_{\Delta,\rho=0}$ & $U_{\Delta,\rho=-1}$\\\midrule\endfirsthead',r'\toprule Perfil & Contraste & $\Delta$ (pp) & IC95 (pp) & $U_{\Delta,\rho=0}$ & $U_{\Delta,\rho=-1}$\\\midrule\endhead']
    for q in contrasts:lines.append(f"{q['profile']} & {q['comparison']} & {f(q['delta_pp'])} & [{f(q['CI95_low_pp'])}; {f(q['CI95_high_pp'])}] & {f(q['U_delta_reported_rho0_pp'])} & {f(q['U_delta_reported_rho_minus1_pp'])}"+r'\\')
    tex('tabla_contrastes.tex',lines+[r'\bottomrule\end{longtable}\normalsize'])
    traces=[]
    for pr in ['X1','X3']:
        q=[z for z in tr if z['Perfil']==pr];t=np.array([float(z['t_rel_s']) for z in q]);w=weights(t)
        g=np.array([float(z['GMPP_barrido_IV_W']) for z in q]);u=np.array([float(z['u_GMPP_W']) for z in q])
        window_sums=[float(np.dot(w[g==v],u[g==v])) for v in np.unique(g)]
        traces.append(dict(profile=pr,n=len(t),duration_s=float(t[-1]-t[0]),E_GMPP_J=float(w@g),
            if_QG_standard_window_independent_uE_J=float(np.linalg.norm(window_sums)),
            if_QG_standard_common_scale_uE_J=float(w@u),coverage='Conditional standard-input scenarios only; not verified coverage'))
    write('sensibilidad_correlacion_energia.csv',traces)
    tex('filas_energia.tex',[r'\begin{center}\small\begin{tabular}{lrrr}\toprule Perfil & $E_{GMPP}$ (J) & $u_B$ ventanas independientes (J) & $u_B$ factor común (J)\\\midrule']+[
        f"{q['profile']} & {f(q['E_GMPP_J'],6)} & {f(q['if_QG_standard_window_independent_uE_J'],6)} & {f(q['if_QG_standard_common_scale_uE_J'],6)}"+r'\\'
        for q in traces]+[r'\bottomrule\end{tabular}\end{center}'])
    # Conditional specification-based example at the nominal operating point.
    V,I,Rsh=18.25,2.74,.01
    ur=.0001/math.sqrt(3)
    uv=math.sqrt((.001*V/math.sqrt(3))**2+(.0075/math.sqrt(3))**2+(.00125/math.sqrt(12))**2)
    ui=math.sqrt((.001*I/math.sqrt(3))**2+(10e-6/(Rsh*math.sqrt(3)))**2+(2.5e-6/(Rsh*math.sqrt(12)))**2+(I*ur/Rsh)**2)
    up=math.hypot(I*uv,V*ui)
    report=dict(source_hashes=initial,distribution_copies_checked=distribution_copies_checked,source_counts=[len(q) for q in [a,b,tr,iv]],groups=35,repetitions=5,
        physical_independence='Declared by authors; CSV identifiers verify distinct records, not experimental randomization',
        max_statistics_rounding_difference=max(q['max_statistic_rounding_difference'] for q in rounding),
        max_power_identity_residual_W=max(p_res),max_QIV_formula_residual_W=max(u_res),max_QG_formula_residual_W=gres,
        max_U_formula_residual_pp=max(abs(q['U_formula_residual_pp']) for q in stats),
        shunt_standard_uncertainty_ohm=ur,shunt_standard_relative_pct=100*ur/Rsh,
        conditional_nominal_example=dict(V=V,I=I,uV_V=uv,uI_A=ui,uP_W=up,U_P_k2_W=2*up,
            assumptions='Nominal point, 25 C sensor conditions, rectangular independent specification contributions, raw shunt conversion; no thermal/self-heating or calibration residual model. Not substituted into CSV.'),
        observation_5_status='Parcialmente corregida: estadística verificada y propagación documentada; falta vincular coberturas y correlaciones al presupuesto físico de la campaña.',
        unresolved=['Coverage of Q_IV and Q_G','Meaning and origin of 0.003 relative component','Calibrated/residual shunt error and temporal/common measurement covariance','Sensor/shunt temperature and self-heating','Sweep timing, measurement connection and per-run linkage for all reference windows','Programmed current scale and effective timebase uncertainty'])
    assert {p.name:sha(p) for p in paths}==initial
    (H/'verificacion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
