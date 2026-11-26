"""Verify retained research files and duplicated staging content after project cleanup."""
from pathlib import Path
import hashlib,json,ast,zipfile

R=Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import relativo as ruta_relativa_documento
H=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
before=json.loads((H/'integridad_antes_limpieza.json').read_text(encoding='utf-8'))
ext={'.csv','.mat','.slx','.m','.c','.cpp','.h','.png','.jpeg','.jpg','.svg'}
files=[p for p in R.rglob('*') if p.is_file()]
by_hash={sha(p):p.relative_to(R).as_posix() for p in files if p.suffix.lower() in ext}
duplicates=[];retained=0
for name,digest in before['protected'].items():
    p=R/ruta_relativa_documento(name)
    if p.exists():
        assert sha(p)==digest,('Changed research file',name)
        retained+=1
    else:
        assert name.startswith(('PARA_GITHUB_SIMULACION/','PARA_GITHUB_REPRODUCIBILIDAD/')),name
        assert digest in by_hash,('Missing unique research file',name)
        duplicates.append({'removed_staging_copy':name,'identical_retained_file':by_hash[digest],'sha256':digest})

report=json.loads((H/'VERIFICACION_FINAL.json').read_text(encoding='utf-8'))
for stem,doc in report['pdfs'].items():assert sha(R/f'{stem}.pdf')==doc['sha256'],stem
for name in ['revision_editorial/actualizar_localizadores.py',
             'validacion_experimental/campana_175_revision/compilar_revision.py',
             'revision_editorial/cierre_final/verificar_integridad.py']:
    ast.parse((R/ruta_relativa_documento(name)).read_text(encoding='utf-8'),filename=name)
plan=json.loads((H/'limpieza_plan_verificado.json').read_text(encoding='utf-8'))
assert all(not (R/q['path']).exists() for q in plan)
after_bytes=sum(p.stat().st_size for p in files)
report.update(
    protected_files_retained_at_original_paths=retained,
    removed_staging_copies_with_identical_originals=len(duplicates),
    protected_original_content_preserved=True,
    cleanup={'before_bytes':before['total_bytes'],'after_bytes_before_final_packaging':after_bytes,
             'removed_files':sum(q['file_count'] for q in plan),
             'removed_bytes_including_temporary_QA':sum(q['bytes'] for q in plan),
             'removed_paths':[q['path'] for q in plan]},
    python_source_syntax_valid=True)
(H/'duplicados_retirados_verificados.json').write_text(json.dumps(duplicates,ensure_ascii=False,indent=2),encoding='utf-8')
for p in [H/'VERIFICACION_FINAL.json',R/'revision_editorial/VERIFICACION_FINAL.json']:
    p.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')

archive=R/'FUENTES_CORRECCION_EDITORIAL.zip'
with zipfile.ZipFile(archive) as z:names=set(z.namelist())
names.update(report['modified_existing_tex_bib'])
names.update(['main.tex','compilar.ps1','LEEME.txt',
              'revision_editorial/actualizar_localizadores.py',
              'revision_editorial/RESUMEN_CAMBIOS.txt',
              'revision_editorial/VERIFICACION_FINAL.json',
              'revision_editorial/cierre_final/ESTADO_OBSERVACIONES.txt',
              'revision_editorial/cierre_final/VERIFICACION_FINAL.json',
              'validacion_experimental/campana_175_revision/compilar_revision.py'])
names={n for n in names if (R/ruta_relativa_documento(n)).is_file()}
report['source_files_in_zip']=len(names)
for p in [H/'VERIFICACION_FINAL.json',R/'revision_editorial/VERIFICACION_FINAL.json']:
    p.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for n in sorted(names):z.write(R/ruta_relativa_documento(n),n)
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for n in z.namelist():assert hashlib.sha256(z.read(n)).hexdigest()==sha(R/ruta_relativa_documento(n)),n

total=sum(p.stat().st_size for p in R.rglob('*') if p.is_file())
clean_summary=f'''LIMPIEZA FINAL Y VERIFICACIÓN - 17 DE NOVIEMBRE DE 2026

Tamaño inicial: {before['total_bytes']/2**20:.2f} MiB.
Tamaño final: {total/2**20:.2f} MiB.
Reducción neta: {(before['total_bytes']-total)/2**20:.2f} MiB.
Archivos retirados, incluidos temporales de esta revisión: {sum(q['file_count'] for q in plan)}.

Se retiraron seis carpetas de compilación, dos carpetas de preparación
duplicadas, el ZIP histórico sustituido de la Observación 5, el registro
temporal de TeX, la antigua fuente alias y los temporales de revisión visual.

Se comprobaron {len(before['protected'])} archivos científicos y técnicos:
{retained} permanecen intactos en sus rutas y {len(duplicates)} eran copias de
preparación idénticas a archivos conservados. Las dos versiones históricas
únicas de scripts gráficos se preservaron sin modificar. Las auditorías
útiles están en auditorias_previas/ y los registros de compilación, en
compilacion/. Los documentos vigentes permanecen en la raíz del proyecto.

Los MAT de resultados originales se conservan porque respaldan las tablas
y la trazabilidad científica. No se borraron CSV originales, resultados
únicos, controladores, firmware, modelos ni figuras del artículo.

Las rutas exactas retiradas y sus tamaños están en limpieza_plan_verificado.json.
La equivalencia de las copias retiradas consta en duplicados_retirados_verificados.json.
Los PDF finales y sus huellas están en VERIFICACION_FINAL.json.
'''
(H/'LIMPIEZA_FINAL.txt').write_text(clean_summary,encoding='utf-8')
print(json.dumps({'protected_content_preserved':True,'retained_paths':retained,
                  'duplicate_staging_files_removed':len(duplicates),
                  'before_MiB':round(before['total_bytes']/2**20,2),
                  'after_MiB':round(total/2**20,2),
                  'net_reduction_MiB':round((before['total_bytes']-total)/2**20,2),
                  'source_zip_files':len(names),'source_zip_bytes':archive.stat().st_size},ensure_ascii=False))
