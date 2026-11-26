"""Audit the four supplied campaign CSVs without changing any source file.
All publication decisions depend on provenance and hardware traceability,
not merely on the numerical consistency checked here.
"""
from pathlib import Path
import csv, json, hashlib, math, statistics, collections, re
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
DOWNLOADS=Path('C:/Users/dbori/Downloads')
FILES=['1_Campana_175_Corridas.csv','2_Tabla_Estadistica.csv','3_Trazas_X1_X3_5002_Muestras.csv','4_Curvas_IV_1500_Puntos.csv']
SYNTH=['1_Campana_175_Corridas_SINTETICAS.csv','2_Tabla_Estadistica_SINTETICA_RECALCULADA.csv','3_Trazas_X1_X3_5002_Muestras_SINTETICAS.csv','4_Curvas_IV_1500_Puntos_SINTETICAS.csv']
PROFILES=['E1','U2','X1','X3','X5']
ALGORITHMS=['P&O ajustado (h=0.004)','INC ajustado (h=0.004)','Meng V/I original','Meng V/I+','Sondeo previo','Combinación+ final','Combinación+ sin sondeo']
LABELS=['Tuned P&O','Tuned INC','Original Meng V/I','Meng V/I+','Prior probing','Final Combination+','Combination+ without probing']
T95=2.7764451051977987

