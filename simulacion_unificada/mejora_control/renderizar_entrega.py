"""Render both compiled PDFs and export searchable text for visual QA."""
from pathlib import Path
import argparse,json,hashlib
import pypdfium2 as pdfium
from pypdf import PdfReader

a=argparse.ArgumentParser();a.add_argument('--source',type=Path,required=True);a.add_argument('--dest',type=Path,required=True)
a.add_argument('--names',nargs='+',default=['main','Respuesta_observaciones','Suplemento_R9'])
args=a.parse_args();args.dest.mkdir(parents=True,exist_ok=True)
report=[]
for name in args.names:
    file=args.source/(name+'.pdf');doc=pdfium.PdfDocument(file);reader=PdfReader(file);pages=[]
    for i in range(len(doc)):
        page=doc[i];dest=args.dest/f'{name}_{i+1:02d}.png'
        bitmap=page.render(scale=1.5);bitmap.to_pil().save(dest)
        txt=reader.pages[i].extract_text() or ''
        (args.dest/f'{name}_{i+1:02d}.txt').write_text(txt,encoding='utf-8')
        assert '??' not in txt, f'Unresolved reference in {name}, page {i+1}'
        pages.append({'pagina':i+1,'imagen':str(dest.resolve()),'caracteres_texto':len(txt)})
        page.close()
    doc.close()
    report.append({'archivo':name+'.pdf','paginas':len(pages),'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'detalle':pages})
(args.dest/'renderizado.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps([{k:v for k,v in r.items() if k!='detalle'} for r in report],ensure_ascii=False))
