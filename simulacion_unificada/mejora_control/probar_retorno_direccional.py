"""Preserve the failed all-direction candidate; test one physical rule."""
from pathlib import Path
import json,hashlib,datetime
P=Path(__file__).resolve().parent
source=P/'mppt_combinacion_mejorada_50w.m'
assert 'if cfg(1)==0 && ~testPeak,returnSlew=.100;end' in source.read_text(encoding='utf-8')
for old,new in [('mppt_combinacion_mejorada_50w.m','retorno_010_todas_direcciones.txt'),
                ('retorno_completo.json','retorno_010_completo.json'),
                ('retorno_ablacion.json','retorno_010_ablacion_incompleta.json'),
                ('protocolo_retorno.json','protocolo_retorno_010.json')]:
    if (P/old).is_file() and not (P/new).exists():(P/new).write_bytes((P/old).read_bytes())
s=source.read_text(encoding='utf-8').replace('if cfg(1)==0 && ~testPeak,returnSlew=.100;end',
    'if cfg(1)==0 && ~testPeak && targetD>d,returnSlew=.100;end')
source.write_text(s,encoding='utf-8')
meta=json.loads((P/'protocolo_retorno.json').read_text(encoding='utf-8'))
meta.update({'codigo_Combinacion_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
    'revision_fecha_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'cambio':'Retorno direccional: solo al subir duty hacia un punto previamente medido se admite 0.10; al bajar duty se conserva 0.03. Sin identificar perfiles, irradiancia ni carga.',
    'motivo':'Retorno 0.10 en ambas direcciones mejoro X5 pero redujo X3 a 85.15992437%; se descarta como mejora global. La regla direccional se prueba sin nueva ganancia.',
    'estado':'Prototipo de desarrollo; R8 no ejecutado y no se presenta como validacion independiente de esta revision.'})
(P/'protocolo_retorno.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
runner=P/'ejecutar_retorno.m'
s=runner.read_text(encoding='utf-8').replace("elseif strcmp(stage,'completo')", "elseif strcmp(stage,'piloto_par')\n    jobs=job('X3_lobulo_remoto','Completo',1,1,1,0);\n    jobs=append(jobs,job('X5_lobulos_secundarios','Completo',1,1,1,0));\nelseif strcmp(stage,'completo')")
runner.write_text(s,encoding='utf-8')
print(meta['codigo_Combinacion_sha256'])
