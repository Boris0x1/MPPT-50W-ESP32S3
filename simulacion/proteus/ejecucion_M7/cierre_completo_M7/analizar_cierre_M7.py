"""Procesa exclusivamente UART real archivada; no produce señales de una planta.

La energía usa el reloj de adquisición del firmware, no el de recepción UART.
La identidad con C es el cotejo CPython del módulo puro; no certifica la
aritmética de coma flotante de la compilación MicroPython del emulador.
"""
from pathlib import Path
from hashlib import sha256
from statistics import mean, pstdev
from collections import Counter
import csv, io, json, re

H=Path(__file__).resolve().parent
HEADER='case,step,t_ms,V_pv_V,I_pv_A,P_pv_W,duty_applied,duty_next,algo,state,probe_count,hold_flag,scan_type,trigger,updates,dt_min_us,dt_max_us,compute_max_us,status'
PMP=50.00667625147193
sha=lambda p:sha256(p.read_bytes()).hexdigest()

def window(rows,a,b):
    r=[x for x in rows if a<=float(x['t_ms'])<=b]
    if len(r)<2:return dict(n=len(r),disponible=False)
    t=[float(x['t_ms'])/1000 for x in r];p=[float(x['P_pv_W']) for x in r]
    w=sum((v-u)*(x+y)/2 for u,v,x,y in zip(t,t[1:],p,p[1:]))/(t[-1]-t[0])
    return dict(n=len(r),disponible=True,t_ms=[t[0]*1000,t[-1]*1000],P_media_integrada_W=w,
        eta_energetica_modelo_pct=100*w/PMP,P_min_W=min(p),P_max_W=max(p),P_desv_W=pstdev(p),
        **{k:mean(float(x[k]) for x in r) for k in ['V_pv_V','I_pv_A','duty_applied']})

def process(folder):
    candidates=list(folder.glob('esp32model_ESP*.log'))
    if not candidates:return dict(ejecutada=False)
    assert len(candidates)==1,'Registro de ejecución ambiguo'
    raw=candidates[0]
    text=raw.read_text(encoding='utf-8');records=[]
    for time,payload in re.findall(r'^\s*(\d+\.\d+)\s+UART0\s+(P[1-6],.*)$',text,re.M):
        parts=next(csv.reader([payload]))
        if len(parts)!=len(HEADER.split(',')):raise ValueError('Trama incompleta '+payload)
        records.append(dict(zip(['t_proteus_recepcion_s']+HEADER.split(','),[time]+parts)))
    with (folder/'telemetria.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['t_proteus_recepcion_s']+HEADER.split(','));writer.writeheader();writer.writerows(records)
    if not records:return dict(ejecutada=True,n_tramas=0,sha256_log=sha(raw),error='Sin tramas válidas')
    assert all(abs(float(r['V_pv_V'])*float(r['I_pv_A'])-float(r['P_pv_W']))<.0004 for r in records)
    assert all(0<=float(r['duty_next'])<=716/1024+1e-7 for r in records)
    assert all(float(b['t_ms'])>float(a['t_ms']) for a,b in zip(records,records[1:]))
    out=dict(ejecutada=True,n_tramas=len(records),t_ms=[float(records[0]['t_ms']),float(records[-1]['t_ms'])],
        estados=dict(Counter(r['state'] for r in records)),eventos_sondeo_max=max(int(r['probe_count']) for r in records),
        retencion_tramas=sum(int(r['hold_flag']) for r in records),
        periodo_actualizacion_us=[min(int(r['dt_min_us']) for r in records if int(r['dt_min_us'])>0),max(int(r['dt_max_us']) for r in records)],
        compute_max_us=max(int(r['compute_max_us']) for r in records),status=dict(Counter(r['status'] for r in records)),
        arranque_comun_58_278ms=window(records,57.9,278.1),regimen_comun_218_278ms=window(records,217.9,278.1),
        ultimos_100ms=window(records,float(records[-1]['t_ms'])-100,float(records[-1]['t_ms'])),
        sha256_log=sha(raw),sha256_csv=sha(folder/'telemetria.csv'))
    if folder.name.startswith('P4'):
        out['ciclo_carga']={}
        for label,a,b in [('antes_20ohm',1.08,1.18),('carga_30ohm',1.48,1.68),('retorno_20ohm',1.90,2.10)]:
            selected=[r for r in records if a<=float(r['t_proteus_recepcion_s'])<=b]
            out['ciclo_carga'][label]=window(selected,-1,1e9)
        out['ciclo_carga']['nota']='Ventanas alejadas de bordes 1.2 y 1.7 s; reloj externo de recepción UART, no instante exacto de adquisición.'
    if folder.name.startswith('P6'):
        # Los 50 W de la planta STC anterior no son referencia de esta planta PSC.
        for value in out.values():
            if isinstance(value,dict):value.pop('eta_energetica_modelo_pct',None)
        out['referencia_STC_50W_aplicable']=False
        out['alcance']='Potencia UART del modelo de tres grupos bajo [1000,350,100] W/m2; no dividir por la referencia STC de 50 W.'
    (folder/'analisis.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return out

def main():
    results={}
    for p in sorted(H.glob('P[1-6]_*')):
        if not p.is_dir():continue
        final=p/'temporizacion_final' if p.name.startswith('P5') else p
        value=process(final)
        value['carpeta_evidencia']=final.relative_to(H).as_posix()
        if p.name.startswith('P5'):
            value['intentos_conservados']={q.relative_to(H).as_posix():process(q) for q in [p,p/'temporizacion_mejorada',p/'temporizacion_icount1']}
        results[p.name]=value
    report=dict(alcance='Lecturas I2C y reloj emulados; una corrida por caso; sin mediciones físicas nuevas.',
                referencia_STC_W=PMP,pruebas=results)
    (H/'resultados_pruebas_Proteus.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for name,values in results.items():print(name,json.dumps(values,ensure_ascii=False))
if __name__=='__main__':main()
