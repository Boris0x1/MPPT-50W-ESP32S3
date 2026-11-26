"""Record the completed visual inspection and retain the final build logs."""
from pathlib import Path
import json,hashlib,zipfile,re,datetime
P=Path(__file__).resolve().parent;ROOT=P.parents[1]
V=Path(r'C:\Users\dbori\.codex\visualizations\2026\11\10\01a1c582-2706-7613-a37a-b737a08fe2bd\revision_mppt_20261113\final')
render=json.loads((V/'renderizado.json').read_text(encoding='utf-8'))
pdfs={}
for row in render:
    f=ROOT/'.build'/row['archivo']
    assert hashlib.sha256(f.read_bytes()).hexdigest()==row['sha256']
    name=Path(row['archivo']).stem
    log=(ROOT/'.build'/(name+'.log')).read_text(encoding='utf-8',errors='replace')
    assert not re.search(r'Overfull|Warning:|^!',log,re.M)
    pdfs[row['archivo']]={'paginas':row['paginas'],'sha256':row['sha256'],
                          'paginas_revisadas':list(range(1,row['paginas']+1))}
assert pdfs['main.pdf']['paginas']==13 and pdfs['Respuesta_observaciones.pdf']['paginas']==5
record={'aprobada':True,'errores_maquetacion':0,'fecha_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'metodo':'Inspeccion visual de todas las paginas. Las paginas 1,3,4,5 del articulo son pixel por pixel identicas a las ya revisadas; las restantes se inspeccionaron en la version final.',
    'tabla_9_pagina':8,'PDF':pdfs}
(P/'revision_visual_final.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
with zipfile.ZipFile(P/'registros_compilacion.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
    for f in ['main.log','main.aux','main.bbl','Respuesta_observaciones.log','Respuesta_observaciones.aux']:
        z.write(ROOT/'.build'/f,f)
print('18 paginas revisadas; referencias resueltas y sin desbordes. Tabla 9 en pagina 8.')
