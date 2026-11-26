"""Create a self-contained, checksummed reviewer handoff without changing research data."""
from pathlib import Path,PurePosixPath
from zipfile import ZipFile,ZIP_DEFLATED
import csv,hashlib,io,json,sys,urllib.request

H=Path(__file__).resolve().parent;R=H.parents[2]
import sys
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import relativo as ruta_relativa_documento
W=Path(sys.argv[1]) if len(sys.argv)>1 else R/'entrega_obs4_c5'
W.mkdir(parents=True,exist_ok=True)
archive=W/'SUPLEMENTO_REPRODUCIBILIDAD_MPPT_20261118.zip'
remote=json.loads((H/'verificacion_repositorio.json').read_text(encoding='utf-8'))
if not (W/'repositorio_publico.zip').exists():
    request=urllib.request.Request('https://codeload.github.com/Boris0x1/MPPT-50W-ESP32S3/zip/'+remote['commit'],headers={'User-Agent':'MPPT-Research-Artifact-Verification'})
    (W/'repositorio_publico.zip').write_bytes(urllib.request.urlopen(request,timeout=60).read())
public=ZipFile(W/'repositorio_publico.zip');prefix=public.namelist()[0]
entries={}
def add_file(path,arc,origin):
    path=Path(path)
    assert path.is_file(),path
    assert not PurePosixPath(arc).is_absolute() and '..' not in PurePosixPath(arc).parts,arc
    entries[arc]={'path':path,'origin':origin}
def add_bytes(data,arc,origin):entries[arc]={'bytes':data,'origin':origin}
for name in public.namelist():
    if name.endswith('/'):continue
    rel=name[len(prefix):]
    add_bytes(public.read(name),'proyecto/'+rel,'Repositorio público '+remote['commit'])
for p in (R/'ACTUALIZACION_REPOSITORIO').rglob('*'):
    if p.is_file():add_file(p,'proyecto/'+p.relative_to(R/'ACTUALIZACION_REPOSITORIO').as_posix(),'Complemento de documentación y correspondencias')
for dirname in ['simulacion_unificada','validacion_experimental','figuras','secciones']:
    for p in (R/ruta_relativa_documento(dirname)).rglob('*'):
        if p.is_relative_to(H) and p.name in {'manifiesto_entrega.csv','verificacion_entrega.json','verificacion_revision_4_C5.json'}:
            continue
        if p.is_file() and not any(q in {'__pycache__','.git'} for q in p.parts):
            add_file(p,'proyecto/'+p.relative_to(R).as_posix(),'Archivo local de investigación; conservar mediciones y resultados')
for name in ['main','Respuestas_observaciones','Suplemento_R9','Suplemento_Campana_175','Suplemento_Incertidumbre','Suplemento_Presupuesto_Conservador','Informe_Verificacion_Campana_175']:
    for suffix in ['.pdf','.tex']:add_file(R/(ruta_relativa_documento(name+suffix)),'proyecto/'+name+suffix,'Documento de la revisión del 18 de noviembre de 2026')
for name in ['compilar.ps1','LEEME.txt','referencias.bib','referencias_vi.bib','elsarticle.cls','elsarticle-num.bst','ACTUALIZACION_REPOSITORIO.zip']:
    add_file(R/ruta_relativa_documento(name),'proyecto/'+name,'Fuentes y soporte de compilación y entrega')
for name in ['actualizar_localizadores.py','respuestas_menores.tex','respuestas_recomendaciones.tex','cuadro_verificacion.tex','verificacion.json']:
    add_file(R/'revision_editorial'/name,'proyecto/revision_editorial/'+name,'Fuentes del único documento de respuestas')

