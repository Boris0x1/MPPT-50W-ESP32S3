"""Figura de CSV recibidos; normalización explícita, sin curvas sintéticas."""
from pathlib import Path
from hashlib import sha256
import csv,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
H=Path(__file__).resolve().parent;R=H.parents[2]
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def main():
 p16=H/'16_Campana_IV_Complementaria_60_Barridos_6000_Puntos.csv';ps=H/'resumen_60_barridos_complementarios_M6.csv';p4=R/'datos/4_Curvas_IV_1500_Puntos.csv'
 pcv=H/'validacion_fuera_muestra_M6.csv';cross=read(pcv)
 data=read(p16);summary=read(ps);reference=read(p4);colors=['#233B50','#336B87','#A05C43','#54755B'];markers=['o','s','^','D']
 plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','DejaVu Serif'],'font.size':9,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
 fig,axes=plt.subplots(2,1,figsize=(7,5.1),layout='constrained');profile='X1';window='0.83 - 2.43'
 ref=[q for q in reference if q['Perfil']==profile and q['Ventana_Tiempo_s']==window];assert len(ref)==100
 axes[0].plot([float(q['V_barrido_V']) for q in ref],[float(q['P_calculada_W']) for q in ref],color='black',lw=1.1,label='Archived Rep. 3')
 keys=[(p,w) for p in ['E1','U2','X1','X3','X5'] for w in sorted({q['ventana_tiempo_s'] for q in summary if q['perfil']==p})]
 for j,(color,marker) in enumerate(zip(colors,markers),1):
  block='VAL-B'+str(j);z=[q for q in data if q['perfil']==profile and q['ventana_tiempo_s']==window and q['bloque_validacion']==block];assert len(z)==100
  axes[0].plot([float(q['V_medido_V']) for q in z],[float(q['P_medida_W'])/float(q['factor_escala_bloque']) for q in z],color=color,lw=.7,ls=['--',':','-.','--'][j-1],label=block)
 axes[0].set(xlabel='PV voltage (V)',ylabel='Power / reported scale factor (W)',title='(a) X1: window 0.83-2.43 s; measured curves normalized for comparison')
 axes[0].legend(fontsize=7.5,ncol=3,loc='upper right',frameon=False)
 for name,field,color,marker in [('Adjusted (15 windows)','adjusted','#777777','.'),('Leave one window out','error_LOO_pct','#233B50','o'),('Uniform anchor only','error_anclaje_pct','#A05C43','^')]:
  xs=[];ys=[]
  for i,(p,w) in enumerate(keys):
   if field=='adjusted':vals=[abs(float(q['error_escalado_pct'])) for q in summary if q['perfil']==p and q['ventana_tiempo_s']==w]
   else:vals=[abs(float(q[field])) for q in cross if q['perfil']==p and q['ventana']==w and q[field]!='']
   if vals:xs.append(i);ys.append(max(vals))
  axes[1].plot(xs,ys,ls='none',marker=marker,markersize=4,color=color,label=name)
 axes[1].axhline(.3,color='#888888',ls='--',lw=.8);axes[1].set_ylim(-.01,.35)
 axes[1].legend(fontsize=7.5,ncol=3,loc='upper center',frameon=False)
 labels=[];counts={}
 for p,w in keys:counts[p]=counts.get(p,0)+1;labels.append(p+'\n'+str(counts[p]))
 axes[1].set_xticks(range(15),labels)
 axes[1].set(xlabel='Profile and window index',ylabel='Maximum absolute MPP error (%)',title='(b) Maximum over four blocks per window; dashed limit: adopted 0.30%')
 for ax in axes:ax.grid(axis='y',color='#eeeeee',lw=.5)
 for ext in ['pdf','png']:fig.savefig(H/('fig_validacion_barridos_iv_M6.'+ext),dpi=300,bbox_inches='tight')
 plt.close(fig)
 (H/'procedencia_figura_M6.json').write_text(json.dumps(dict(fuentes={p.name:sha256(p.read_bytes()).hexdigest() for p in [p16,ps,p4,pcv]},normalizacion='P/factor ajustado solo en (a); (b) máximo error absoluto entre cuatro bloques, con ajuste, 60 LOO y 56 predicciones por anclaje. Anclaje excluido de su propia evaluación.',curvas_sinteticas_generadas=0,PNG_dpi=300),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':main()