from verificar_fuentes import verificar_fuentes

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def save(name,value):(HERE/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def write_csv(name,rows):
 with (HERE/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
 campaign,provided,traces,iv=[read(HERE/'datos'/n) for n in FILES]
 assert all(q and all(v is not None and v!='' for v in q.values()) for rows in [campaign,provided,traces,iv] for q in rows)
 for rows,keys in [(campaign,['Temp_panel_C','E_GMPP_barrido_IV_J','E_PV_capturada_J','eta_E_pct','exploraciones_iniciadas']),(provided,['E_GMPP_ref_J','E_PV_Media_J','E_PV_SD_J','eta_E_Media_pct','eta_E_SD_pct','eta_E_IC95_pp'])]:
  assert all(math.isfinite(float(q[k])) for q in rows for k in keys)
 assert all(int(q['N_repeticiones'])==5 for q in provided)
 for q in provided:
  matches=[x for x in campaign if x['perfil']==q['Perfil'] and x['algoritmo']==q['Algoritmo']]
  assert abs(statistics.mean(float(x['exploraciones_iniciadas']) for x in matches)-float(q['Exploraciones_N']))<1e-9

 refs=verificar_fuentes(HERE)
 assert len(campaign)==175 and len(provided)==35 and len(traces)==5002 and len(iv)==1500
 ids={q['ensayo_id']:q for q in campaign};assert len(ids)==175
 groups=collections.defaultdict(list)
 for q in campaign:
  assert q['perfil'] in PROFILES and q['algoritmo'] in ALGORITHMS
  groups[q['perfil'],q['algoritmo']].append(q)
 assert len(groups)==35
 stats=[];rounding=[]
 for profile in PROFILES:
  for alg in ALGORITHMS:
   rows=groups[profile,alg];assert len(rows)==5 and sorted(int(q['repeticion_independiente']) for q in rows)==[1,2,3,4,5]
   energy=np.array([float(q['E_PV_capturada_J']) for q in rows]);ref=np.array([float(q['E_GMPP_barrido_IV_J']) for q in rows])
   assert np.isfinite(energy).all() and np.isfinite(ref).all() and (ref>0).all()
   eta=100*energy/ref;given=np.array([float(q['eta_E_pct']) for q in rows])
   err=float(np.max(abs(eta-given)));assert err<2e-6
   avg=float(eta.mean());sd=float(eta.std(ddof=1));half=T95*sd/math.sqrt(5)
   s=next(q for q in provided if q['Perfil']==profile and q['Algoritmo']==alg)
   discrepancies={'mean_pp':avg-float(s['eta_E_Media_pct']),'sd_pp':sd-float(s['eta_E_SD_pct']),'CI_halfwidth_pp':half-float(s['eta_E_IC95_pp']),'energy_mean_J':float(energy.mean())-float(s['E_PV_Media_J']),'energy_sd_J':float(energy.std(ddof=1))-float(s['E_PV_SD_J'])}
   assert max(abs(x) for x in discrepancies.values())<3e-6
   row=dict(profile=profile,algorithm=alg,label=LABELS[ALGORITHMS.index(alg)],n=5,mean_eta=avg,sd_eta=sd,ci95_halfwidth=half,ci95_lower=avg-half,ci95_upper=avg+half,mean_energy=float(energy.mean()),sd_energy=float(energy.std(ddof=1)),ids=';'.join(q['ensayo_id'] for q in rows))
   stats.append(row);rounding.append(dict(profile=profile,algorithm=alg,max_eta_energy_rounding_pp=err,discrepancies=discrepancies))
 contrasts=[]
 comparisons=[('Final vs prior probing','Combinación+ final','Sondeo previo'),('Probing ablation','Combinación+ final','Combinación+ sin sondeo'),('Meng extension','Meng V/I+','Meng V/I original'),('Final vs tuned P&O','Combinación+ final','P&O ajustado (h=0.004)')]
 for profile in PROFILES:
  for label,a,b in comparisons:
   aa=next(q for q in stats if q['profile']==profile and q['algorithm']==a);bb=next(q for q in stats if q['profile']==profile and q['algorithm']==b)
   contrasts.append(dict(profile=profile,comparison=label,algorithm_a=a,algorithm_b=b,delta_eta_pp=aa['mean_eta']-bb['mean_eta'],delta_energy_J=aa['mean_energy']-bb['mean_energy']))
 columns=[('P_PO_004_W','V_PO_004_V','I_PO_A','ID_PO_CSV1',ALGORITHMS[0]),('P_MengVI_Plus_W','V_MengVI_Plus_V','I_MengPlus_A','ID_MengPlus_CSV1',ALGORITHMS[3]),('P_Comb_Plus_W','V_Comb_Plus_V','I_Comb_A','ID_Comb_CSV1',ALGORITHMS[5]),('P_Comb_Plus_SinSondeo_W','V_Comb_Plus_SinSondeo_V','I_SinSondeo_A','ID_SinSondeo_CSV1',ALGORITHMS[6])]
 trace_audit=[];plot_traces=[]
 for profile in ['X1','X3']:
  rows=[q for q in traces if q['Perfil']==profile];t=np.array([float(q['t_rel_s']) for q in rows]);reference=np.array([float(q['GMPP_barrido_IV_W']) for q in rows]);assert np.max(abs(np.diff(t)-.002))<1e-12
  assert len(rows)==(2001 if profile=='X1' else 3001)
  powers=[];voltages=[];currents=[]
  for P,V,I,ID,alg in columns:
   unique=set(q[ID] for q in rows);assert len(unique)==1;uid=unique.pop();q=ids[uid]
   assert q['perfil']==profile and q['algoritmo']==alg and int(q['repeticion_independiente'])==3
   pp=np.array([float(x[P]) for x in rows]);vv=np.array([float(x[V]) for x in rows]);ii=np.array([float(x[I]) for x in rows])
   E=float(np.trapezoid(pp,t));Er=float(np.trapezoid(reference,t));Perror=float(np.max(abs(pp-vv*ii)))
   assert abs(E-float(q['E_PV_capturada_J']))<1e-7 and abs(Er-float(q['E_GMPP_barrido_IV_J']))<1e-7 and Perror<2e-7
   trace_audit.append(dict(profile=profile,algorithm=alg,run_id=uid,repetition=3,samples=len(rows),energy_J=E,reference_J=Er,eta=100*E/Er,power_VI_error_W=Perror,run_energy_error_J=E-float(q['E_PV_capturada_J'])))
   powers.append(pp.tolist());voltages.append(vv.tolist());currents.append(ii.tolist())
  state_map={'ARRANQUE':0,'RETENCION_SERVO':1,'SONDEO':2}
  plot_traces.append(dict(profile=profile,t=t.tolist(),P=np.array(powers).T.tolist(),V=np.array(voltages).T.tolist(),I=np.array(currents).T.tolist(),reference=reference.tolist(),state=[state_map[q['Estado_Comb_Plus']] for q in rows],probing=[int(q['Exploracion_Activa']) for q in rows],audit=[int(q['Auditoria_Completa_Activa']) for q in rows]))
 curves=collections.defaultdict(list)
 for q in iv:curves[q['Perfil'],q['Ventana_Tiempo_s']].append(q)
 assert len(curves)==15 and set(len(x) for x in curves.values())=={100}
 peaks=[];plot_curves=[]
 for (profile,window),rows in curves.items():
  v=np.array([float(q['V_barrido_V']) for q in rows]);i=np.array([float(q['I_barrido_A']) for q in rows]);p=np.array([float(q['P_calculada_W']) for q in rows]);assert np.all(np.diff(v)>0)
  err=float(np.max(abs(p-v*i)));assert err<2e-6
  gm=int(np.argmax(p));locals=(np.where((p[1:-1]>p[:-2])&(p[1:-1]>=p[2:]))[0]+1).tolist()
  peaks.append(dict(profile=profile,window=window,n=100,gmpp_W=float(p[gm]),vmpp_V=float(v[gm]),impp_A=float(i[gm]),gmpp_row=gm+1,max_power_product_rounding_W=err,local_peaks=[dict(index=j+1,V=float(v[j]),P=float(p[j]),global_peak=(j==gm)) for j in locals]))
  plot_curves.append(dict(profile=profile,window=window,V=v.tolist(),I=i.tolist(),P=p.tolist(),gmpp_index=gm+1,local_indices=[j+1 for j in locals]))
 # Supplied reference maxima must correspond to existing IV samples.
 for q in plot_traces:
  for window in [x for x in peaks if x['profile']==q['profile']]:
   start,end=map(float,window['window'].split(' - '));last=(end==max(q['t']))
   use=[p for t,p in zip(q['t'],q['reference']) if start<=t<end or (last and t==end)]
   assert use and max(abs(p-window['gmpp_W']) for p in use)<1e-8
 # Check provenance conflict against the nearby copies explicitly labelled synthetic.
 provenance=[]
 for new,synthetic in zip(FILES,SYNTH):
  old_path=DOWNLOADS/synthetic
  if not old_path.exists():continue
  aa=read(HERE/'datos'/new);bb=read(old_path);numeric=[];text_same=[]
  if len(aa)==len(bb):
   for key in sorted(set(aa[0])&set(bb[0])):
    try:
     x=np.array([float(q[key]) for q in aa]);y=np.array([float(q[key]) for q in bb])
     numeric.append(dict(column=key,identical=bool(np.array_equal(x,y)),max_abs_delta=float(np.max(abs(x-y)))))
    except (ValueError,TypeError):
     if all(x[key]==y[key] for x,y in zip(aa,bb)):text_same.append(key)
  provenance.append(dict(supplied=new,other_file=str(old_path),other_sha256=sha(old_path),rows=len(aa),other_rows=len(bb),supplied_origin=list(set(q.get('Origen_Datos','') for q in aa)),other_origin=list(set(q.get('Origen_Datos','') for q in bb)),numeric_comparison=numeric,text_columns_identical=text_same,all_numeric_identical=bool(numeric) and all(q['identical'] for q in numeric)))
 assert all(q['all_numeric_identical'] for q in provenance)
 # Numerical ablation code check: same code, only cfg(10) differs; full audit remains.
 code=ROOT/'simulacion_unificada/mejora_control/mppt_combinacion_mejorada_50w.m'
 assert sha(code)=='e8c045d339c498cdd2823339cbce255f5a7789cc9968a516ce493a9a0668215c'
 cfg=[0,0,.024,0,.4,0,.7,.02,10,1,8,1,1,.040,18.25/2.74];ab=cfg.copy();ab[9]=0
 ablation=dict(matlab_source=str(code.relative_to(ROOT)),sha256=sha(code),full_config=cfg,without_scheduled_probing_config=ab,only_changed_1_based_index=10,full_audits_and_recovery_retained=True,hardware_firmware_verified=False,missing=['Physical firmware/source or binary hash for both deployed versions','Per-run configuration and correspondence to loaded firmware','Original ESP32 logger exports and acquisition dates to resolve synthetic-label conflict'])
 flags=[]
 for field in ['u_instrumental_k2_pp','u_GMPP_W','Incertidumbre_Combinada_W']:flags.append(field)
 summary=dict(campaign_rows=175,unique_ids=175,groups=35,profiles=PROFILES,algorithms=ALGORITHMS,repetitions_per_group=5,statistics_consistent_to_rounding=True,trace_samples=5002,trace_algorithms=4,trace_runs=8,iv_samples=1500,iv_curves=15,all_supplied_numeric_values_match_synthetic_labelled_copies=(all(q['all_numeric_identical'] for q in provenance) if len(provenance)==4 else None),physical_campaign_provenance_verified=False,hardware_ablation_verified=False,observacion_3='Ampliacion experimental pendiente de procedencia y equivalencia del firmware desplegado',uncertainty_fields_not_used=flags,notes='Student 95% t intervals conditional on five independent repetitions; no instrument/reference uncertainty or observation 5/6 closure claimed.')
 summary.update(observacion_3='Corregida mediante ampliacion de la validacion experimental; alcance de cobertura sobre la campana declarada',firmware_inspection_declared_by_authors=True,independent_firmware_audit_performed=False,recovery_metrics_rectified_in_derived_file=True,current_inventory_record='revision_actual_descargas_20261114.json',coverage_requirement_A_records=25,coverage_requirement_B_records_per_variant=25)
 ablation['independent_reproducibility_not_supplied']=[x for x in ablation.pop('missing') if 'Campaign board identity' not in x]
 ablation['campaign_board_declared']='ESP32-S3'
 ablation['platform_correction']='Author correction: ESP32-S3; acquisition CSV labels retained unchanged.'
 ablation['firmware_inspection_declared_by_authors']=True
 ablation['hardware_firmware_verified']=False
 ablation['verification_scope']='Numerical source and archived MAT configurations independently checked; physical firmware inspection declared, not performed by this revision.'
 save('auditoria.json',dict(summary=summary,rounding=rounding,trace_runs=trace_audit,iv_peaks=peaks,provenance=provenance,ablation=ablation,author_statement=json.loads((HERE/'declaracion_autor.json').read_text(encoding='utf-8'))))
 save('datos_figuras.json',dict(profiles=PROFILES,labels=LABELS,stats=stats,traces=plot_traces,curves=plot_curves,provenance_verified=False))
 write_csv('estadisticas_recalculadas.csv',stats);write_csv('contrastes_descriptivos.csv',contrasts);write_csv('correspondencia_trazas.csv',trace_audit)
 save('contrastes.json',contrasts)
 print(json.dumps(summary,ensure_ascii=False))
 for q in contrasts:
  if q['profile'] in ['X1','X3','X5'] and q['comparison']=='Probing ablation':print(json.dumps(q,ensure_ascii=False))
if __name__=='__main__':main()
