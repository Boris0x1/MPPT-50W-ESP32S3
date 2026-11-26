"""Compile the existing LaTeX documents into their organized publication folders."""
from pathlib import Path
import subprocess,json,hashlib,sys,shutil
from pypdf import PdfReader
R=Path(__file__).resolve().parents[2];H=Path(__file__).resolve().parent;B=R/'.build_campaign';B.mkdir(exist_ok=True)
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import fuente,pdf
S=R/'docs/fuentes_latex'
all_docs=['main','Respuestas_observaciones','Suplemento_R9','Suplemento_Campana_175','Informe_Verificacion_Campana_175','Suplemento_Incertidumbre','Suplemento_Presupuesto_Conservador']
docs=sys.argv[1:] or all_docs
assert all(q in all_docs for q in docs)
old_log=json.loads((H/'compilacion_verificada.json').read_text(encoding='utf-8')) if (H/'compilacion_verificada.json').exists() else []
log=[q for q in old_log if q['document'] in all_docs and q['document'] not in docs]
for stem in docs:
 passes=3 if stem in ['main','Suplemento_Incertidumbre','Suplemento_Presupuesto_Conservador'] else 2
 for number in range(1,passes+1):
  args=['pdflatex','-interaction=nonstopmode','-halt-on-error','-file-line-error','-recorder','-output-directory='+str(B),fuente(stem).name]
  result=subprocess.run(args,cwd=S,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
  (B/(stem+f'_pass{number}.txt')).write_text(result.stdout,encoding='utf-8')
  if result.returncode:print(result.stdout[-5000:]);raise SystemExit(result.returncode)
  if stem in ['main','Suplemento_Incertidumbre','Suplemento_Presupuesto_Conservador'] and number==1:
   bib=subprocess.run(['bibtex',str(B/stem)],cwd=S,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
   (B/(stem+'_bibtex.txt')).write_text(bib.stdout,encoding='utf-8');assert bib.returncode==0,bib.stdout
 text=(B/(stem+'.log')).read_text(encoding='utf-8',errors='replace')
 assert 'Overfull' not in text,(stem,'Overfull')
 assert 'undefined' not in text.lower(),(stem,'undefined')
 target=pdf(stem);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(B/(stem+'.pdf'),target)
 with target.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
 item=dict(document=stem,pages=len(PdfReader(target).pages),bytes=target.stat().st_size,sha256=digest,passes=passes,overfull_boxes=0,undefined_references=0,ruta_pdf=target.relative_to(R).as_posix(),ruta_fuente=fuente(stem).relative_to(R).as_posix())
 log.append(item);print(stem,item['pages'],'pages; no overflow/undefined references',flush=True)
log=sorted(log,key=lambda q:all_docs.index(q['document']))
(H/'compilacion_verificada.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf-8')
