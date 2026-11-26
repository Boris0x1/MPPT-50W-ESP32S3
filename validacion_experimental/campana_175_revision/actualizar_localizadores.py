from pathlib import Path
import json,re
from pypdf import PdfReader
R=Path(__file__).resolve().parents[2];H=Path(__file__).resolve().parent;B=R/'.build_campaign'
import sys
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import relativo as ruta_relativa_documento
aux=(B/'main.aux').read_text(encoding='utf-8')
def label(key):
 m=re.search(r'\\newlabel\{'+re.escape(key)+r'\}\{\{([^{}]+)\}\{([^{}]+)\}',aux)
 assert m,key
 return m[1],int(m[2])
def pages(start,end):return f'{start}--{end}' if end>start else str(start)
full=PdfReader(B/'main.pdf');ns=len(PdfReader(B/'Suplemento_Campana_175.pdf').pages)
s1,p1=label('sec:campana_fuentes');s2,p2=label('sec:campana_eficiencia');s3,p3=label('sec:campana_correspondencia');s4,p4=label('sec:campana_trazas');s5,p5=label('sec:campana_antecedente')
method_end=max(p1,p2-1)
method_location=('página ' if method_end==p1 else 'páginas ')+pages(p1,method_end)
tc,pc=label('tab:campana_contrastes');ts,ps=label('tab:correspondencia_ablacion');ta,pa=label('tab:exp_energia');f1,pf1=label('fig:campana_eficiencia');f2,pf2=label('fig:campana_ablacion');f3,pf3=label('fig:campana_trazas');f4,pf4=label('fig:campana_iv')
lines=[r'\begin{itemize}',rf'\item Sección {s1}, {method_location}: siete controladores, 175 registros, ablación declarada e integración según la ecuación (10).',rf'\item Sección {s2}, páginas {pages(p2,p3)}; tabla {tc}, página {pc}: Sondeo previo y diferencias entre comparadores. Figuras {f1} y {f2}, página {pf1}: eficiencias y ablación con cinco registros por grupo.',rf'\item Sección {s3}, páginas {pages(p3,p4)}; tabla {ts}, página {ps}: correspondencia con la Tabla 10, exploraciones y E1 con causa no establecida.',rf'\item Sección {s4}, página {p4}: recuperación rectificada y disponibilidad temporal. Figura {f3}, página {pf3}: potencia/tensión de la repetición 3. Figura {f4}, página {pf4}: curvas I--V/P--V.',rf'\item Sección {s5} y tabla {ta}, página {pa}: antecedente base separado. Suplemento S2, páginas 1--{ns}: originales, tabla completa, correspondencia, intervalos y rectificación de recuperación.',r'\end{itemize}']
(H/'localizadores_respuesta_3.tex').write_text('\n'.join(lines)+'\n',encoding='utf-8')
p=R/ruta_relativa_documento('Respuestas_observaciones.tex');t=p.read_text(encoding='utf-8');t=re.sub(r'(\\path\{(?:docs/manuscrito/)?main\.pdf\}, )\d+( páginas)',lambda m:m[1]+str(len(full.pages))+m[2],t)
math_pages=[i+1 for i,q in enumerate(full.pages) if 'trapezoidal' in re.sub(r'[-\s\u00ad]+','',q.extract_text())]
assert math_pages
anchor='La respuesta 1 remite al procedimiento de integración'
start=t.index(anchor) if anchor in t else t.index('Para la respuesta 1,')
end=t.index(r'\section*{Observación mayor 1',start)
note=f'La respuesta 1 remite al procedimiento de integración de la sección {s1},\n{method_location}, cuya regla trapezoidal se describe en la página {math_pages[0]}.\n\n'
t=t[:start]+note+t[end:];p.write_text(t,encoding='utf-8')
(H/'localizadores_verificados.json').write_text(json.dumps({'main_pages':len(full.pages),'S2_pages':ns,'method':label('sec:campana_fuentes'),'comparison_table':label('tab:correspondencia_ablacion'),'energy_table':label('tab:campana_contrastes'),'historical_table':label('tab:exp_energia'),'time_figure':label('fig:campana_trazas'),'IV_figure':label('fig:campana_iv'),'integration_pages':math_pages},indent=2),encoding='utf-8')
print('Exact manuscript locators generated:',len(full.pages),'pages;',ns,'supplementary pages.')
