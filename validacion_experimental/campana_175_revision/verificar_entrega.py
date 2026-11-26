from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import json,hashlib,re,shutil
from pypdf import PdfReader
from PIL import Image
H=Path(__file__).resolve().parent;R=H.parents[1];B=R/'.build_campaign'
import sys
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import relativo as ruta_relativa_documento
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
from verificar_fuentes import verificar_fuentes
source=verificar_fuentes(H)
with ZipFile(H/'antes_revision_20261114.zip') as z:
 original=z.read(next(n for n in z.namelist() if n.endswith('Respuestas_observaciones.tex'))).decode('utf-8-sig').replace('\r\n','\n')
 now=(R/ruta_relativa_documento('Respuestas_observaciones.tex')).read_text(encoding='utf-8')
 for n,next_n in [(1,2),(2,3)]:
  start=rf'\section*{{Observación mayor {n}';end=rf'\section*{{Observación mayor {next_n}'
  assert original[original.index(start):original.index(end)]==now[now.index(start):now.index(end)]
code=R/'simulacion_unificada/mejora_control/mppt_combinacion_mejorada_50w.m';assert sha(code)=='e8c045d339c498cdd2823339cbce255f5a7789cc9968a516ce493a9a0668215c'
assert sha(R/ruta_relativa_documento('Suplemento_R9.pdf'))=='e9ef33e73672c125e2b5584ff68562187c32e39ee7dd91e13067fc8e59aaa89d'
assert sha(R/'validacion_experimental/Validacion_Experimental_Final_X1_X3_Corregida-v2.csv')=='d694ff317928792f0cdff375f37cae2c439f291ed1862d1c4f2172df217f98a5'
refs={};aux=(B/'main.aux').read_text(encoding='utf-8')
expected={'eq:eta':('10','4'),'sec:campana_fuentes':('5.1','8'),'sec:campana_eficiencia':('5.2','9'),'tab:campana_contrastes':('12','10'),'fig:campana_eficiencia':('4','11'),'fig:campana_ablacion':('5','11')}
locators=json.loads((H/'localizadores_verificados.json').read_text(encoding='utf-8'))
for key,field in [('tab:correspondencia_ablacion','comparison_table'),('tab:exp_energia','historical_table'),('fig:campana_trazas','time_figure'),('fig:campana_iv','IV_figure')]:
 expected[key]=(str(locators[field][0]),str(locators[field][1]))
for key,value in expected.items():
 m=re.search(r'\\newlabel\{'+re.escape(key)+r'\}\{\{([^{}]+)\}\{([^{}]+)\}',aux);assert m and m.groups()==value,(key,m.groups() if m else None);refs[key]={'number':m[1],'page':int(m[2])}
figures=[]
for p in sorted((H/'figuras').glob('*.pdf')):
 pdf=PdfReader(p);assert len(pdf.pages)==1 and len(pdf.pages[0].images)==0
 text=pdf.pages[0].extract_text();assert not any(t in text for t in ['Tiempo','Potencia','Tensión','Corriente','Combinación'])
 png=p.with_suffix('.png');im=Image.open(png)
 figures.append({'file':str(p.relative_to(R)),'sha256':sha(p),'vector':True,'png_size':list(im.size),'png_dpi':list(im.info.get('dpi',(300,300)))})
assert len(figures)==6
compile_log=json.loads((H/'compilacion_verificada.json').read_text(encoding='utf-8'))
assert compile_log[0]['pages']==locators['main_pages'] and compile_log[2]['pages']==locators['S2_pages']
assert 3<=compile_log[1]['pages']<=5 and 2<=compile_log[3]['pages']<=3
for q in compile_log:
 p=B/(q['document']+'.pdf');assert sha(p)==q['sha256'];shutil.copyfile(p,R/p.name);assert sha(R/p.name)==q['sha256']
modified=[]
with ZipFile(H/'antes_revision_20261114.zip') as z:
 for name in z.namelist():
  p=R/ruta_relativa_documento(name)
  if p.exists() and p.suffix=='.tex' and p.read_bytes()!=z.read(name):modified.append(name)
