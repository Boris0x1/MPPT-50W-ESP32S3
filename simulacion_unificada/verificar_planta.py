"""Check physical components against a portable, previously audited snapshot."""
from pathlib import Path
import hashlib
import json
import zipfile
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parent
reference_file = root / 'revision_docente' / 'referencia_componentes.json'
reference = json.loads(reference_file.read_text(encoding='utf-8'))
target = root / 'MPPT_50W_Unificado.slx'

def physical(path):
    result = {}
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.startswith('simulink/systems/') or not name.endswith('.xml'):
                continue
            tree = ET.fromstring(archive.read(name))
            for block in tree.iter('Block'):
                params = {p.get('Name'): p.text for p in block.iter('P')}
                kind = params.get('SourceType', '').lower()
                if any(k in kind for k in ['pv array', 'mosfet', 'diode', 'series rlc', 'parallel rlc']):
                    result[block.get('SID')] = [block.get('Name'), params]
    return result

components = physical(target)
assert components == reference['componentes'], 'Changed physical component configuration.'
assert len(components) == 11
assert sum('pv array' in p[1].get('SourceType', '').lower() for p in components.values()) == 3
assert hashlib.sha256(target.read_bytes()).hexdigest() == reference['modelo_sha256']
report = {'componentes_fisicos_identicos': True, 'numero_componentes': len(components),
          'componentes': components, 'referencia_portable': 'revision_docente/referencia_componentes.json',
          'referencia_sha256': hashlib.sha256(reference_file.read_bytes()).hexdigest(),
          'fuente_historica': reference['fuente_historica'], 'modelo': target.name,
          'alcance': 'Comparacion con la instantanea previamente auditada; no requiere acceso al SLX historico externo.'}
(root / 'verificacion_planta.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('Verified 11 physical components and original model SHA-256 against the portable snapshot.')
