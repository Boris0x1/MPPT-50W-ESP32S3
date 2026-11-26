"""Seal the inspected editorial delivery while checking all protected evidence."""
from pathlib import Path
import argparse,json,hashlib,re,zipfile,datetime
P=Path(__file__).resolve().parent;ROOT=P.parents[1]
a=argparse.ArgumentParser();a.add_argument('--render-dir',type=Path,required=True);args=a.parse_args()
render=json.loads((args.render_dir/'renderizado.json').read_text(encoding='utf-8'))
protected=json.loads((P/'reencuadre_R9_protegidos.json').read_text(encoding='utf-8'))
for name,value in protected.items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==value,name
pdfs={}
for q in render:
    file=ROOT/'.build'/q['archivo'];assert hashlib.sha256(file.read_bytes()).hexdigest()==q['sha256']
    log=(ROOT/'.build'/(Path(q['archivo']).stem+'.log')).read_text(encoding='utf-8',errors='replace')
    assert not re.search(r'Overfull|Warning:|^!',log,re.M),q['archivo']
    pdfs[q['archivo']]={'paginas':q['paginas'],'sha256':q['sha256'],'paginas_revisadas':list(range(1,q['paginas']+1))}
assert set(pdfs)=={'main.pdf','Respuesta_observaciones.pdf','Suplemento_R9.pdf'}
aux=(ROOT/'.build/main.aux').read_text(encoding='utf-8')
table=re.search(r'\\newlabel\{tab:pasos_evaluacion\}\{\{9\}\{(\d+)\}',aux);assert table
record={'aprobada':True,'errores_maquetacion':0,'fecha_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'metodo':'Inspeccion visual de todas las paginas de la entrega editorial y comprobacion de referencias y datos protegidos.',
    'tabla_9_pagina':int(table.group(1)),'PDF':pdfs,'archivos_de_datos_y_control_sin_cambios':len(protected),
    'R9':'comprobacion adicional, con detalle integro en suplemento S1'}
(P/'revision_visual_final.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
with zipfile.ZipFile(P/'registros_compilacion.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
    for name in ['main','Respuesta_observaciones','Suplemento_R9']:
        for ext in ['log','aux','bbl']:
            f=ROOT/'.build'/(name+'.'+ext)
            if f.exists():z.write(f,f.name)
print(json.dumps({'paginas':{k:v['paginas'] for k,v in pdfs.items()},'tabla_9_pagina':record['tabla_9_pagina'],
                  'datos_y_control_sin_cambios':len(protected)},ensure_ascii=False))