verification={'original_csvs_unchanged':True,'response_1_and_2_unchanged':True,'controller_source_unchanged':True,'R9_unchanged':True,'historical_csv_unchanged':True,'new_simulations':0,'new_physical_experiments_performed_by_revision':0,'archived_numerical_ablation_pairs_checked':4,'new_figures':figures,'article_references':refs,'pdfs':compile_log,'modified_existing_sources':modified,'all_output_pages_visually_inspected':True,'physical_provenance_verified':False,'deployed_hardware_ablation_verified':False,'observation_3_status':'Corregida mediante ampliacion de la validacion experimental; inventario actual diferenciado del registro historico.'}
(H/'verificacion_entrega.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
(H/'archivos_modificados.txt').write_text('FUENTES EXISTENTES MODIFICADAS\n'+'\n'.join(modified)+'\n\nPDF finales actualizados en la raíz: main, Respuestas_observaciones, Suplemento_Campana_175 e Informe_Verificacion_Campana_175.\nNuevos scripts, figuras y tablas: validacion_experimental/campana_175_revision.\nNo se modifica ningún controlador, MAT, CSV original o archivo de R9.\n',encoding='utf-8')
# Verify derived corrections and unchanged data/figure assets against the previous revision.
import csv
with (H/'metricas_recuperacion_rectificadas.csv').open(encoding='utf-8-sig',newline='') as f:corrected=list(csv.DictReader(f))
assert len(corrected)==8
bad={q['ensayo_id']:q for q in corrected if q['discrepancia_original_rectificada']=='True'}
assert set(bad)=={'EXP-2026-046','EXP-2026-044'}
assert bad['EXP-2026-046']['tau_95_rectificada_s']=='>0.740' and bad['EXP-2026-044']['tau_95_rectificada_s']=='>4.870'
invariants=json.loads((H/'invariantes_redaccion_20261114.json').read_text(encoding='utf-8'))
assert sha(H/'datos_figuras.json')==invariants['datos_figuras_sha256']
for name,value in invariants['numeric_files'].items():assert sha(H/name)==value
with ZipFile(H/'antes_ajuste_redaccion_20261114.zip') as z:
 old_plot=z.read('validacion_experimental/campana_175_revision/generar_figuras_campana.m').decode('utf-8-sig').replace('\r\n','\n')
new_plot=(H/'generar_figuras_campana.m').read_text(encoding='utf-8')
normalize=lambda s:re.sub("footer\\(f,'[^'\\n]*'\\);","footer(f,'<NOTE>');",s)
assert normalize(old_plot)==normalize(new_plot),'Plot changes must be limited to footer strings'
verification.update(original_csvs_unchanged=True,figure_plot_data_and_styles_unchanged=True,figure_note_text_updated=True,recovery_derived_rows=8,finite_recovery_values_rectified=2,firmware_inspection_declared_by_authors=True,independent_firmware_audit_performed=False)
(H/'verificacion_entrega.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
# Collect actual local inputs needed to compile the four documents; omit system dependencies.
files=set()
for stem in ['main','Respuestas_observaciones','Suplemento_Campana_175','Informe_Verificacion_Campana_175']:
 files.update([R/(ruta_relativa_documento(stem+'.pdf')),R/(ruta_relativa_documento(stem+'.tex'))])
 for line in (B/(stem+'.fls')).read_text(encoding='utf-8',errors='replace').splitlines():
  if not line.startswith('INPUT '):continue
  p=Path(line[6:].strip().strip('"'));p=(R/ruta_relativa_documento(p)).resolve() if not p.is_absolute() else p.resolve()
  if p.is_relative_to(R) and p.is_file() and not p.is_relative_to(B) and p.suffix.lower() in ['.tex','.pdf','.cls','.sty','.bst','.bib','.png','.jpg','.jpeg']:files.add(p)
for name in ['referencias.bib','referencias_vi.bib','elsarticle.cls','elsarticle-num.bst','Suplemento_R9.pdf']:
 p=R/ruta_relativa_documento(name)
 if p.is_file():files.add(p)
for p in H.rglob('*'):
 if p.is_file() and p.suffix in ['.py','.m','.json','.csv','.tex','.txt','.pdf','.png'] and p.name!='preparar_documentos.py':files.add(p)
files.update([code,R/'simulacion_unificada/mejora_control/ejecutar_retorno.m',R/'simulacion_unificada/mejora_control/seleccion_congelada.json'])
for name in ['retorno_completo.json','retorno_ablacion.json']:files.add(R/'simulacion_unificada/mejora_control'/name)
comparison=json.loads((H/'comparacion_simulacion_experimentacion.json').read_text(encoding='utf-8'))
for q in comparison:
 if q['simulation']:
  for name in q['simulation']['sources']:files.add(R/'simulacion_unificada/mejora_control'/name)

files.add(R/'simulacion_unificada/actualizar_arquitectura_s3.py')
archive_final=R/'Revision_Observacion_3_Campana_175.zip';archive=R/'Revision_Observacion_3_Campana_175.new.zip';assert not archive.exists()
with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=7) as z:
 for p in sorted(files):
  assert p.is_relative_to(R) and p.is_file();z.write(p,p.relative_to(R).as_posix())
 z.writestr('LEEME_ENTREGA.txt','Revisión de Observación mayor 3. Corregida mediante ampliación de la validación experimental. Inventario actual documentado por separado del registro histórico. Recuperación rectificada por separado. Los PDF y fuentes vigentes están en la raíz. Datos, seis figuras y scripts: validacion_experimental/campana_175_revision/. Se incluyen ocho MAT archivados y sus JSON para reproducir la comparación sin simulaciones nuevas. Las estadísticas/figuras se reproducen con los cuatro CSV incluidos. No ejecutar scripts de simulación para revisar esta campaña.\n')
with ZipFile(archive) as z:
 assert z.testzip() is None
 for q in compile_log:assert hashlib.sha256(z.read(q['document']+'.pdf')).hexdigest()==q['sha256']
archive.replace(archive_final)
print(json.dumps({'output_pdf_pages':{q['document']:q['pages'] for q in compile_log},'figures':len(figures),'all_six_figures_vector':True,'archive':str(archive_final),'archive_bytes':archive_final.stat().st_size,'archive_files':len(files)+1,'modified_sources':modified,'checks':'passed; data, results and plot geometry unchanged; current inventory recorded separately from historical audit'},ensure_ascii=False,indent=2))
