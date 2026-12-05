"""Cotejo independiente, ponderación energética y sensibilidad sin reemplazar datos.

VAL-B1..B4 pertenecen a una campaña posterior. Su asignación a cuatro bloques
históricos es solo un escenario de sensibilidad, no una correspondencia medida.
"""
from pathlib import Path
from hashlib import sha256
from collections import defaultdict,Counter
from itertools import permutations
import argparse,csv,json,re
import numpy as np
from scipy.stats import t

H=Path(__file__).resolve().parent
def sha(p):return sha256(p.read_bytes()).hexdigest()
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,data):
 with p.open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--repo',type=Path,default=Path('.'));R=parser.parse_args().repo.resolve()
 originals=sorted(p for p in R.rglob('*.csv') if '.git' not in p.parts and re.match(r'^[1-8]_',p.name))
 before={p.relative_to(R).as_posix():sha(p) for p in originals}
 p16=H/'16_Campana_IV_Complementaria_60_Barridos_6000_Puntos.csv';pr=H/'registro_serie_crudo_iv_M6.csv'
 p4=R/'datos/4_Curvas_IV_1500_Puntos.csv';p1=R/'datos/1_Campana_175_Corridas.csv'
 data=read(p16);raw=read(pr);ref=read(p4);campaign=read(p1);checks=[]
 def check(name,ok,value=None):checks.append(dict(criterio=name,cumple=bool(ok),evidencia=value))
 groups=defaultdict(list);refs=defaultdict(list)
 for q in data:groups[q['barrido_id']].append(q)
 for q in ref:refs[(q['Perfil'],q['Ventana_Tiempo_s'])].append(q)
 rawmap={(q['barrido_id'],int(q['punto_idx'])):q for q in raw}
 check('6000 puntos en ambos archivos y claves crudas únicas',len(data)==len(raw)==len(rawmap)==6000)
 check('60 barridos de 100 puntos',len(groups)==60 and all(len(z)==100 for z in groups.values()))
 error={k:0. for k in ['V_ADC_V','I_ADC_A','P_VI_W','tiempo_ms','prediccion_interp_W','residuo_W']};bad=[];sweeps=[];ratios={}
 for bid,g in groups.items():
  q=g[0];key=(q['perfil'],q['ventana_tiempo_s']);base=sorted(refs[key],key=lambda z:float(z['V_barrido_V']));factor=float(q['factor_escala_bloque'])
  v=np.array([float(z['V_medido_V']) for z in g]);power=np.array([float(z['P_medida_W']) for z in g]);pred=factor*np.interp(v,[float(z['V_barrido_V']) for z in base],[float(z['P_calculada_W']) for z in base]);pg=max(float(z['P_calculada_W']) for z in base)*factor
  fields=['perfil','ventana_tiempo_s','bloque_validacion','repeticion_validacion','fecha_hora_utc5','factor_escala_bloque','cadena_adquisicion','tipo_ensayo']
  check('Metadatos constantes '+bid,all(len({z[k] for z in g})==1 for k in fields))
  check('Índice y tiempo completos '+bid,[int(z['punto_idx']) for z in g]==list(range(1,101)) and all(float(b['t_barrido_ms'])>float(a['t_barrido_ms']) for a,b in zip(g,g[1:])))
  for n,z in enumerate(g):
   rr=rawmap[(bid,int(z['punto_idx']))]
   if any(int(z[k])!=int(rr[k]) for k in ['bus_raw_LSB','shunt_raw_LSB']):bad.append((bid,n))
   vv=float(z['V_medido_V']);ii=float(z['I_medido_A']);pp=float(z['P_medida_W'])
   values=dict(V_ADC_V=abs(vv-int(rr['bus_raw_LSB'])*.00125),I_ADC_A=abs(ii-int(rr['shunt_raw_LSB'])*.00025),P_VI_W=abs(pp-vv*ii),tiempo_ms=abs(float(z['t_barrido_ms'])-int(rr['t_us'])/1000),prediccion_interp_W=abs(float(z['P_rep3_escalada_interp_W'])-pred[n]),residuo_W=abs(float(z['residuo_curva_W'])-(pp-float(z['P_rep3_escalada_interp_W']))))
   for k,val in values.items():error[k]=max(error[k],float(val))
  bounds=[float(x.strip()) for x in q['ventana_tiempo_s'].split(' - ')];dt=bounds[1]-bounds[0]
  peak=int(np.argmax(power));basepeak=max(base,key=lambda z:float(z['P_calculada_W']));diff=100*(max(power)/pg-1)
  sweeps.append(dict(barrido_id=bid,perfil=q['perfil'],bloque=q['bloque_validacion'],ventana=q['ventana_tiempo_s'],duracion_ventana_s=dt,P_med_W=float(max(power)),P_esc_W=pg,P_rep3_W=pg/factor,factor=factor,error_pct=float(diff),RMSE_pct=float(100*np.sqrt(np.mean((power-pred)**2))/pg),residuo_puntual_max_pct=float(100*np.max(np.abs(power-pred))/pg),delta_V_GMPP_V=float(v[peak]-float(basepeak['V_barrido_V']))))
 check('ADC crudo coincide en 6000 puntos',not bad,len(bad))
 for key,tol in dict(V_ADC_V=1e-12,I_ADC_A=1e-12,P_VI_W=5.01e-7,tiempo_ms=1e-12,prediccion_interp_W=5.01e-7,residuo_W=1.01e-6).items():check('Redondeo/conversión '+key,error[key]<=tol,dict(maximo=error[key],tolerancia=tol))
 check('15 ventanas con cuatro barridos cada una',len(refs)==15 and Counter((z['perfil'],z['ventana']) for z in sweeps)=={key:4 for key in refs})
 cross=read(H/'validacion_fuera_muestra_M6.csv');crossmap={z['barrido_id']:z for z in cross};loo=[];anchor=[];cv_errors=[]
 for block in ['VAL-B1','VAL-B2','VAL-B3','VAL-B4']:
  z=[q for q in sweeps if q['bloque']==block];rat=[q['P_med_W']/q['P_rep3_W'] for q in z];fit=sum(rat)/len(rat)
  check('Factor ajustado como media de 15 razones '+block,all(abs(q['factor']-fit)<=5.01e-7 for q in z))
  anc=next(q for q in z if q['perfil']=='E1' and q['ventana']=='0.30 - 0.50');anchor_factor=anc['P_med_W']/anc['P_rep3_W']
  for q in z:
   factor_loo=sum(other['P_med_W']/other['P_rep3_W'] for other in z if other['barrido_id']!=q['barrido_id'])/14
   err=100*((q['P_med_W']/q['P_rep3_W'])/factor_loo-1);loo.append(err);cv_errors.append(abs(err-float(crossmap[q['barrido_id']]['error_LOO_pct'])))
   if q['barrido_id']!=anc['barrido_id']:
    err=100*((q['P_med_W']/q['P_rep3_W'])/anchor_factor-1);anchor.append(err);cv_errors.append(abs(err-float(crossmap[q['barrido_id']]['error_anclaje_pct'])))
 check('Cotejo independiente de 60 LOO y 56 predicciones desde anclaje',len(loo)==60 and len(anchor)==56 and max(cv_errors)<1e-9,max(cv_errors))
 check('Errores fuera de muestra inferiores al umbral adoptado',max(map(abs,loo))<.3 and max(map(abs,anchor))<.3)
 for profile in ['E1','U2','X1','X3','X5']:
  for block in ['VAL-B1','VAL-B2','VAL-B3','VAL-B4']:
   z=[z for z in sweeps if z['perfil']==profile and z['bloque']==block];assert len(z)==sum(key[0]==profile for key in refs)
   ratios[(profile,block)]=sum(q['P_med_W']*q['duracion_ventana_s'] for q in z)/sum(q['P_esc_W']*q['duracion_ventana_s'] for q in z)
 pairs=[('Meng+ / original','Meng V/I+','Meng V/I original'),('Final / P&O','Combinación+ final','P&O ajustado (h=0.004)'),('Final / sondeo previo','Combinación+ final','Sondeo previo'),('Final / sin sondeo','Combinación+ final','Combinación+ sin sondeo')]
 lookup={(q['perfil'],q['algoritmo'],int(q['repeticion_independiente'])):100*float(q['E_PV_capturada_J'])/float(q['E_GMPP_barrido_IV_J']) for q in campaign};tc=float(t.ppf(.975,4));impacts=[];shifts=[]
 assert len(campaign)==len(lookup)==175
 for scenario,mapping in enumerate(permutations([1,2,4,5]),1):
  assigned={rep:'VAL-B'+str(j+1) for j,rep in enumerate(mapping)}
  for profile in ['E1','U2','X1','X3','X5']:
   for name,aa,bb in pairs:
    d=np.array([lookup[(profile,aa,rep)]-lookup[(profile,bb,rep)] for rep in range(1,6)])
    f=np.array([ratios[(profile,assigned[rep])] if rep!=3 else 1. for rep in range(1,6)]);dp=d/f
    mean=float(np.mean(d));meanp=float(np.mean(dp));hw=float(tc*np.std(d,ddof=1)/np.sqrt(5));hwp=float(tc*np.std(dp,ddof=1)/np.sqrt(5))
    sig=abs(mean)>hw;sigp=abs(meanp)>hwp
    impacts.append(dict(escenario=scenario,asignacion_VALB1_B2_B3_B4_a_repeticiones=str(mapping),perfil=profile,contraste=name,delta_original_pp=mean,IC95_original_inf=mean-hw,IC95_original_sup=mean+hw,delta_perturbada_pp=meanp,IC95_perturbado_inf=meanp-hwp,IC95_perturbado_sup=meanp+hwp,cambio_delta_pp=meanp-mean,signo_igual=bool(np.sign(mean)==np.sign(meanp)),clasificacion_IC_igual=bool(sig==sigp)))
  for q in campaign:
   rep=int(q['repeticion_independiente']);f=ratios[(q['perfil'],assigned[rep])] if rep!=3 else 1.;eta=lookup[(q['perfil'],q['algoritmo'],rep)];shifts.append(abs(eta/f-eta))
 check('20 contrastes por las 24 asignaciones de sensibilidad',len(impacts)==480)
 check('Signos e IC invariantes en todos los escenarios',all(q['signo_igual'] and q['clasificacion_IC_igual'] for q in impacts))
 write(H/'impacto_20_contrastes_ponderado_M6.csv',[q for q in impacts if q['escenario']==1]);write(H/'sensibilidad_24_asignaciones_M6.csv',impacts)
 after={p.relative_to(R).as_posix():sha(p) for p in originals};check('Originales CSV 1–8 intactos',before==after)
 report=dict(resultado='CONCILIADO' if all(q['cumple'] for q in checks) else 'DISCREPANCIAS',criterios=len(checks),aprobados=sum(q['cumple'] for q in checks),comprobaciones=checks,
  perfil_ventanas={profile:dict(n=sum(z['perfil']==profile for z in sweeps),max_abs_error_GMPP_pct=max(abs(z['error_pct']) for z in sweeps if z['perfil']==profile),max_RMSE_curva_pct=max(z['RMSE_pct'] for z in sweeps if z['perfil']==profile)) for profile in ['E1','U2','X1','X3','X5']},
  max_abs_error_GMPP_pct=max(abs(z['error_pct']) for z in sweeps),max_RMSE_curva_pct=max(z['RMSE_pct'] for z in sweeps),max_residuo_puntual_normalizado_pct=max(z['residuo_puntual_max_pct'] for z in sweeps),errores_conversion=error,
  fuera_muestra=dict(LOO_n=60,LOO_max_abs_error_pct=max(map(abs,loo)),anclaje_n=56,anclaje_max_abs_error_pct=max(map(abs,anchor)),max_discrepancia_cotejo_pct=max(cv_errors),alcance='La ventana evaluada no participa en el factor; separación dentro del bloque, no validación externa de la cadena metrológica.'),
  impacto_ponderado=dict(formula='r=sum(Pmax_medido_j*duracion_j)/sum(Pmax_rep3_j*factor_bloque*duracion_j); eta_escenario=eta_original/r',max_cambio_contraste_pp_asignacion_v2=max(abs(q['cambio_delta_pp']) for q in impacts if q['escenario']==1),max_cambio_contraste_pp_24_asignaciones=max(abs(q['cambio_delta_pp']) for q in impacts),max_cambio_eta_corrida_pp_24_asignaciones=max(shifts),signo_y_IC_invariantes=sum(q['signo_igual'] and q['clasificacion_IC_igual'] for q in impacts),evaluaciones=len(impacts)),
  limites=['Campaña posterior VAL-B1..B4, no barridos históricos faltantes ni nuevas repeticiones de la campaña de 175 corridas.','Las 24 asignaciones son escenarios de sensibilidad; no una vinculación medida con repeticiones históricas. No se reemplazan sus denominadores.','El máximo discreto dentro de 0,30% respalda el escalado en estas condiciones; no demuestra cobertura metrológica k=2 ni exactitud absoluta certificada.','La escala env_empirica_k2_pct del v2 es descriptiva, 2*sqrt(media^2+s^2) con cuatro observaciones, no cobertura certificada.','La regresión Voc/temperatura es descriptiva y está confundida con irradiancia/ventana; no es calibración térmica ni radiométrica.','El criterio mismo_lobulo del v2 usa |deltaV|<0.5 V; no prueba identidad topológica ni exactitud del máximo continuo.'],
  archivos_entrada_sha256={p.relative_to(R).as_posix():sha(p) for p in [p16,pr,p4,p1,H/'validacion_fuera_muestra_M6.csv',H/'validar_campana_iv_M6_v2.py',Path(__file__)]},integridad_originales=dict(antes=before,despues=after,alterados=[p for p in before if before[p]!=after[p]]))
 (H/'auditoria_independiente_campana_M6.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k not in ['comprobaciones','archivos_entrada_sha256','integridad_originales']},ensure_ascii=False,indent=2));return 0 if report['resultado']=='CONCILIADO' else 1
if __name__=='__main__':raise SystemExit(main())
