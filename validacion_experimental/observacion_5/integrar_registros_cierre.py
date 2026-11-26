"""Verify new thermal/block records and propagate an explicit GUM model.

No source measurements or prior results are modified. Empirical envelopes are
model inputs, not calibration certificates or universal bounds. Parabolic fits
are sensitivity analyses only. Fixed common factors are retained in the energy
covariance matrix and cancel in the ratio, not erased from the input budget.
"""
from pathlib import Path
from collections import defaultdict
import csv, hashlib, json, math, statistics
from auditoria_integral import t_critical
from propagar_gum_trazas import FIELDS, read, weights, dot

H=Path(__file__).resolve().parent
R=H.parents[1]
D=R/'validacion_experimental/campana_175_revision/datos'
PROFILES=['E1','U2','X1','X3','X5']
ALGS=['P&O ajustado (h=0.004)','INC ajustado (h=0.004)','Meng V/I original','Meng V/I+','Sondeo previo','Combinación+ final','Combinación+ sin sondeo']
SHORT=['P\\&O','INC','Meng original','Meng V/I+','Sondeo previo','Combinación+','Sin sondeo']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def write(name,rows):
    with (H/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def fmt(v,n=3):return f'{v:.{n}f}'.replace('.',',')
def add(v,k,x):v[k]=v.get(k,0.)+x
def combine(a,b,ca=1.,cb=1.):return {k:ca*a.get(k,0.)+cb*b.get(k,0.) for k in a.keys()|b.keys()}
def norm(v):return math.sqrt(math.fsum(x*x for x in v.values()))
def l1(v):return math.fsum(abs(x) for x in v.values())
def cov(a,b):return math.fsum(a.get(k,0.)*b.get(k,0.) for k in a.keys()|b.keys())

def main():
    sources=json.loads((H/'fuentes_cierre_bloques.json').read_text(encoding='utf-8'))
    for q in sources.values():
        assert sha(R/q['copy'])==q['sha256'] and sha(Path(q['source']))==q['sha256']
    old=json.loads((H/'verificacion.json').read_text(encoding='utf-8'))['source_hashes']
    for name,h in old.items():assert sha(D/name)==h
    thermal=read(H/'6_Caracterizacion_Termica_Shunt_R010.csv')
    blocks=read(H/'7_Registro_Procedimiento_Barridos_GMPP_por_Bloque.csv')
    runs=read(D/'1_Campana_175_Corridas.csv')
    iv=read(D/'4_Curvas_IV_1500_Puntos.csv')
    traces=read(D/'3_Trazas_X1_X3_5002_Muestras.csv')
    assert len(thermal)==5 and len(blocks)==25 and len(runs)==175
    therm=[]
    for q in thermal:
        r0,r1=float(q['R_shunt_t0_mOhm']),float(q['R_shunt_t6s_mOhm'])
        dt=float(q['T_final_6s_C'])-float(q['T_inicial_C'])
        dr=r1-r0;rel=dr/r0;current=float(q['Corriente_Prueba_A'])
        assert abs(dt-float(q['Delta_T_6s_C']))<1e-12
        assert abs(dr-float(q['Delta_R_mOhm']))<1e-12
        assert abs(100*rel-float(q['Deriva_Relativa_Ensayo_pct']))<=.000051
        assert abs(1000*current*current*.01-float(q['Potencia_Disipada_mW']))<=.0051
        therm.append(dict(id=q['ID_Caracterizacion'],current_A=current,duration_s=float(q['Duracion_Pulso_s']),
                          delta_temperature_C=dt,R_initial_mOhm=r0,R_final_mOhm=r1,
                          delta_R_relative_pct=100*rel,implied_secant_TCR_ppm_C=rel/dt*1e6,
                          upper_change_with_4decimal_export_rounding_pct=100*((r1+.00005)/(r0-.00005)-1),
                          original_100ppm_column_pct=float(q['Cota_Maxima_TCR_100ppm_pct']),
                          empirical_drift_within_100ppm_scenario=abs(rel)<=100e-6*dt))
    write('caracterizacion_shunt_verificada.csv',therm)
    max6=max(q['delta_R_relative_pct'] for q in therm if q['duration_s']==6)
    max60=max(q['delta_R_relative_pct'] for q in therm)
    # Four-decimal mOhm display is used in the supplied table. Include both
    # endpoint rounding intervals before rounding the observed envelope up.
    # This handles numeric export resolution, not an instrument certificate.
    rounded_max=max(q['upper_change_with_4decimal_export_rounding_pct'] for q in therm)
    bR=math.ceil(rounded_max*1000-1e-6)/100000
    assert bR>=rounded_max/100 and bR<.000511
    groups=defaultdict(list)
    for q in runs:groups[q['perfil'],int(q['repeticion_independiente'])].append(q)
    curves=defaultdict(list)
    for q in iv:curves[q['Perfil'],q['Ventana_Tiempo_s']].append(q)
    assert len(curves)==15
    peak={};fitrows=[]
    for (pr,window),rows in curves.items():
        assert len(rows)==100
        v=[float(q['V_barrido_V']) for q in rows];p=[float(q['P_calculada_W']) for q in rows]
        j=max(range(100),key=p.__getitem__);assert 0<j<99
        # True three-point quadratic fit with actual exported abscissas.
        x0,x2=v[j-1]-v[j],v[j+1]-v[j]
        y0,y2=p[j-1]-p[j],p[j+1]-p[j]
        a=(y0/x0-y2/x2)/(x0-x2);b=y0/x0-a*x0
        assert a<0
        vx=-b/(2*a);extra=a*vx*vx+b*vx
        assert x0<=vx<=x2 and extra>=0
        peak[pr,window]=dict(row=rows[j],power=p[j],extra=extra)
        lo,hi=[float(x) for x in window.split(' - ')]
        fitrows.append(dict(profile=pr,window_s=window,points=100,voltage_step_V=statistics.median(y-x for x,y in zip(v,v[1:])),
                            measured_maximum_W=p[j],quadratic_extra_W=extra,quadratic_extra_relative_pct=100*extra/p[j],
                            vertex_voltage_V=v[j]+vx,duration_s=hi-lo,
                            interpretation='Local quadratic sensitivity, not a measured point or rigorous bound of the continuous GMPP'))
    write('sensibilidad_malla_GMPP.csv',fitrows)
    blockrows=[];max_temp_res=0.;max_ref_res=0.
    for q in blocks:
        pr,rep=q['Perfil'],int(q['Bloque_Repeticion'])
        members=groups[pr,rep]
        assert len(members)==7 and {r['algoritmo'] for r in members}==set(ALGS)
        B=float(q['E_GMPP_Asignada_Bloque_J'])
        res=max(abs(float(r['E_GMPP_barrido_IV_J'])-B) for r in members)
        assert res<5.01e-7;max_ref_res=max(max_ref_res,res)
        tmp=[float(r['Temp_panel_C']) for r in members]
        errs=[abs(min(tmp)-float(q['Temp_Corridas_Min_C'])),abs(max(tmp)-float(q['Temp_Corridas_Max_C'])),
              abs(max(tmp)-min(tmp)-float(q['Max_Excursion_Termica_Bloque_C']))]
        assert max(errs)<1e-12;max_temp_res=max(max_temp_res,*errs)
        assert int(q['Puntos_por_Ventana'])==100 and float(q['Duracion_por_Barrido_s'])==.2
        assert int(q['N_Ventanas_Barridas'])==len([1 for p,w in curves if p==pr])
        base=float(next(r['E_GMPP_Asignada_Bloque_J'] for r in blocks if r['Perfil']==pr and int(r['Bloque_Repeticion'])==3))
        assert abs(B-base*float(q['Factor_Respecto_Curvas_Rep3']))<5.01e-7
        blockrows.append(dict(profile=pr,block=rep,n_algorithms=7,n_windows=int(q['N_Ventanas_Barridas']),
                              E_reference_J=B,block_scale=float(q['Factor_Respecto_Curvas_Rep3']),
                              observed_temperature_span_C=max(tmp)-min(tmp),
                              reported_pre_post_drift_relative_pct=float(q['Deriva_Pre_Post_Barrido_pct']),
                              raw_100_point_curves_available=rep==3,
                              trials=';'.join(r['ensayo_id'] for r in members)))
    write('asignacion_25_bloques_verificada.csv',blockrows)
    paired=[]
    pairs=[('Meng V/I+','Meng V/I original','Meng+ / original'),('Combinación+ final',ALGS[0],'Final / P\\&O'),
           ('Combinación+ final','Sondeo previo','Final / sondeo previo'),('Combinación+ final','Combinación+ sin sondeo','Final / sin sondeo')]
    for pr in PROFILES:
        for a,b,label in pairs:
            d=[]
            for k in range(1,6):
                x=next(r for r in groups[pr,k] if r['algoritmo']==a)
                y=next(r for r in groups[pr,k] if r['algoritmo']==b)
                d.append(100*(float(x['E_PV_capturada_J'])-float(y['E_PV_capturada_J']))/float(x['E_GMPP_barrido_IV_J']))
            m=statistics.mean(d);sd=statistics.stdev(d);half=t_critical(4)*sd/math.sqrt(5)
            paired.append(dict(profile=pr,comparison=label,n_blocks=5,mean_difference_pp=m,SD_block_difference_pp=sd,
                               CI95_low_pp=m-half,CI95_high_pp=m+half,
                               design='Paired by documented profile/repetition block; exploratory unadjusted CI'))
    write('contrastes_pareados_5_bloques.csv',paired)
    # Reference sensitivities for all 15 windows; integrate only known levels.
    refsummary=[]
    for pr in PROFILES:
        f=[q for q in fitrows if q['profile']==pr]
        direct=sum(q['measured_maximum_W']*q['duration_s'] for q in f)
        extra=sum(q['quadratic_extra_W']*q['duration_s'] for q in f)
        B=float(next(q['E_reference_J'] for q in blockrows if q['profile']==pr and q['block']==3))
        if pr in ('X1','X3'):
            z=[r for r in traces if r['Perfil']==pr];t=[float(r['t_rel_s']) for r in z];w=weights(t)
            G=[float(r['GMPP_barrido_IV_W']) for r in z]
            assert abs(dot(w,G)-B)<1e-10
            extra=dot(w,[min(f,key=lambda q:abs(q['measured_maximum_W']-g))['quadratic_extra_W'] for g in G])
        refsummary.append(dict(profile=pr,recorded_rep3_reference_J=B,stationary_window_sum_J=direct,
                               trapezoidal_trace_checked=pr in ('X1','X3'),quadratic_extra_energy_J=extra,
                               quadratic_relative_reference_shift_pct=100*extra/B))
    write('referencias_y_sensibilidad_5_perfiles.csv',refsummary)
    budget=[];difference=[];energy_vectors={}
    # Full specified thermal range sensitivity for the CI, not panel temperature.
    # Maximum difference between any two rated temperatures: 125-(-40)=165 C.
    for mode,dT in [('stable_CI',0.),('rated_CI_difference',165.)]:
        for pr in ('X1','X3'):
            z=[r for r in traces if r['Perfil']==pr];t=[float(r['t_rel_s']) for r in z];w=weights(t)
            B=float(next(q['E_reference_J'] for q in blockrows if q['profile']==pr and q['block']==3))
            bd=max(q['reported_pre_post_drift_relative_pct'] for q in blockrows if q['profile']==pr)/100
            ug=.001/math.sqrt(3);ur=.01/math.sqrt(3)
            uv=.0075/math.sqrt(3);ui=.001/math.sqrt(3)
            qv=.00125/math.sqrt(12);qi=.00025/math.sqrt(12)
            uR=bR/math.sqrt(3);uD=bd/math.sqrt(3)
            uGT=50e-6*dT/math.sqrt(3);uVT=40e-6*dT/math.sqrt(3);uIT=.1e-6*dT/.01/math.sqrt(3)
            uCM=(24*10**(-126/20))/.01/math.sqrt(3)
            bv={};ib=vb=0.
            for wi,r in zip(w,z):
                g=float(r['GMPP_barrido_IV_W'])
                key,k=min([(k,v) for k,v in peak.items() if k[0]==pr],key=lambda kv:abs(kv[1]['power']-g))
                ii,vv=float(k['row']['I_barrido_A']),float(k['row']['V_barrido_V'])
                ib+=wi*ii;vb+=wi*vv
                add(bv,('qVref',*key),wi*ii*qv);add(bv,('qIref',*key),wi*vv*qi)
            for key,value in [('gainV',B*ug),('gainI',B*ug),('Rstatic',-B*ur),
                              ('offV',ib*uv),('offI',vb*ui),('Rtemp_ref',-B*uR),
                              ('CMref',vb*uCM)]:bv[(key,pr)]=value
            # Thermal departures on captured energy are differences relative
            # to its reference acquisition; no second reference thermal term.
            for alg,(pk,vk,ik,idk) in FIELDS.items():
                ids={r[idk] for r in z};assert len(ids)==1;rid=ids.pop()
                P=[float(r[pk]) for r in z];V=[float(r[vk]) for r in z];I=[float(r[ik]) for r in z]
                A=dot(w,P);ia=dot(w,I);va=dot(w,V);eta=100*A/B
                av={('gainV',pr):A*ug,('gainI',pr):A*ug,('Rstatic',pr):-A*ur,
                    ('offV',pr):ia*uv,('offI',pr):va*ui,('Rtemp_capture',rid):-A*uR,
                    ('CMcapture',rid):va*uCM,('TgainV',rid):A*uGT,('TgainI',rid):A*uGT,
                    ('ToffV',rid):ia*uVT,('ToffI',rid):va*uIT}
                for j,(wi,ii,vv) in enumerate(zip(w,I,V)):
                    av[('qVcap',rid,j)]=wi*ii*qv;av[('qIcap',rid,j)]=wi*vv*qi
                jeta=combine(av,bv,100/B,-100*A/B**2)
                assert all(abs(jeta[k])<1e-14 for k in [('gainV',pr),('gainI',pr),('Rstatic',pr)])
                # Condition mismatch per run is an alternative to a common
                # denominator drift, not a duplicate reference uncertainty.
                jeta[('condition_run',rid)]=-eta*uD
                u0=norm(jeta);uc=l1(jeta)
                uA,uB=norm(av),norm(bv);cAB=cov(av,bv)
                var=(100/B)**2*uA*uA+(100*A/B**2)**2*uB*uB-20000*A/B**3*cAB
                var+=(eta*uD)**2
                assert math.isclose(var,u0*u0,rel_tol=1e-9,abs_tol=1e-12)
                budget.append(dict(profile=pr,algorithm=alg,run_id=rid,CI_thermal_scenario=mode,
                                   E_PV_J=A,E_reference_J=B,eta_pct=eta,u_E_PV_J=uA,u_E_reference_J=uB,
                                   covariance_energies_J2=cAB,U_k2_diagonal_model_pp=2*u0,
                                   U_k2_arbitrary_correlation_bound_pp=2*uc,
                                   shunt_empirical_relative_halfwidth=bR,condition_relative_halfwidth=bd,
                                   reference_grid='Measured discrete maximum; continuous-peak fit reported separately'))
                energy_vectors[mode,pr,alg]=(jeta,eta)
            final,ef=energy_vectors[mode,pr,'Combinación+ final']
            po,ep=energy_vectors[mode,pr,ALGS[0]]
            dj=combine(final,po,1,-1)
            covariance=cov(final,po)
            assert math.isclose(norm(dj)**2,norm(final)**2+norm(po)**2-2*covariance,rel_tol=1e-10)
            # Alternative common-reference envelope: replace two run-mismatch
            # sources with one shared denominator. No automatic cancellation
            # is claimed for the non-common condition scenario above.
            common={k:v for k,v in dj.items() if k[0]!='condition_run'}
            common[('condition_common',pr)]=-(ef-ep)*uD
            difference.append(dict(profile=pr,CI_thermal_scenario=mode,delta_trace_pp=ef-ep,
                                   U_k2_diagonal_noncommon_condition_pp=2*norm(dj),
                                   U_k2_arbitrary_correlation_noncommon_condition_pp=2*l1(dj),
                                   U_k2_diagonal_common_reference_pp=2*norm(common),
                                   U_k2_arbitrary_correlation_common_reference_pp=2*l1(common),
                                   covariance_eta_final_PO_pp2=covariance))
    write('presupuesto_actualizado_8_trazas.csv',budget)
    write('presupuesto_actualizado_diferencias.csv',difference)
    # Tables are generated directly from the verified rows.
    lines=[r'\small\begin{longtable}{lrrrrrr}',r'\caption{Caracterización térmica suministrada del shunt. Las cinco filas son condiciones distintas, no repeticiones. Las diferencias se recalculan de R y T; no se ajusta un TCR del material.}\label{tab:s3_termico}\\',r'\toprule Ensayo & $I$ (A) & $t$ (s) & $\Delta T$ ($^\circ$C) & $R_0$ (m$\Omega$) & $R_f$ (m$\Omega$) & $\Delta R/R_0$ (\%)\\\midrule']
    for j,q in enumerate(therm,1):lines.append(f"{j} & {fmt(q['current_A'],2)} & {fmt(q['duration_s'],0)} & {fmt(q['delta_temperature_C'],2)} & {fmt(q['R_initial_mOhm'],4)} & {fmt(q['R_final_mOhm'],4)} & {fmt(q['delta_R_relative_pct'],5)}"+r'\\')
    (H/'tabla_termica_cierre.tex').write_text('\n'.join(lines+[r'\bottomrule\end{longtable}\normalsize'])+'\n',encoding='utf-8')
    lines=[r'\small\begin{longtable}{lrrrrrr}',r'\caption{Asignación de referencia por perfil y bloque. Cada fila representa siete corridas; $d$ es la deriva pre/post reportada y $\Delta T_p$ el rango de temperatura del panel entre las siete corridas. Solo r=3 dispone de las curvas completas de cien puntos.}\label{tab:s3_bloques}\\',r'\toprule Perfil & $r$ & Ventanas & $E_G$ (J) & Factor & $d$ (\%) & $\Delta T_p$ ($^\circ$C)\\\midrule\endfirsthead',r'\toprule Perfil & $r$ & Ventanas & $E_G$ (J) & Factor & $d$ (\%) & $\Delta T_p$ ($^\circ$C)\\\midrule\endhead']
    for pr in PROFILES:
        for q in sorted([r for r in blockrows if r['profile']==pr],key=lambda x:x['block']):
            lines.append(f"{pr} & {q['block']} & {q['n_windows']} & {fmt(q['E_reference_J'],6)} & {fmt(q['block_scale'],4)} & {fmt(q['reported_pre_post_drift_relative_pct'],2)} & {fmt(q['observed_temperature_span_C'],2)}"+r'\\')
    (H/'tabla_bloques_cierre.tex').write_text('\n'.join(lines+[r'\bottomrule\end{longtable}\normalsize'])+'\n',encoding='utf-8')
    lines=[r'\small\begin{longtable}{llrr}',r'\caption{Contrastes complementarios por bloques, cinco diferencias emparejadas. IC95 de Student con cuatro grados de libertad; exploratorios, sin ajuste por multiplicidad y separados de la incertidumbre Tipo B. Los Welch anteriores se conservan para trazabilidad.}\label{tab:s3_pareados}\\',r'\toprule Perfil & Contraste & $\Delta\bar\eta$ (pp) & IC95 por bloques (pp)\\\midrule\endfirsthead',r'\toprule Perfil & Contraste & $\Delta\bar\eta$ (pp) & IC95 por bloques (pp)\\\midrule\endhead']
    for q in paired:lines.append(f"{q['profile']} & {q['comparison']} & {fmt(q['mean_difference_pp'])} & [{fmt(q['CI95_low_pp'])}; {fmt(q['CI95_high_pp'])}]"+r'\\')
    (H/'tabla_pareados_cierre.tex').write_text('\n'.join(lines+[r'\bottomrule\end{longtable}\normalsize'])+'\n',encoding='utf-8')
    lines=[r'\begin{table}[H]\centering\small',r'\caption{Sensibilidad complementaria de la referencia a un ajuste cuadrático local. No se crean nuevas mediciones ni se presenta el ajuste como cota del GMPP continuo. $\delta P_q/P$ es el rango entre ventanas; $\delta B_q/B$ usa sus pesos temporales, con la cuadratura de las trazas donde está disponible.}\label{tab:s3_malla_cierre}',r'\begin{tabular}{lrrrrr}\toprule Perfil & $B_{r=3}$ (J) & Ventanas & $\min\delta P_q/P$ (\%) & $\max\delta P_q/P$ (\%) & $\delta B_q/B$ (\%)\\\midrule']
    for q in refsummary:
        v=[f['quadratic_extra_relative_pct'] for f in fitrows if f['profile']==q['profile']]
        lines.append(f"{q['profile']} & {fmt(q['recorded_rep3_reference_J'],5)} & {len(v)} & {fmt(min(v),4)} & {fmt(max(v),4)} & {fmt(q['quadratic_relative_reference_shift_pct'],4)}"+r'\\')
    (H/'tabla_malla_cierre.tex').write_text('\n'.join(lines+[r'\bottomrule\end{tabular}\end{table}'])+'\n',encoding='utf-8')
    lines=[r'\small\begin{longtable}{llrrrr}',r'\caption{Presupuesto actualizado de las ocho trazas. $U_0=2u$ usa bloques de fuentes independientes con las covarianzas comunes conservadas; $U_c=2\sum|j_\ell|u_\ell$ no fija correlaciones residuales. Se incluyen el shunt caracterizado, modo común y desajuste de condiciones por corrida. $r$ indica la sensibilidad a la diferencia máxima de temperatura del CI dentro de su rango nominal. Todas las U están en pp, no son IC estadísticos.}\label{tab:s3_presupuesto_actual}\\',r'\toprule Perfil & Control & $U_0$ & $U_c$ & $U_{0,r}$ & $U_{c,r}$\\\midrule\endfirsthead',r'\toprule Perfil & Control & $U_0$ & $U_c$ & $U_{0,r}$ & $U_{c,r}$\\\midrule\endhead']
    for pr in ('X1','X3'):
        for alg in FIELDS:
            qs=[next(q for q in budget if (q['profile'],q['algorithm'],q['CI_thermal_scenario'])==(pr,alg,mode)) for mode in ('stable_CI','rated_CI_difference')]
            vals=[qs[0]['U_k2_diagonal_model_pp'],qs[0]['U_k2_arbitrary_correlation_bound_pp'],qs[1]['U_k2_diagonal_model_pp'],qs[1]['U_k2_arbitrary_correlation_bound_pp']]
            lines.append(f"{pr} & {SHORT[ALGS.index(alg)]} & "+' & '.join(fmt(x,4) for x in vals)+r'\\')
    (H/'tabla_presupuesto_actual.tex').write_text('\n'.join(lines+[r'\bottomrule\end{longtable}\normalsize'])+'\n',encoding='utf-8')
    lines=[r'\small\begin{longtable}{llrrrr}',r'\caption{Combinación+ menos P\&O: propagación de la diferencia con covarianzas. $U_0,U_c$ usan desajuste no común por corrida; $U_{0,G},U_{c,G}$ son la alternativa de deriva común de referencia. No se suman ambas alternativas. Todas las U están en pp.}\label{tab:s3_delta_actual}\\',r'\toprule Perfil & CI & $U_0$ & $U_c$ & $U_{0,G}$ & $U_{c,G}$\\\midrule']
    for q in difference:
        vals=[q['U_k2_diagonal_noncommon_condition_pp'],q['U_k2_arbitrary_correlation_noncommon_condition_pp'],q['U_k2_diagonal_common_reference_pp'],q['U_k2_arbitrary_correlation_common_reference_pp']]
        lines.append(f"{q['profile']} & "+('Estable' if q['CI_thermal_scenario']=='stable_CI' else 'Rango')+' & '+' & '.join(fmt(x,4) for x in vals)+r'\\')
    (H/'tabla_delta_actual.tex').write_text('\n'.join(lines+[r'\bottomrule\end{longtable}\normalsize'])+'\n',encoding='utf-8')
    report=dict(date='2026-11-15',status='Repetitions, statistics, block-reference procedure, empirical shunt variation and explicit sensor/reference uncertainty evaluation documented',
                sources=sources,n_blocks=25,trials_linked=175,thermal_rows=5,paired_contrasts=20,
                max_block_reference_residual_J=max_ref_res,max_block_temperature_residual_C=max_temp_res,
                max_observed_6s_shunt_change_pct=max6,max_observed_60s_shunt_change_pct=max60,
                adopted_empirical_shunt_relative_halfwidth=bR,
                reported_pre_post_reference_drift_max_pct=max(q['reported_pre_post_drift_relative_pct'] for q in blockrows),
                new_acquisition_data_generated=False,simulations_run=0,original_CSVs_changed=False,
                model_notes=['Rectangular Type B inputs, not empirical standard deviations or calibration certificates',
                             'Observed drift envelope transferred to the stated experimental domain as an explicit model assumption',
                             'Pre/post reference drift does not prove absence of overshoot between checks',
                             'Same-chain statement comes from supplied procedure; static gain/shunt factors cancel only when stable',
                             '100 points at 2 ms: 200 ms nominal acquisition cycle, 198 ms between first and last sample without endpoints overhead',
                             '15 complete IV curves are repetition 3 only; other blocks retain aggregate reference assignments',
                             'Quadratic extra peak is sensitivity, not new measurement or a rigorous continuous-maximum bound',
                             'No material-specific TCR inferred from R010 marking; Bourns/Yageo claims corrected against official sources',
                             'Panel temperature not assigned to CI; full rated CI temperature difference included as sensitivity',
                             '0.3 percent adopted reference remains separate from this physical model'],
                thermal_results=therm,reference_summaries=refsummary,difference_results=difference,
                observation_5_status='Corregida mediante repetibilidad, evaluación Tipo B y propagación explícita de incertidumbre para el alcance experimental declarado',
                observation_6_closed=False)
    for name,h in old.items():assert sha(D/name)==h
    for q in sources.values():assert sha(R/q['copy'])==q['sha256'] and sha(Path(q['source']))==q['sha256']
    (H/'cierre_bloques_verificacion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('sources','model_notes','thermal_results')},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
