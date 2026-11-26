import sys,json
from pathlib import Path
root=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'.deps'))
import numpy as np
from scipy.io import loadmat
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'axes.titlesize':9,'axes.labelsize':8,'legend.fontsize':7,'axes.unicode_minus':False,'pdf.fonttype':42,'savefig.bbox':'tight'})
COLORS={'PO':'#527DA5','INC':'#858991','Meng_fijo':'#B58A40','Meng_VI':'#DB7831','Integrado':'#087E67','Sin_dos_pasos':'#92629A','Sin_adaptativo':'#5887A1','Sin_sondeo':'#B56558','Sondeo_base':'#316D80'}
LABELS={'PO':'P&O','INC':'INC','Meng_fijo':'Meng: paso fijo','Meng_VI':'Meng: V/I','Integrado':'Combinación','Sin_dos_pasos':'Sin dos pasos','Sin_adaptativo':'Sin adaptación','Sin_sondeo':'Sin sondeo','Sondeo_base':'Sondeo previo'}

def data(case,var):
 f=root/'datos'/f'final__{case}__{var}.mat'
 return loadmat(f,simplify_cells=True)['data']

def save(fig,name):
 from nombres_controladores import display
 from matplotlib.text import Text
 for label in fig.findobj(Text): label.set_text(display(label.get_text()))
 out=root/'figuras';out.mkdir(exist_ok=True)
 fig.savefig(out/(name+'.pdf'));fig.savefig(out/(name+'.png'),dpi=170);plt.close(fig)

def panel(ax,d,col,label,voltage=False):
 t=d['t'];y=d['y'];k=1 if voltage else 0
 ax.plot(t[::10],y[::10,k],color=col,lw=1,ls='--' if label in ['Sondeo previo','INC'] else '-',label=label)

def traces():
 cases=['E1_escalones_articulo','U2_rampa','PSC_moderado','PSC_dinamico']
 titles=['Escalones del artículo, panel de 50 W','Rampa amplia U2','Sombreado estático PSC-M','Sombreado cambiante PSC-D']
 fig,axs=plt.subplots(2,2,figsize=(7.25,4.4),layout='constrained')
 for ax,case,title in zip(axs.flat,cases,titles):
  d=data(case,'Integrado');ax.plot(d['t'][::10],d['reference'][::10],':',color='#25282C',lw=1.2,label='GMPP externo')
  for var in ['PO','INC','Meng_VI','Sondeo_base','Integrado']:panel(ax,data(case,var),COLORS[var],LABELS[var])
  ax.set(title=title,xlabel='Tiempo (s)',ylabel='Potencia FV (W)');ax.grid(alpha=.22)
 handles,labels=axs.flat[0].get_legend_handles_labels();fig.legend(handles,labels,loc='outside upper center',ncol=3)
 save(fig,'comparacion_replica_50w')

def remote_traces():
 fig,axs=plt.subplots(2,2,figsize=(7.25,4.4),layout='constrained',sharex='col')
 for j,case in enumerate(['X1_escalones_y_carga','X3_lobulo_remoto']):
  d=data(case,'Integrado');axs[0,j].plot(d['t'][::10],d['reference'][::10],':',color='#25282C',lw=1.2,label='GMPP externo')
  for var in ['Meng_VI','Sondeo_base','Integrado']:
   for row in range(2):panel(axs[row,j],data(case,var),COLORS[var],LABELS[var],row==1)
  axs[0,j].set_title(['X1: máximo remoto a mayor tensión','X3: máximo remoto a menor tensión'][j])
  axs[0,j].set_ylabel('Potencia FV (W)');axs[1,j].set_ylabel('Tensión FV (V)');axs[1,j].set_xlabel('Tiempo (s)')
  for ax in axs[:,j]:ax.grid(alpha=.22)
 handles,labels=axs[0,0].get_legend_handles_labels();fig.legend(handles,labels,loc='outside upper center',ncol=4)
 save(fig,'deteccion_remota_integrada')

def ablations(metrics):
 qs={(q['perfil'],q['variante']):q for q in metrics if q['etapa']=='final'}
 cases=['U2_rampa','X1_escalones_y_carga','X3_lobulo_remoto','X5_lobulos_secundarios']
 variants=['Sin_dos_pasos','Sin_adaptativo','Sin_sondeo','Sondeo_base']
 vals=np.array([[qs[(p,v)]['eta_E']-qs[(p,'Integrado')]['eta_E'] for p in cases] for v in variants])
 fig,ax=plt.subplots(figsize=(7.1,2.6),layout='constrained');m=max(1,float(np.max(abs(vals))))
 im=ax.imshow(vals,aspect='auto',cmap='RdYlGn',vmin=-m,vmax=m)
 ax.set_xticks(range(4),['U2','X1','X3','X5']);ax.set_yticks(range(4),[LABELS[v] for v in variants])
 for i in range(4):
  for j in range(4):ax.text(j,i,f'{vals[i,j]:+.2f}',ha='center',va='center',fontweight='bold',color='white' if abs(vals[i,j])/m>.6 else '#20262C')
 ax.set_title('Cambio de eficiencia al retirar componentes (variante - combinación, pp)')
 fig.colorbar(im,ax=ax,label='Puntos porcentuales');save(fig,'ablacion_integracion')

