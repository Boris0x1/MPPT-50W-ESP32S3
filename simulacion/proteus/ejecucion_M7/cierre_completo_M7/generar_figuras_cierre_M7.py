"""Figuras de UART real. No interpola una planta ni fabrica muestras ausentes."""
from pathlib import Path
from hashlib import sha256
import csv,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

H=Path(__file__).resolve().parent
plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','DejaVu Serif'],
                     'font.size':9,'pdf.fonttype':42,'ps.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})

def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def draw(folder,xkey,xscale,basename,load=False):
    data=rows(folder/'telemetria.csv');assert len(data)>2
    x=[float(r[xkey])*xscale for r in data]
    fig,axes=plt.subplots(3,1,figsize=(7.0,4.5),sharex=True,gridspec_kw={'height_ratios':[1.35,1,1]},layout='constrained')
    for ax,k,label,color in zip(axes,['P_pv_W','duty_applied','state'],['PV power (W)','Applied duty','Supervisor state'],['#143e62','#246e55','#444444']):
        values=[float(r[k]) for r in data]
        if k=='state':ax.step(x,values,where='post',color=color,lw=1);ax.set_yticks(range(6),['S'+str(i) for i in range(6)])
        else:ax.plot(x,values,color=color,lw=1.1,marker='.',markersize=2)
        ax.set_ylabel(label);ax.grid(axis='y',alpha=.22,lw=.5)
        if load:
            ax.axvline(1.2,color='#92522b',ls='--',lw=.8);ax.axvline(1.7,color='#92522b',ls='--',lw=.8)
            ax.set_xlim(max(0.6,min(x)),min(2.11,max(x)))
    if load:
        axes[0].axhline(50.00667625147193,color='#777777',ls=':',lw=.8)
        for t,text in [(1.2,'20 → 30 Ω'),(1.7,'30 → 20 Ω')]:
            axes[0].annotate(text,xy=(t,1.025),xycoords=('data','axes fraction'),xytext=(3,2),textcoords='offset points',va='bottom',fontsize=8,annotation_clip=False)
        axes[-1].set_xlabel('Proteus UART reception time (s)')
    else:axes[-1].set_xlabel('Controller acquisition time (s)')
    for suffix in ['pdf','png']:fig.savefig(H/(basename+'.'+suffix),dpi=300,bbox_inches='tight')
    plt.close(fig)
    return dict(archivo_fuente=(folder/'telemetria.csv').relative_to(H).as_posix(),
                SHA256_csv=sha256((folder/'telemetria.csv').read_bytes()).hexdigest(),
                numero_muestras=len(data),muestras_nuevas_generadas=0)

def main():
    proof={}
    p4=H/'P4_escalon_carga_20_30_20';p6=H/'P6_sombreado_parcial_PSC'
    if (p4/'telemetria.csv').exists():proof['ciclo_carga']=draw(p4,'t_proteus_recepcion_s',1,'Proteus_M7_Ciclo_Carga',True)
    if (p6/'telemetria.csv').exists():proof['sombreado']=draw(p6,'t_ms',.001,'Proteus_M7_Sombreado_Parcial')
    (H/'procedencia_figuras.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(proof,ensure_ascii=False))
if __name__=='__main__':main()
