"""Final closure after development; draw R9 once and never redraw."""
from pathlib import Path
import json,hashlib,secrets,random,datetime
P=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
selection=json.loads((P/'seleccion_congelada.json').read_text(encoding='utf-8'))
codes={'Meng_ext':sha(P/'mppt_extendido_50w.m'),'Combinacion_ext':sha(P/'mppt_combinacion_mejorada_50w.m')}
assert codes['Meng_ext']==selection['codigo_sha256']
closure=P/'cierre_definitivo.json'
payload={'codigo_sha256':codes,'ganancias':selection['seleccion'],
    'seleccion_sha256':sha(P/'seleccion_congelada.json'),
    'fecha_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'alcance':'Los diez perfiles son desarrollo de C final. El retorno 0.10 en ambas direcciones empeoro X3 y se preserva como candidato descartado. R9 se evalua sin cambiar codigo ni ganancias.',
    'planes_anteriores':'H8 y R8 se generaron durante versiones anteriores y no llegaron a ejecutarse. No constituyen evidencia ni se selecciono por sus resultados.'}
if closure.exists():
    old=json.loads(closure.read_text(encoding='utf-8'))
    assert old['codigo_sha256']==codes and old['ganancias']==selection['seleccion']
else:put(closure,payload)
dest=P/'perfil_reservado_R9.json'
if dest.exists():
    assert json.loads(dest.read_text(encoding='utf-8'))['cierre_sha256']==sha(closure)
    print('R9 existente conservado; no se repite el sorteo.')
else:
    seed=secrets.randbits(64);rng=random.Random(seed);uniform=rng.choice([500,700,900])
    patterns=[[uniform]*3]+[[rng.randrange(200,1001,50) for _ in range(3)] for _ in range(3)]
    times=[0,1.3,3.7,6.9,8]
    put(dest,{'nombre':'R9','duracion_s':8,'eventos_s':times,'G':[[t]+g for t,g in zip(times,patterns+[patterns[-1]])],
        'R':[[0,20],[8,20]],'semilla':seed,'cierre_sha256':sha(closure),
        'fecha_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'regla':'Una condicion inicial uniforme sorteada entre 500/700/900 y tres patrones independientes de tres grupos de 200 a 1000 W/m2 en pasos de 50. Un solo perfil, sin seleccion por resultados.',
        'alcance':'Un perfil posterior al cierre definitivo; no demuestra superioridad universal.'})
    print('Cierre definitivo y R9 guardados antes de su evaluacion.')
