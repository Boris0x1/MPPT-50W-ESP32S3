"""Keep failed trials and simplify the candidate to faster incumbent return."""
from pathlib import Path
import hashlib, json, datetime

p = Path(__file__).resolve().parent
codefile = p / 'mppt_combinacion_mejorada_50w.m'
(p / 'retorno_005_confirmacion_pico.txt').write_bytes(codefile.read_bytes())
source = (p / 'retorno_005_sin_confirmacion_pico.txt').read_text(encoding='utf-8')
assert 'if cfg(1)==0 && ~testPeak,returnSlew=.050;end' in source
source = source.replace('if cfg(1)==0 && ~testPeak,returnSlew=.050;end',
                        'if cfg(1)==0 && ~testPeak,returnSlew=.100;end')
codefile.write_text(source, encoding='utf-8')
meta = json.loads((p / 'protocolo_retorno.json').read_text(encoding='utf-8'))
meta['codigo_Combinacion_sha256'] = hashlib.sha256(codefile.read_bytes()).hexdigest()
meta['revision_fecha_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
meta['cambio'] = 'Retorno de duty hasta 0.10 por llamada solo al volver a una referencia ya medida. Aproximacion a candidato nuevo se mantiene en 0.03; resto de reglas, ganancias y planta iguales a V1.'
meta['regla_ablacion'] = 'cfg(1)=1 restaura el retorno original y reproduce V1.'
meta['confirmacion_pico'] = 'Prototipo descartado: no cambio el resultado X5 respecto a retorno 0.05. Fuente y traza conservadas.'
(p / 'protocolo_retorno.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
runner = p / 'ejecutar_retorno.m'
s = runner.read_text(encoding='utf-8')
s = s.replace("['poda_' stage '.json']", "['retorno_' stage '.json']")
runner.write_text(s, encoding='utf-8')
print(meta['codigo_Combinacion_sha256'])
