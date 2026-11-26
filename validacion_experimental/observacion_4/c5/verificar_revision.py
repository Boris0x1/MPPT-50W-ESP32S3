"""Check the scope of the Observation 4/C5 change and refresh the source handoff."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,json,re
from pypdf import PdfReader

H=Path(__file__).resolve().parent;R=H.parents[2]
import sys
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import relativo as ruta_relativa_documento
W=Path('C:/Users/dbori/.codex/visualizations/2026/11/10/01a1c582-2706-7613-a37a-b737a08fe2bd/obs4_c5_20261118')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
baseline=json.loads((H/'integridad_inicial.json').read_text(encoding='utf-8'))
for name,digest in baseline.items():assert sha(R/ruta_relativa_documento(name))==digest,('Protected original changed',name)
with ZipFile(W/'fuentes_antes.zip') as z:
    numerical=[n for n in z.namelist() if (n.startswith('simulacion_unificada/') and ('tabla' in n or n.endswith('_manuscrito.tex'))) or ('/tabla_' in n and n.startswith('validacion_experimental/') and '/observacion_4/' not in n)]
    for name in numerical:assert z.read(name)==(R/ruta_relativa_documento(name)).read_bytes(),('Numerical table changed',name)

docs={}
for stem in ['main','Respuestas_observaciones']:
    p=R/(ruta_relativa_documento(stem+'.pdf'));pdf=PdfReader(p);pages=[q.extract_text() or '' for q in pdf.pages]
    text='\n'.join(pages)
    assert '??' not in text
    if stem=='main':assert 'El depósito público con URL o DOI queda pendiente' not in re.sub(r'\s+',' ',text)
    log=(R/'.build_campaign'/(stem+'.log')).read_text(encoding='utf-8',errors='replace')
    assert not any(t in log for t in ['Overfull','undefined','same identifier','LaTeX Error']),stem
    docs[stem]={'pages':len(pages),'sha256':sha(p),'errors':0,'broken_references':0}
assert docs['main']['pages']>=34 and docs['Respuestas_observaciones']['pages']>=19
c5=json.loads((H/'verificacion_tabla_C5.json').read_text(encoding='utf-8'))
remote=json.loads((H/'verificacion_repositorio.json').read_text(encoding='utf-8'))
aux=(R/'.build_campaign/main.aux').read_text(encoding='utf-8')
def label(key):
    m=re.search(r'\\newlabel\{'+re.escape(key)+r'\}\{\{([^{}]+)\}\{([^{}]+)\}',aux)
    assert m,key
    return m.group(1),int(m.group(2))
table_number,table_page=label('tab:configuracion_calibracion')
_,availability_page=label('sec:disponibilidad')
report={'review_date':'2026-11-18','scope':['Observación mayor 4','Requisito C5'],
        'protected_original_files_unchanged':len(baseline),'existing_numerical_tables_unchanged':len(numerical),
        'new_simulations':0,'new_experiments':0,'new_ESP_IDF_build':False,'remote_write_performed':False,
        'public_commit':remote['commit'],'public_files_verified':153,'local_files_matching_public_version':102,
        'M4_state':'Corregida mediante armonización y entrega verificable; adjuntar el paquete al evaluador',
        'C5_state':'Atendido documentalmente; contraste funcional, sin calibración certificada',
        'C5_missing_method_inputs':c5['missing_method_fields'],
        'C5_unrecorded_fields':['Fechas de contraste y caracterización','Número de serie del Fluke','Certificado de calibración vigente del Fluke'],
        'C5_calibration_certified':False,'C5_table_number':table_number,'C5_manuscript_page':table_page,
        'availability_manuscript_page':availability_page,
        'M4_response_page':5,'C5_response_page':6,'documents':docs,
        'single_responses_pdf':True,'visual_review':'Main pages and response pages inspected; C5 block kept together'}
(H/'verificacion_revision_4_C5.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')

summary='''REVISIÓN DEL 18 DE NOVIEMBRE DE 2026 - OBSERVACIÓN 4 Y REQUISITO C5

Artículo: 34 páginas. Respuestas: un único PDF de 19 páginas.
Se corrige la contradicción de la sección 3.4 (página 6) con la sección 8
(página 18). La revisión pública se identifica mediante el commit
79ff909b13bace7604f7733f8a02c012274df6e1, consultado el 18 de noviembre.
Se verifican 153 objetos de archivo Git y 102 coincidencias locales:
13 archivos de simulación, 85 del firmware y cuatro CSV de campaña.

La Tabla 13, página 12 del manuscrito, consolida 12 aspectos de configuración
y comprobación instrumental. La respuesta de la Observación 4 está en la
página 5 y la del requisito C5, en la página 6. Se distingue el diseño,
el firmware, las lecturas de contraste y las hipótesis de incertidumbre.

C5 incorpora el procedimiento comunicado para el banco LED de tres zonas,
una por grupo de 11 celdas, y la carga de salida 20-30-20 ohm en X1, con
cambios a 1,67 y 3,17 s. Los niveles se caracterizan por barridos I-V, sin
calibración radiométrica ni medición independiente de la respuesta temporal
o el efecto térmico de los LED. La descripción de método se distingue de
una bitácora contemporánea.
Las fechas, el número de serie y el certificado individual del Fluke se
indican como no documentados. El contraste es funcional, no una calibración
certificada. C5 se atiende documentalmente sin atribuir exactitud absoluta
ni trazabilidad individual no acreditadas.

Se adjunta SUPLEMENTO_REPRODUCIBILIDAD_MPPT_20261118.zip con modelos, código,
los 210 MAT históricos de simulacion_unificada, registros, fuentes, guías,
correspondencias y suplementos S1-S4. Incluye inventario SHA-256 y un
verificador de integridad. La entrega complementaria no se presenta como
publicada remotamente ni como una reproducción nueva de todos los resultados.

Los datos, modelos y controladores originales permanecen intactos. No se
ejecutaron nuevas simulaciones, experimentos ni compilaciones ESP-IDF.
Las referencias de página y tabla de las otras respuestas se actualizaron
por la nueva tabla; sus resultados se conservaron.
'''
summary=summary.replace('(página 18)',f'(página {availability_page})')
(H/'RESUMEN_REVISION_4_C5.txt').write_text(summary,encoding='utf-8')
(R/'revision_editorial/RESUMEN_CAMBIOS.txt').write_text(summary,encoding='utf-8')

archive=R/'FUENTES_CORRECCION_EDITORIAL.zip'
with ZipFile(archive) as z:names=set(z.namelist())
names.update(['secciones/03_configuracion_validacion.tex','secciones/04k_plataforma_esp32.tex',
              'secciones/07_disponibilidad.tex','validacion_experimental/observacion_4/respuesta_4.tex',
              'validacion_experimental/observacion_4/localizadores_respuesta_4.tex',
              'revision_editorial/actualizar_localizadores.py','revision_editorial/RESUMEN_CAMBIOS.txt','LEEME.txt'])
names.update(p.relative_to(R).as_posix() for p in H.iterdir() if p.is_file() and p.name not in ['manifiesto_entrega.csv','verificacion_entrega.json'])
names={n for n in names if (R/ruta_relativa_documento(n)).is_file()}
with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=9) as z:
    for n in sorted(names):z.write(R/ruta_relativa_documento(n),n)
with ZipFile(archive) as z:
    assert z.testzip() is None
    for n in z.namelist():assert z.read(n)==(R/ruta_relativa_documento(n)).read_bytes(),n
print(json.dumps({'protected_unchanged':len(baseline),'numeric_tables_unchanged':len(numerical),
                  'documents':docs,'M4':report['M4_state'],'C5':report['C5_state']},ensure_ascii=False),flush=True)