verification_script='''from pathlib import Path
import csv,hashlib
R=Path(__file__).resolve().parent
with (R/'MANIFIESTO_SHA256.csv').open(encoding='utf-8',newline='') as f:
    rows=list(csv.DictReader(f))
for q in rows:
    p=(R/q['ruta']).resolve()
    assert p.is_relative_to(R),q['ruta']
    assert p.is_file(),('Falta archivo',q['ruta'])
    assert p.stat().st_size==int(q['bytes']),('Tamaño distinto',q['ruta'])
    assert hashlib.sha256(p.read_bytes()).hexdigest()==q['sha256'],('Contenido distinto',q['ruta'])
print('Integridad correcta:',len(rows),'archivos.')
'''
readme='''# Entrega verificable de la Observación 4 y el requisito C5

Versión de entrega: 18 de noviembre de 2026.

Esta entrega acompaña al manuscrito y al único documento de respuestas. Reúne
los materiales citados para que el evaluador pueda inspeccionarlos directamente.
No implica aceptación editorial ni una nueva validación física o numérica.

## Inicio

1. Descomprima todo el archivo, conservando las carpetas.
2. Ejecute `python verificar_integridad.py` desde esta carpeta. Solo utiliza la
   biblioteca estándar de Python 3.10 o posterior y verifica el manifiesto.
3. Abra `proyecto/main.pdf` y `proyecto/Respuestas_observaciones.pdf`.
4. Consulte `INDICE_EVIDENCIAS.csv` para localizar las fuentes de cada requisito.

## Versión pública y complementos

El repositorio público es https://github.com/Boris0x1/MPPT-50W-ESP32S3.
La copia de referencia procede del commit COMMIT. Sus 153 archivos se
contrastaron con los identificadores de contenido Git. Trece archivos de
simulación, 85 del firmware y cuatro CSV coinciden con las versiones locales.
Las guías y correspondencias complementarias se incorporan sobre esa copia.
El manifiesto registra la procedencia final de cada archivo. La entrega local
no se describe como una publicación remota de esos complementos.

## Datos y simulación

- `proyecto/simulacion/`: modelos y funciones individualizadas de la copia pública.
- `proyecto/simulacion_unificada/`: fuentes, perfiles, resultados y MAT históricos
  conservados del banco numérico. Incluye las carpetas `revision_docente`,
  `revision_mayor2` y `mejora_control`; los MAT de entrada no se confunden con
  resultados ni con mediciones físicas.
- `proyecto/validacion_experimental/campana_175_revision/datos/`: los cuatro CSV
  originales de la campaña de 175 corridas, sin alterar etiquetas o lecturas.
- `proyecto/validacion_experimental/observacion_5/`: registros originales de
  contraste Fluke, caracterización térmica, barridos por bloque y sus análisis.
  Los documentos históricos se distinguen del dictamen y fuentes vigentes.

Los nombres anteriores de algoritmos y las etiquetas de exportación de los CSV
se conservan como parte de los originales; las tablas del manuscrito utilizan
la nomenclatura vigente. Los valores de recuperación rectificados son métricas
derivadas y no sustituyen las lecturas originales.

Para MATLAB/Simulink se conserva el entorno documentado en el manuscrito
(R2024b Update 10 y Specialized Power Systems) y las instrucciones de
`proyecto/simulacion/README.md` y `proyecto/reproducibilidad/README.md`.
Los resultados archivados son inspeccionables; su presencia no certifica que
una reproducción íntegra de todas las tablas se haya ejecutado durante esta
entrega. Los verificadores históricos pueden referirse a versiones anteriores.

## Configuración y comprobaciones C5

`proyecto/validacion_experimental/observacion_4/c5/` contiene la tabla derivada,
el generador, el mapa de fuentes, el registro de verificación y la respuesta.
La tabla separa valores nominales, parámetros de firmware, mediciones e hipótesis.
Los campos que no se documentan en las fuentes se identifican expresamente.
El contraste de cuatro puntos no se presenta como calibración certificada.
Puede regenerarse la tabla con:

`python proyecto/validacion_experimental/observacion_4/c5/generar_tabla_c5.py`

## Firmware y hardware

`proyecto/firmware/MPPT_ESP32-S3_7_algoritmos/` contiene el firmware y sus archivos
de construcción y configuración. La lógica comparada en el ordenador, una
compilación ESP-IDF para la placa y los ensayos físicos son evidencias distintas.
No se atribuye una compilación ESP-IDF nueva a esta revisión documental.
El hardware y los diagramas se consultan en `proyecto/hardware/`,
`proyecto/docs/diagramas/` y los apéndices del manuscrito. La simulación electrónica
integral de la Observación 7 no se presenta como realizada.

## Integridad y alcance

`MANIFIESTO_SHA256.csv` contiene tamaño, huella y procedencia de cada archivo,
salvo el propio manifiesto. La huella SHA-256 externa del ZIP cubre el archivo
completo. Los datos y controladores originales se conservan sin modificar.
Los suplementos S1–S4 están incluidos y conservan sus resultados.
'''.replace('COMMIT',remote['commit'])
index_rows=[
 ['M4','Disponibilidad coherente','proyecto/main.pdf; proyecto/Respuestas_observaciones.pdf','Secciones 3.4 y 8; respuesta mayor 4'],
 ['M4','Revisión pública e inventario','proyecto/validacion_experimental/observacion_4/c5/verificacion_repositorio.json','153 archivos públicos; 102 coincidencias locales'],
 ['M4/M1','Entradas, resultados y trazas MAT','proyecto/simulacion_unificada/','MAT históricos y sus ejecutores; identificar el banco en sus subcarpetas'],
 ['M4/M3/M5','Campaña original','proyecto/validacion_experimental/campana_175_revision/datos/','Cuatro CSV originales; 175 corridas, 5002 filas temporales y 1500 puntos I-V'],
 ['M4/M5/M6','Registros instrumentales','proyecto/validacion_experimental/observacion_5/','CSV 5, caracterización R010 y procedimiento de 25 bloques'],
 ['C5','Tabla y mapa de fuentes','proyecto/validacion_experimental/observacion_4/c5/','Configuración, contraste y campos no documentados'],
 ['M4/M8','Código y correspondencias','proyecto/docs/diagramas/; proyecto/firmware/MPPT_ESP32-S3_7_algoritmos/','Rutas publicadas y tablas de correspondencia complementarias'],
 ['M4','Suplementos completos','proyecto/Suplemento_R9.pdf; proyecto/Suplemento_Campana_175.pdf; proyecto/Suplemento_Incertidumbre.pdf; proyecto/Suplemento_Presupuesto_Conservador.pdf','S1-S4 y sus fuentes LaTeX']]
