"""Freeze both sources and generate exactly one post-closure R8 profile."""
from pathlib import Path
import json, hashlib, secrets, random, datetime

P = Path(__file__).resolve().parent
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p, v): p.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding='utf-8')
gains = json.loads((P / 'seleccion_congelada.json').read_text(encoding='utf-8'))
codes = {'Meng_ext': digest(P / 'mppt_extendido_50w.m'),
         'Combinacion_ext': digest(P / 'mppt_combinacion_mejorada_50w.m')}
assert codes['Meng_ext'] == gains['codigo_sha256']
closed = P / 'cierre_final.json'
payload = {'codigo_sha256': codes, 'ganancias': gains['seleccion'],
           'seleccion_sha256': digest(P / 'seleccion_congelada.json'),
           'nota': 'C final se desarrollo tras observar X5; los diez perfiles son desarrollo. R8 no se usara para reajustar.',
           'fecha_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
if closed.exists():
    prior = json.loads(closed.read_text(encoding='utf-8'))
    assert prior['codigo_sha256'] == codes and prior['ganancias'] == payload['ganancias']
else:
    put(closed, payload)
dest = P / 'perfil_reservado_final.json'
if dest.exists():
    assert json.loads(dest.read_text(encoding='utf-8'))['cierre_sha256'] == digest(closed)
    print('R8 existente conservado sin sortearlo de nuevo.')
else:
    seed = secrets.randbits(64)
    rng = random.Random(seed)
    uniform = rng.choice([500, 700, 900])
    patterns = [[uniform]*3] + [[rng.randrange(200,1001,50) for _ in range(3)] for _ in range(3)]
    times = [0, 1.3, 3.7, 6.9, 8]
    put(dest, {'nombre':'R8', 'duracion_s':8, 'eventos_s':times,
               'G':[[t]+g for t,g in zip(times,patterns+[patterns[-1]])],
               'R':[[0,20],[8,20]], 'semilla':seed, 'cierre_sha256':digest(closed),
               'fecha_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
               'regla':'Un inicio uniforme sorteado entre 500/700/900 y tres patrones de tres grupos independientes de 200 a 1000 W/m2 en pasos de 50. Un solo sorteo, sin seleccion por resultados.',
               'alcance':'Un perfil nuevo tras el cierre. No demuestra superioridad universal.'})
    print('Cierre final y unico R8 guardados antes de simular.')
