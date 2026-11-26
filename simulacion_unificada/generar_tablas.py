import json,sys
from pathlib import Path
r=Path(__file__).resolve().parent
records=json.loads((r/'metricas.json').read_text(encoding='utf-8'))
q={(x['perfil'],x['variante']):x for x in records if x['etapa']=='final'}
cases=['E1_escalones_articulo','E2_rampa20_articulo','E3_rampa50_articulo','U2_rampa','PSC_fuerte','PSC_moderado','PSC_dinamico','X1_escalones_y_carga','X3_lobulo_remoto','X5_lobulos_secundarios']
short=['E1','E2','E3','U2','PSC-F','PSC-M','PSC-D','X1','X3','X5']
controls=['PO','INC','Meng_fijo','Meng_VI','Sondeo_base','Integrado']
if not all((c,v) in q for c in cases for v in controls):raise SystemExit('Aún faltan ejecuciones finales: no se generan tablas del artículo.')
def f(x,n=3):return f'{x:.{n}f}'.replace('.',',')
a=[r'\begin{table*}[!t]\centering\small',r'\caption{Eficiencia energética $\eta_E$ (\%) en el horizonte completo. Las seis estrategias principales comparten el panel de 50 W, el circuito, la adquisición y los perfiles. Se destaca el máximo redondeado de cada fila.}\label{tab:energia_final}',r'\begin{tabular}{lrrrrrr}\toprule',r'Perfil & P\&O & INC & Meng fijo & Meng V/I & Sondeo previo & Combinación\\\midrule']
for c,label in zip(cases,short):
 vals=[q[(c,v)]['eta_E'] for v in controls];best=max(vals)
 cells=[r'\textbf{'+f(x)+'}' if f(x)==f(best) else f(x) for x in vals]
 a.append(label+' & '+' & '.join(cells)+r'\\')
a.extend([r'\bottomrule\end{tabular}\end{table*}'])
(r/'tabla_energia.tex').write_text('\n'.join(a)+'\n',encoding='utf-8')
a=[r'\begin{table*}[!t]\centering\small',r'\caption{Ablación de la integración. $\Delta E$ es la energía de cada variante menos la del integrado en el mismo perfil; un valor positivo favorece la variante. El rango pico a pico del error utiliza potencia eléctrica sin promediar. $N$ cuenta exploraciones iniciadas antes del fin del ensayo.}\label{tab:ablacion_integrada}',r'\begin{tabular}{llrrrr}\toprule',r'Perfil & Variante & $\eta_E$ (\%) & $\Delta E$ (J) & Rango (mW) & $N$\\\midrule']
variants=['Integrado','Sin_dos_pasos','Sin_adaptativo','Sin_sondeo','Sondeo_base'];labels=['Completo','Sin memoria de dos pasos','Paso local fijo','Sin sondeo programado',r'Sondeo con P\&O local']
for c,label in [('U2_rampa','U2'),('X1_escalones_y_carga','X1'),('X3_lobulo_remoto','X3'),('X5_lobulos_secundarios','X5')]:
 base=q[(c,'Integrado')]['energia_J']
 for v,vl in zip(variants,labels):
  z=q[(c,v)];a.append(f"{label} & {vl} & {f(z['eta_E'])} & {f(z['energia_J']-base)} & {f(1000*z['rizado_W'])} & {z['exploraciones']}"+r'\\')
 a.append(r'\addlinespace[3pt]')
a.extend([r'\bottomrule\end{tabular}\end{table*}'])
(r/'tabla_ablacion.tex').write_text('\n'.join(a)+'\n',encoding='utf-8')
print('Tablas construidas desde los archivos finales y sus mismas ventanas de evaluación.')

def recovery(case,var,event):
 z=next(x for x in q[(case,var)]['recuperaciones'] if abs(x['evento_s']-event)<1e-8)
 return f(z['recuperacion_s'],3) if z['recuperacion_s'] is not None else r'$>'+f(z['censura_s'],3)+'$'

labels=['P\\&O','INC','Meng fijo','Meng V/I','Sondeo previo','Combinación']
a=[r'\begin{table*}[!t]\centering\small',r'\caption{Respuesta a los cambios de máximo remoto. $\tau_{95}$ exige sostener el 95\% del GMPP durante 50 ms. $>$ indica observación censurada antes del siguiente evento o fin; no se sustituye por cero. La eficiencia final usa la ventana común de 170 ms.}\label{tab:remotos}',r'\begin{tabular}{lrrrr}\toprule',r'Control & $\tau_{95}$ X1 (s) & $\eta_f$ X1 (\%) & $\tau_{95}$ X3 (s) & $\eta_f$ X3 (\%)\\\midrule']
for v,label in zip(controls,labels):
 a.append(f"{label} & {recovery('X1_escalones_y_carga',v,2.43)} & {f(q[('X1_escalones_y_carga',v)]['eta_final'])} & {recovery('X3_lobulo_remoto',v,1.13)} & {f(q[('X3_lobulo_remoto',v)]['eta_final'])}"+r'\\')
a.extend([r'\bottomrule\end{tabular}\end{table*}'])
(r/'tabla_recuperacion.tex').write_text('\n'.join(a)+'\n',encoding='utf-8')

if all((c,'Integrado_05us') in q for c in ['U2_rampa','X1_escalones_y_carga']):
 a=[r'\begin{table}[!t]\centering\small',r'\caption{Sensibilidad del integrado al paso eléctrico. Se conservan el promedio de 1 ms y la adquisición de 2 ms.}\label{tab:sensibilidad}',r'\begin{tabular}{lrrr}\toprule',r'Perfil & $\eta_E$: 2 $\mu$s & $\eta_E$: 0,5 $\mu$s & $\Delta$ (pp)\\\midrule']
 for c,label in [('U2_rampa','U2'),('X1_escalones_y_carga','X1')]:
  b=q[(c,'Integrado')]['eta_E'];z=q[(c,'Integrado_05us')]['eta_E']
  a.append(f'{label} & {f(b)} & {f(z)} & {f(z-b)}'+r'\\')
 a.extend([r'\bottomrule\end{tabular}\end{table}'])
 (r/'tabla_sensibilidad.tex').write_text('\n'.join(a)+'\n',encoding='utf-8')
