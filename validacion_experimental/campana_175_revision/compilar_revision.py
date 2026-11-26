from pathlib import Path
import subprocess,json,hashlib,sys
from pypdf import PdfReader
R=Path(__file__).resolve().parents[2];H=Path(__file__).resolve().parent;B=R/'.build_campaign';B.mkdir(exist_ok=True)
sys.path.insert(0,str(R/'simulacion_unificada'))
from nombres_controladores import latex
for source in R.rglob('*.tex'):
 if any(part in source.parts for part in ['.build_campaign','.build_nombres','Diagramas_MPPT_Inkscape']):continue
 before=source.read_text(encoding='utf-8');after=latex(before)
 if before!=after:source.write_text(after,encoding='utf-8')
all_docs=['main','Respuestas_observaciones','Suplemento_R9','Suplemento_Campana_175','Informe_Verificacion_Campana_175','Suplemento_Incertidumbre','Suplemento_Presupuesto_Conservador']
docs=sys.argv[1:] or all_docs
assert all(q in all_docs for q in docs)
old_log=json.loads((H/'compilacion_verificada.json').read_text(encoding='utf-8')) if (H/'compilacion_verificada.json').exists() else []
log=[q for q in old_log if q['document'] in all_docs and q['document'] not in docs]
for stem in docs:
 passes=3 if stem in ['main','Suplemento_Incertidumbre','Suplemento_Presupuesto_Conservador'] else 2
 for p in range(1,passes+1):
  args=['pdflatex','-interaction=nonstopmode','-halt-on-error','-file-line-error','-recorder','-output-directory=.build_campaign',stem+'.tex']
  r=subprocess.run(args,cwd=R,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
  (B/(stem+f'_pass{p}.txt')).write_text(r.stdout,encoding='utf-8')
  if r.returncode:
   print(r.stdout[-4000:]);raise SystemExit(r.returncode)
  if stem in ['main','Suplemento_Incertidumbre','Suplemento_Presupuesto_Conservador'] and p==1:
   bib=subprocess.run(['bibtex','.build_campaign/'+stem],cwd=R,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
   (B/(stem+'_bibtex.txt')).write_text(bib.stdout,encoding='utf-8')
   assert bib.returncode==0,bib.stdout
 text=(B/(stem+'.log')).read_text(encoding='utf-8',errors='replace')
 assert 'Overfull' not in text,(stem,'Overfull')
 assert 'undefined' not in text.lower(),(stem,'undefined')
 f=B/(stem+'.pdf');log.append({'document':stem,'pages':len(PdfReader(f).pages),'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'passes':passes,'overfull_boxes':0,'undefined_references':0})
 print(stem,log[-1]['pages'],'pages; no overflow/undefined references',flush=True)
log=sorted(log,key=lambda q:all_docs.index(q['document']))
(H/'compilacion_verificada.json').write_text(json.dumps(log,indent=2),encoding='utf-8')
