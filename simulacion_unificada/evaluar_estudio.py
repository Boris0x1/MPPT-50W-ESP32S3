import sys,hashlib,json,csv
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'.deps'))
import numpy as np
from scipy.io import loadmat

def metrics(d):
 t=np.asarray(d['t']); y=np.asarray(d['y']); p=y[:,0]; r=np.asarray(d['reference']); end=float(d['duration'])
 energy=float(np.trapezoid(p,t)); eref=float(np.trapezoid(r,t))
 w=(t>=end-.18)&(t<=end-.01)
 raw=d['raw']; raw=raw[0] if isinstance(raw,list) else raw
 tr=np.asarray(raw['t']); yr=np.asarray(raw['y']); rw=(tr>=end-.18)&(tr<=end-.01)
 refraw=r[np.clip(np.searchsorted(t,tr[rw]+1e-12,side='right')-1,0,len(t)-1)]
 error=yr[rw,0]-refraw
 result={'energia_J':energy,'referencia_J':eref,'eta_E':100*energy/eref,'deficit_J':float(np.trapezoid(np.maximum(r-p,0),t)),
 'eta_final':100*float(np.mean(p[w]))/float(np.mean(r[w])), 'rizado_W':float(np.ptp(error)),
 'tiempo_ejecucion_s':float(d['elapsed_s'])}
 diag=np.asarray(d['diagnostico']);td=np.asarray(d['t_diagnostico']); phase=diag[:,0]
 intervals=[];mask=np.isin(phase,[1,2,4]);start=None
 # Count complete departures after first retained point, not initial acquisition.
 held=False
 for k,q in enumerate(phase):
  if q==3:held=True
  if held and q!=3 and start is None:start=td[k]
  if start is not None and (q==3 or k==len(phase)-1):
   stop=td[k];ix=(t>=start)&(t<=stop)
   intervals.append((float(start),float(stop),float(np.trapezoid(np.maximum(r[ix]-p[ix],0),t[ix]))));start=None
 result['excursiones_s']=sum(b-a for a,b,_ in intervals);result['deficit_excursiones_J']=sum(x[2] for x in intervals)
 starts=np.flatnonzero(np.diff(np.r_[False,diag[:,1]>0].astype(int))==1)
 # A trigger exactly at tf has no observed excursion and is not counted.
 result['exploraciones']=int(np.sum(td[starts]<end-1e-9))
 events=np.unique(np.asarray(d['events']).ravel());recover=[]
 for i,event in enumerate(events):
  if event>=end:continue
  stop=events[i+1] if i+1<len(events) else end
  ix=np.where((t>=event+.001)&(t<=stop))[0];good=p>=.95*r;run=None;latency=None
  for k in ix:
   if good[k]:
    if run is None:run=k
    if t[k]-t[run]>=.05-1e-9:latency=float(t[run]-event);break
   else:run=None
  recover.append({'evento_s':float(event),'recuperacion_s':latency,'censura_s':float(stop-event)})
 result['recuperaciones']=recover
 result['arranque95_s']=next((x['recuperacion_s'] for x in recover if abs(x['evento_s'])<1e-9),None)
 return result

def main():
 records=[]
 for f in sorted((root/'datos').glob('*.mat')):
  d=loadmat(f,simplify_cells=True)['data'];q=metrics(d)
  q.update(archivo=f.name,perfil=d['perfil'],variante=d['variante'],etapa=d['etapa'],sha256=hashlib.sha256(f.read_bytes()).hexdigest())
  records.append(q)
 (root/'metricas.json').write_text(json.dumps(records,indent=2,ensure_ascii=False),encoding='utf-8')
 if records:
  keys=[k for k in records[0] if k!='recuperaciones']
  with (root/'metricas.csv').open('w',newline='',encoding='utf-8-sig') as fp:
   w=csv.DictWriter(fp,fieldnames=keys,extrasaction='ignore');w.writeheader();w.writerows(records)
 if '--resumen' in sys.argv:
  counts={e:sum(q['etapa']==e for q in records) for e in sorted({q['etapa'] for q in records})}
  print(json.dumps({'archivos_evaluados':len(records),'por_etapa':counts},ensure_ascii=False))
 else:
  for q in records:print(q['etapa'],q['perfil'],q['variante'],f"eta={q['eta_E']:.4f}% final={q['eta_final']:.3f}% ripple={q['rizado_W']:.6g} W runtime={q['tiempo_ejecucion_s']:.1f}s")
if __name__=='__main__':main()