s=io.StringIO(newline='');writer=csv.writer(s);writer.writerow(['requisito','asunto','ruta','alcance']);writer.writerows(index_rows)
add_bytes(readme.encode('utf-8'),'LEER_PRIMERO.md','Guía de la entrega')
add_bytes(verification_script.encode('utf-8'),'verificar_integridad.py','Verificador del inventario')
add_bytes(s.getvalue().encode('utf-8'),'INDICE_EVIDENCIAS.csv','Correspondencia de requisitos con archivos')
meta={'version':'2026-11-18','public_commit':remote['commit'],'public_files_verified':153,
      'new_simulations':False,'new_experiments':False,'new_ESP_IDF_build':False,
      'note':'Archivos entregados para inspección; los resultados científicos y sus límites se conservan.'}
add_bytes(json.dumps(meta,ensure_ascii=False,indent=2).encode('utf-8'),'METADATOS_ENTREGA.json','Identificación de versión y alcance')

manifest=[]
for name,q in sorted(entries.items()):
    if 'path' in q:
        p=q['path'];data=p.read_bytes();size=p.stat().st_size
    else:data=q['bytes'];size=len(data)
    manifest.append({'ruta':name,'bytes':size,'sha256':hashlib.sha256(data).hexdigest(),'procedencia':q['origin']})
s=io.StringIO(newline='');writer=csv.DictWriter(s,fieldnames=['ruta','bytes','sha256','procedencia']);writer.writeheader();writer.writerows(manifest)
manifest_bytes=s.getvalue().encode('utf-8')
(H/'manifiesto_entrega.csv').write_bytes(manifest_bytes)
print('Packaging',len(entries),'files;',sum(q['bytes'] for q in manifest)//2**20,'MiB before compression',flush=True)
with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=6) as z:
    for name,q in sorted(entries.items()):
        if 'path' in q:z.write(q['path'],name)
        else:z.writestr(name,q['bytes'])
    z.writestr('MANIFIESTO_SHA256.csv',manifest_bytes)
with ZipFile(archive) as z:
    for q in manifest:
        b=z.read(q['ruta']);assert len(b)==q['bytes'] and hashlib.sha256(b).hexdigest()==q['sha256'],q['ruta']
    assert z.read('MANIFIESTO_SHA256.csv')==manifest_bytes
digest=hashlib.sha256(archive.read_bytes()).hexdigest()
archive.with_suffix('.zip.sha256').write_text(digest+'  '+archive.name+'\n',encoding='ascii')
report={'archive':str(archive),'sha256':digest,'bytes':archive.stat().st_size,'files_in_manifest':len(manifest),
        'public_commit':remote['commit'],'all_entries_sha256_verified':True,
        'historical_MAT_files':sum(q['ruta'].startswith('proyecto/simulacion_unificada/') and q['ruta'].endswith('.mat') for q in manifest)}
(H/'verificacion_entrega.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False),flush=True)
