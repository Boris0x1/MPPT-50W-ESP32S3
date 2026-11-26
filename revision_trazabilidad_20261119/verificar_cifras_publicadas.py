"""Reconcile archived MATLAB integrals and original CSVs with published tables.

Read-only for original research sources. Outputs are confined to this folder.
Run verificar_integrales_mat.m first; no new plant simulation is required.
"""
from pathlib import Path
from collections import defaultdict
import csv, hashlib, json, math, re, statistics, importlib.util

H=Path(__file__).resolve().parent;R=H.parent;S=R/'simulacion_unificada'
D=R/'validacion_experimental/campana_175_revision/datos'
O5=R/'validacion_experimental/observacion_5';O6=R/'validacion_experimental/observacion_6'
def read(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def js(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(name,rows):
    with (H/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
checks=[]
def check(source,key,published,recomputed,tolerance,raw=''):
    residual=abs(float(published)-float(recomputed))
    checks.append({'fuente_publicada':str(source).replace(str(R)+'\\','').replace('\\','/'),'fila_y_magnitud':key,'valor_publicado':float(published),'valor_recalculado':float(recomputed),'residuo_absoluto':residual,'tolerancia':tolerance,'coincide':residual<=tolerance,'fuente_numerica':raw})

integrals=read(H/'integrales_MAT_recalculadas.csv');bysha={q['sha256']:q for q in integrals}
assert len(integrals)==208 and len(bysha)==208
for q in integrals:assert sha(R/q['archivo'])==q['sha256']
numeric_summaries=[S/'metricas.csv',S/'revision_docente/resultados.csv',S/'mejora_control/resultados_completos.csv']
numeric_rows=0
for p in numeric_summaries:
    for i,q in enumerate(read(p)):
        if q.get('etapa') not in [None,'','final'] and p.name=='metricas.csv':continue
        k=q.get('sha256','')
        if k not in bysha:raise AssertionError((p,i,'Missing archived trace',k))
        n=bysha[k]
        for a,b in [('energia_J','E_PV_J'),('referencia_J','E_GMPP_J'),('eta_E','eta_E_pct'),('eta_final','eta_f_pct')]:
            if q.get(a):check(p,str(i+1)+':'+a,q[a],n[b],1e-8,n['archivo'])
        numeric_rows+=1
controlled=js(S/'revision_mayor2/comparacion_controlada.json')
for i,q in enumerate(controlled['evidencia']):
    n=bysha[q['sha256']]
    assert q['archivo'].replace('\\','/')==n['archivo']
    check('revision_mayor2/comparacion_controlada.json',str(i+1)+':eta_E',q['eta_E'],n['eta_E_pct'],1e-8,n['archivo'])

profiles={'E1':'E1_escalones_articulo','E2':'E2_rampa20_articulo','E3':'E3_rampa50_articulo','U2':'U2_rampa','PSC-F':'PSC_fuerte','PSC-M':'PSC_moderado','PSC-D':'PSC_dinamico','X1':'X1_escalones_y_carga','X3':'X3_lobulo_remoto','X5':'X5_lobulos_secundarios'}
base={(q['perfil'],q['variante']):q for q in js(S/'metricas.json') if q['etapa']=='final'}
def raw(q,field='eta_E_pct'):return float(bysha[q['sha256']][field])
def texrows(path):
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if '&' in line:
            cells=re.split(r'(?<!\\)&',line)
            yield [re.sub(r'\\textbf\{([^}]+)\}',r'\1',c).strip().rstrip('\\').strip() for c in cells]
def num(s):return float(s.strip().replace(',','.'))
tables=[]
p=S/'tabla_energia.tex'
for cells in texrows(p):
    if cells[0] not in profiles:continue
    for label,c in zip(['PO','INC','Meng_fijo','Meng_VI','Sondeo_base','Integrado'],cells[1:]):
        q=base[profiles[cells[0]],label]
        check(p,cells[0]+':'+label,num(c),raw(q),.00050001,bysha[q['sha256']]['archivo'])
tables.append(p)
p=S/'tabla_recuperacion.tex'
names={'P\\&O':'PO','INC':'INC','Fixed-step Meng':'Meng_fijo','Meng V/I':'Meng_VI','P\\&O with probing':'Sondeo_base','Meng with probing':'Integrado'}
for c in texrows(p):
    if c[0] not in names:continue
    for ix,profile in [(2,'X1'),(4,'X3')]:
        q=base[profiles[profile],names[c[0]]]
        check(p,profile+':'+names[c[0]]+':eta_f',num(c[ix]),raw(q,'eta_f_pct'),.00050001,bysha[q['sha256']]['archivo'])
tables.append(p)
p=S/'tabla_ablacion.tex'
variants={'Completo':'Integrado','Sin memoria de dos pasos':'Sin_dos_pasos','Paso local fijo':'Sin_adaptativo','Sin sondeo programado':'Sin_sondeo','Sondeo con P\\&O local':'Sondeo_base'}
for c in texrows(p):
    if c[0] not in profiles:continue
    q=base[profiles[c[0]],variants[c[1]]];full=base[profiles[c[0]],'Integrado']
    check(p,c[0]+':'+c[1]+':eta_E',num(c[2]),raw(q),.00050001,bysha[q['sha256']]['archivo'])
    check(p,c[0]+':'+c[1]+':delta_E_J',num(c[3]),raw(q,'E_PV_J')-raw(full,'E_PV_J'),.00050001,bysha[q['sha256']]['archivo'])
tables.append(p)
p=S/'tabla_sensibilidad.tex'
for c in texrows(p):
    if c[0] not in profiles:continue
    a=raw(base[profiles[c[0]],'Integrado']);b=raw(base[profiles[c[0]],'Integrado_05us'])
    for key,x,y in zip(['eta_2us','eta_05us','delta_pp'],c[1:],[a,b,b-a]):check(p,c[0]+':'+key,num(x),y,.00050001)
tables.append(p)
p=S/'revision_docente/tabla_barrido.tex'
selected=js(S/'revision_docente/seleccion_congelada.json')
for c in texrows(p):
    try:h=num(c[0])
    except ValueError:continue
    if len(c)!=3:continue
    for control,x in zip(['PO','INC'],c[1:]):
        q=next(z for z in selected['puntuaciones'] if z['control']==control and abs(z['paso']-h)<1e-12)
        check(p,control+':h='+str(h),num(x),q['media_eta_E'],.00050001)
tables.append(p)
p=S/'mejora_control/tabla_comparativa.tex'
matrix=controlled['tabla'];order=list(profiles)
for i,profile in enumerate(order):
    candidates=[q for q in integrals if q['perfil']==profiles[profile]]
    for j,value in enumerate(matrix[i]):
        matches=[q for q in candidates if abs(float(q['eta_E_pct'])-value)<1e-8]
        assert matches,(profile,j,'Table 9 value without matching archived integral')
for c in texrows(p):
    key=re.sub(r' \([AE]\)$','',c[0])
    if key in profiles:values=matrix[order.index(key)]
    elif key=='\\midrule Media E':values=[statistics.mean(matrix[i][j] for i,x in enumerate(order) if profiles[x] in controlled['perfiles_posteriores']) for j in range(10)]
    elif key=='\\midrule Media 10':values=[statistics.mean(row[j] for row in matrix) for j in range(10)]
    else:continue
    assert len(c[1:])==len(values)
    for j,(a,b) in enumerate(zip(c[1:],values)):check(p,key+':col'+str(j+1),num(a),b,.00050001)
tables.append(p)
E=S/'mejora_control'
train=js(E/'ajuste.json');evaluation=js(E/'evaluacion.json');final=js(E/'retorno_completo.json')
gain=js(E/'seleccion_congelada.json')['seleccion']
full={(q['perfil'],q['control']):q for q in train+evaluation if q['variante']=='Completo' and abs(q['ganancia']-gain[q['control']])<1e-12}
full.update({(q['perfil'],q['control']):q for q in final})
ablation=js(E/'ablacion_meng.json')+js(E/'retorno_ablacion.json')
labels={'Completo':'Completo','Sin memoria':'Sin_memoria','Sin adaptación':'Paso_fijo','Sin sondeo':'Sin_sondeo','Sin memoria ni adaptación':'Sin_memoria_adaptacion','Sin retorno acelerado':'Retorno_original_regresion'}
p=E/'tabla_ablacion.tex'
for c in texrows(p):
    if c[0] not in ['Adaptive Meng','Adaptive Meng with probing']:continue
    control='Meng_ext' if c[0]=='Adaptive Meng' else 'Combinacion_ext';profile=profiles[c[1]]
    f=full[profile,control]
    q=f if c[2]=='Completo' else next(q for q in ablation if q['control']==control and q['perfil']==profile and q['variante']==labels[c[2]])
    check(p,':'.join(c[:3])+':eta_E',num(c[3]),raw(q),.00050001,bysha[q['sha256']]['archivo'])
    check(p,':'.join(c[:3])+':delta_E_J',num(c[4]),raw(q,'E_PV_J')-raw(f,'E_PV_J'),.00050001,bysha[q['sha256']]['archivo'])
tables.append(p)

campaign=read(D/'1_Campana_175_Corridas.csv');stats=read(D/'2_Tabla_Estadistica.csv')
assert len(campaign)==175 and len({q['ensayo_id'] for q in campaign})==175
groups=defaultdict(list);lookup={q['ensayo_id']:q for q in campaign}
for q in campaign:
    groups[q['perfil'],q['algoritmo']].append(q)
    a,b=float(q['E_PV_capturada_J']),float(q['E_GMPP_barrido_IV_J'])
    ratio=100*a/b
    # Both exported energies and eta were rounded to six decimals. Propagate
    # their rounding intervals, rather than treating rounded energies as exact.
    lo=100*(a-.5e-6)/(b+.5e-6);hi=100*(a+.5e-6)/(b-.5e-6)
    tol=max(ratio-lo,hi-ratio)+.5e-6+1e-12
    check('1_Campana_175_Corridas.csv',q['ensayo_id']+':eta_E',q['eta_E_pct'],ratio,tol)
assert len(groups)==35 and all(len(g)==5 and {int(q['repeticion_independiente']) for q in g}==set(range(1,6)) for g in groups.values())
group_stats={}
t4=2.7764451051977987
for (profile,algorithm),g in groups.items():
    eta=[100*float(q['E_PV_capturada_J'])/float(q['E_GMPP_barrido_IV_J']) for q in g]
    en=[float(q['E_PV_capturada_J']) for q in g]
    mean=statistics.mean(eta);sd=statistics.stdev(eta);ci=t4*sd/math.sqrt(5)
    group_stats[profile,algorithm]=(mean,sd,ci)
    q=next(q for q in stats if q['Perfil']==profile and q['Algoritmo']==algorithm)
    for col,value in [('eta_E_Media_pct',mean),('eta_E_SD_pct',sd),('eta_E_IC95_pp',ci),('E_PV_Media_J',statistics.mean(en)),('E_PV_SD_J',statistics.stdev(en))]:
        check('2_Tabla_Estadistica.csv',profile+':'+algorithm+':'+col,q[col],value,1.6e-6)
    check('2_Tabla_Estadistica.csv',profile+':'+algorithm+':U_ref',q['u_instrumental_k2_pp'],.003*math.sqrt(2)*float(q['eta_E_Media_pct']),.00000051)
paired=read(O5/'contrastes_pareados_5_bloques.csv')
for q in paired:
    label=q['comparison'];p=q['profile']
    if 'original' in label:a,b='Meng V/I+','Meng V/I original'
    elif 'P\\&O' in label:a,b='Combinación+ final','P&O ajustado (h=0.004)'
    elif 'sin' in label.lower():a,b='Combinación+ final','Combinación+ sin sondeo'
    elif 'sondeo' in label.lower():a,b='Combinación+ final','Sondeo previo'
    else:raise AssertionError(('Unknown contrast',label))
    byrep=lambda alg:{int(z['repeticion_independiente']):100*float(z['E_PV_capturada_J'])/float(z['E_GMPP_barrido_IV_J']) for z in groups[p,alg]}
    aa,bb=byrep(a),byrep(b);delta=[aa[k]-bb[k] for k in range(1,6)]
    m=statistics.mean(delta);s=statistics.stdev(delta);c=t4*s/math.sqrt(5)
    for col,value in [('mean_difference_pp',m),('SD_block_difference_pp',s),('CI95_low_pp',m-c),('CI95_high_pp',m+c)]:check(q['comparison'],p+':'+col,q[col],value,1e-10)
spec=importlib.util.spec_from_file_location('audit_t_quantile',O5/'auditoria_integral.py')
audit_t=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit_t)
welch_rows=read(O5/'contrastes_y_correlacion.csv')
pairs={'Meng+ / original':('Meng V/I+','Meng V/I original'),'Final / P\\&O':('Combinación+ final','P&O ajustado (h=0.004)'),'Final / sondeo previo':('Combinación+ final','Sondeo previo'),'Final / sin sondeo':('Combinación+ final','Combinación+ sin sondeo')}
for q in welch_rows:
    aa,bb=pairs[q['comparison']];x,y=group_stats[q['profile'],aa],group_stats[q['profile'],bb]
    a,b=x[1]**2/5,y[1]**2/5;se=math.sqrt(a+b);df=(a+b)**2/(a*a/4+b*b/4)
    delta=x[0]-y[0];half=audit_t.t_critical(df)*se
    for col,value in [('delta_pp',delta),('CI95_low_pp',delta-half),('CI95_high_pp',delta+half)]:check('contrastes_y_correlacion.csv',q['profile']+':'+q['comparison']+':'+col,q[col],value,2e-9)
contrast_pairs={'Final - P\\&O with probing':('Combinación+ final','Sondeo previo'),'Final - sin sondeo':('Combinación+ final','Combinación+ sin sondeo'),'Adaptive Meng - original':('Meng V/I+','Meng V/I original'),'Final - P\\&O':('Combinación+ final','P&O ajustado (h=0.004)')}
cp=R/'validacion_experimental/campana_175_revision/tabla_contrastes.tex'
for cells in texrows(cp):
    label=cells[0].replace('$-$','-')
    if label not in contrast_pairs:continue
    aa,bb=contrast_pairs[label]
    for p,c in zip(['X1','X3','X5'],cells[1:]):check(cp,p+':'+label,num(c),group_stats[p,aa][0]-group_stats[p,bb][0],.00050001)
tables.append(cp)
historical=[]
hp=R/'validacion_experimental/campana_175_revision/tabla_antecedente_base.tex'
for c in texrows(hp):
    if c[0] not in ['X1','X3']:continue
    a=num(c[2]);b=98.723 if c[0]=='X1' else 85.600;ratio=100*a/b
    tol=max(ratio-100*(a-.0005)/(b+.0005),100*(a+.0005)/(b-.0005)-ratio)+.0005
    check(hp,c[0]+':'+c[1]+':ratio_from_printed_energies',num(c[3]),ratio,tol)
    historical.append({'perfil':c[0],'control':c[1],'E_PV_impresa_J':a,'E_GMPP_impresa_J':b,'eta_impresa_pct':num(c[3]),'eta_cociente_pct':ratio,'tolerancia_redondeo_pp':tol,'tipo_de_evidencia':'Resumen energético impreso; sin atribuir reintegración de trazas históricas no conservadas'})
write('antecedente_historico_conciliado.csv',historical)

trace=read(D/'3_Trazas_X1_X3_5002_Muestras.csv');iv=read(D/'4_Curvas_IV_1500_Puntos.csv')
assert len(trace)==5002 and len(iv)==1500
tracegroups=defaultdict(list)
for q in trace:
    tracegroups[q['Perfil']].append(q)
    check('3_Trazas_X1_X3_5002_Muestras.csv',q['Perfil']+':u_GMPP:'+q['t_rel_s'],q['u_GMPP_W'],.003*float(q['GMPP_barrido_IV_W']),.00000051)
def trap(t,y):return math.fsum((t[k+1]-t[k])*(y[k]+y[k+1])/2 for k in range(len(t)-1))
tracespec=[('P_PO_004_W','ID_PO_CSV1'),('P_MengVI_Plus_W','ID_MengPlus_CSV1'),('P_Comb_Plus_W','ID_Comb_CSV1'),('P_Comb_Plus_SinSondeo_W','ID_SinSondeo_CSV1')]
for p,g in tracegroups.items():
    t=[float(q['t_rel_s']) for q in g];ref=[float(q['GMPP_barrido_IV_W']) for q in g]
    for power,idcol in tracespec:
        ids={q[idcol] for q in g};assert len(ids)==1
        trial=lookup[next(iter(ids))];assert trial['perfil']==p and int(trial['repeticion_independiente'])==3
        check('3_Trazas_X1_X3_5002_Muestras.csv',trial['ensayo_id']+':E_PV_J',trial['E_PV_capturada_J'],trap(t,[float(q[power]) for q in g]),1e-6)
        check('3_Trazas_X1_X3_5002_Muestras.csv',trial['ensayo_id']+':E_GMPP_J',trial['E_GMPP_barrido_IV_J'],trap(t,ref),1e-6)
curves=defaultdict(list)
for q in iv:
    p,v,i=float(q['P_calculada_W']),float(q['V_barrido_V']),float(q['I_barrido_A'])
    check('4_Curvas_IV_1500_Puntos.csv',q['Perfil']+':P=VI',p,v*i,2e-6)
    check('4_Curvas_IV_1500_Puntos.csv',q['Perfil']+':u_P',q['Incertidumbre_Combinada_W'],math.sqrt((.003*p)**2+(.00125*i)**2+(.00025*v)**2),.00000051)
    curves[q['Perfil'],q['Ventana_Tiempo_s']].append(q)
assert len(curves)==15 and all(len(g)==100 for g in curves.values())
refs=read(O6/'referencias_GMPP_15_ventanas.csv')
for q in refs:
    peak=max(float(z['P_calculada_W']) for z in curves[q['profile'],q['window_s']])
    check('referencias_GMPP_15_ventanas.csv',q['profile']+':'+q['window_s'],q['GMPP_measured_max_W'],peak,1e-10)
blocks=read(O5/'7_Registro_Procedimiento_Barridos_GMPP_por_Bloque.csv');assert len(blocks)==25
for q in blocks:
    block=[z for z in campaign if z['perfil']==q['Perfil'] and int(z['repeticion_independiente'])==int(q['Bloque_Repeticion'])];assert len(block)==7
    for z in block:check('7_Registro_Procedimiento_Barridos_GMPP_por_Bloque.csv',z['ensayo_id'],z['E_GMPP_barrido_IV_J'],q['E_GMPP_Asignada_Bloque_J'],1e-10)

fail=[q for q in checks if not q['coincide']]
write('conciliacion_cifras_publicadas.csv',checks)
summary=defaultdict(list)
for q in checks:summary[q['fuente_publicada']].append(q)
write('resumen_conciliacion_por_fuente.csv',[{'fuente':k,'comprobaciones':len(v),'discrepancias':sum(not q['coincide'] for q in v),'max_residuo':max(q['residuo_absoluto'] for q in v)} for k,v in summary.items()])
report={'fecha_revision':'2026-11-19','trazas_MAT_reintegradas':208,'filas_de_resumen_numerico_cotejadas':numeric_rows,'celdas_controladas_con_SHA':len(controlled['evidencia']),'tablas_numericas_con_celdas_cotejadas':[str(p.relative_to(R)).replace('\\','/') for p in tables],'corridas_originales':175,'grupos_de_cinco_repeticiones':35,'contrastes_pareados':len(paired),'contrastes_Welch':len(welch_rows),'resumenes_historicos_conciliados_aritmeticamente':len(historical),'muestras_temporales':5002,'curvas_IV':15,'puntos_IV':1500,'bloques_referencia':25,'comprobaciones_totales':len(checks),'discrepancias':fail,'CSV_originales_modificados':False,'nuevas_mediciones':0,'criterio_redondeo_cocientes_CSV':'Energies and eta rounded to six decimals: compare using 100*(A±0.5e-6)/(B∓0.5e-6) and eta rounding ±0.5e-6; not an instrumental uncertainty.','antecedente_historico':'Published rounded energy summaries are retained separately; this run does not claim reintegration of unavailable historical acquisition traces.'}
(H/'verificacion_cifras_publicadas.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ['discrepancias','tablas_numericas_con_celdas_cotejadas']},ensure_ascii=False,indent=2))
print('Discrepancias:',len(fail))
if fail:print(json.dumps(fail[:8],ensure_ascii=False,indent=2));raise SystemExit(1)