def architecture():
 fig,ax=plt.subplots(figsize=(7.2,3.15),layout='constrained');ax.set(xlim=(0,10),ylim=(-.95,4));ax.axis('off')
 def box(x,y,w,h,label,color='#EAF1F6'):
  ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.07',fc=color,ec='#40566B',lw=.8))
  ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=8)
 def arrow(a,b,label='',xy=None,style='-'):
  ax.annotate('',xy=b,xytext=a,arrowprops=dict(arrowstyle='->',lw=1,color='#34495E',linestyle=style))
  if label:ax.text(*(xy or ((a[0]+b[0])/2,(a[1]+b[1])/2+.12)),label,ha='center',fontsize=7)
 box(.15,2.65,2.0,.88,'Panel de 50 W\n3 grupos con bypass')
 box(3.5,2.65,2,.88,'Boost conmutado\nL = 2,2 mH; C = 2 mF')
 box(7.25,2.65,2.1,.88,'Carga resistiva\nPerfil común R(t)')
 arrow((2.22,3.1),(3.43,3.1),'Vpv, Ipv');arrow((5.57,3.1),(7.18,3.1),'Potencia de salida')
 box(.15,.9,2.0,.9,'Adquisición INA226\nPar V/I cada 2 ms')
 box(3.3,.8,3.1,1.1,'Control seleccionado\nP&O / INC / Meng / sondeo\nCombinación y ablaciones','#E8F3EF')
 box(7.25,.9,2.1,.9,'PWM de 75 kHz\nModelo numérico')
 arrow((1.15,2.58),(1.15,1.87));arrow((2.22,1.35),(3.23,1.35),'V, I')
 arrow((6.47,1.35),(7.18,1.35),'D')
 ax.plot([8.3,8.3,4.5],[1.87,2.25,2.25],color='#34495E',lw=1)
 arrow((4.5,2.25),(4.5,2.58))
 ax.text(5,.16,'GMPP externo: sólo evaluación de energía y recuperación; no entra al control.',ha='center',fontsize=8,color='#465260')
 ax.add_patch(FancyBboxPatch((6.85,-.83),2.9,.70,boxstyle='round,pad=0.07',fc='#FFF3E5',ec='#8A663B',lw=.8,linestyle='--'))
 ax.text(8.30,-.48,'ESP32-S3: MCPWM\nDriver de compuerta IR2110',ha='center',va='center',fontsize=7.5)
 ax.text(.15,-.48,'Hardware: PWM mediante MCPWM.\nResolución física distinta de la consigna del modelo.',ha='left',va='center',fontsize=7.5,color='#465260')
 save(fig,'arquitectura_unificada')

def final_power():
 fig,axs=plt.subplots(1,2,figsize=(7.2,2.4),layout='constrained',sharex=True)
 for var in ['PO','Meng_VI','Sondeo_base','Integrado']:
  d=data('E1_escalones_articulo',var);t=d['raw']['t'];p=d['raw']['y'][:,0];w=(t>=.95)&(t<=.98)
  axs[0].plot(t[w],p[w],lw=.7,color=COLORS[var],label=LABELS[var])
  if var in ['Sondeo_base','Integrado']:
   axs[1].plot(t[w],1000*(p[w]-np.mean(p[w])),lw=.7,color=COLORS[var],label=LABELS[var])
 axs[0].set(title='E1: potencia eléctrica sin promediar',ylabel='Potencia FV (W)')
 axs[1].set(title='Detalle de las dos estrategias con retención',ylabel='Desviación de la media (mW)')
 for ax in axs:ax.set_xlabel('Tiempo (s)');ax.grid(alpha=.2)
 handles,labels=axs[0].get_legend_handles_labels();fig.legend(handles,labels,loc='outside upper center',ncol=4)
 save(fig,'estabilidad_e1')

if __name__=='__main__':
 records=json.loads((root/'metricas.json').read_text(encoding='utf-8'))
 architecture();traces();remote_traces();ablations(records);final_power()
 print('Figuras generadas exclusivamente desde las ejecuciones finales.')
