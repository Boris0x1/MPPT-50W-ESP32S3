"""Generate one long profile once, after gain selection, without redrawing."""
from pathlib import Path
import json, hashlib, secrets, random, datetime

HERE = Path(__file__).resolve().parent
selection = HERE / 'seleccion_congelada.json'
assert selection.is_file(), 'Finish parameter selection first.'
frozen = json.loads(selection.read_text(encoding='utf-8'))
assert frozen['codigo_sha256'] == hashlib.sha256((HERE / 'mppt_extendido_50w.m').read_bytes()).hexdigest()
dest = HERE / 'perfil_reservado.json'
selection_hash = hashlib.sha256(selection.read_bytes()).hexdigest()
if dest.exists():
    previous = json.loads(dest.read_text(encoding='utf-8'))
    assert previous['seleccion_sha256'] == selection_hash
    print('Existing reserved profile retained. No redraw.')
else:
    seed = secrets.randbits(64)
    rng = random.Random(seed)
    uniform = rng.choice([500, 700, 900])
    patterns = [[uniform] * 3] + [[rng.randrange(200, 1001, 50) for _ in range(3)] for _ in range(3)]
    times = [0, 1.3, 3.7, 6.9, 8.0]
    payload = {'nombre': 'H8', 'duracion_s': 8.0, 'eventos_s': [0, 1.3, 3.7, 6.9, 8.0],
               'G': [[time] + pattern for time, pattern in zip(times, patterns + [patterns[-1]])],
               'R': [[0, 20], [8, 20]], 'semilla': seed,
               'seleccion_sha256': selection_hash, 'codigo_sha256': frozen['codigo_sha256'],
               'fecha_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
               'regla_generacion': 'Inicio uniforme de 500,700 o 900; tres patrones independientes de tres grupos, cada G uniforme discreta de 200 a 1000 en pasos de 50. Perfil unico, generado una vez y sin seleccion por resultado.',
               'objetivo': 'Comprobar un horizonte mayor que la auditoria nominal de 6 s y contrastar energia y coste de exploracion despues del cierre.'}
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(payload, ensure_ascii=False))
