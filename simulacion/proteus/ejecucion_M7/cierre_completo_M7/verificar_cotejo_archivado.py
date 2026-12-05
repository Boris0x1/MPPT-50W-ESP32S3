"""Revalida huellas de un cotejo realmente ejecutado; no inventa otra ejecución."""
from pathlib import Path
from hashlib import sha256
import json
H=Path(__file__).resolve().parent;R=H.parents[3]
sha=lambda p:sha256(p.read_bytes()).hexdigest()
def verificar():
    p=H/'cotejo_micropython_vs_c.json';q=json.loads(p.read_text(encoding='utf-8'))
    assert q['correcta'] and len(q['controladores'])==3
    assert all(c['entradas']==20008 and c['discrepancias']==0 for c in q['controladores'])
    assert q['sha256_modulo']==sha(H/'firmware_micropython/mppt_nucleo_c_equivalente.py')
    assert q['sha256_script']==sha(H/'cotejar_micropython_vs_c.py')
    for mapping in [q['fuentes_sha256'],q['integridad']['antes'],q['integridad']['despues']]:
        for path,digest in mapping.items():assert sha(R/path)==digest,path
    assert not q['integridad']['alterados']
    return dict(modo='REVALIDACION_CRIPTOGRAFICA_DE_COTEJO_EJECUTADO',cotejo_SHA256=sha(p),
        correcta=True,nota='Confirma el informe y sus entradas/código; no declara una compilación o ejecución C nueva en esta revalidación.')
if __name__=='__main__':print(json.dumps(verificar(),ensure_ascii=False,indent=2))
