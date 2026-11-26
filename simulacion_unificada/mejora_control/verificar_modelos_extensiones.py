"""Inspect the saved SLX physical parameters and exact controller scripts."""
from pathlib import Path
import hashlib, json, zipfile, xml.etree.ElementTree as ET
P=Path(__file__).resolve().parent
baseline=json.loads((P.parent/'revision_docente/referencia_componentes.json').read_text(encoding='utf-8'))
closed=json.loads((P/'cierre_definitivo.json').read_text(encoding='utf-8'))
report={'correcta':True,'modelos':[]}
for model,source,control in [('MPPT_50W_Extendido.slx','mppt_extendido_50w.m','Meng_ext'),
                             ('MPPT_50W_Combinacion_Mejorada.slx','mppt_combinacion_mejorada_50w.m','Combinacion_ext')]:
    components={};scripts=[]
    with zipfile.ZipFile(P/model) as z:
        for name in z.namelist():
            if not name.endswith('.xml'):continue
            if not name.startswith(('simulink/systems/','simulink/stateflow/')):continue
            tree=ET.fromstring(z.read(name))
            if name.startswith('simulink/systems/'):
                for block in tree.iter('Block'):
                    pars={p.get('Name'):p.text for p in block.iter('P')}
                    kind=pars.get('SourceType','').lower()
                    if any(k in kind for k in ['pv array','mosfet','diode','series rlc','parallel rlc']):
                        components[block.get('SID')]=[block.get('Name'),pars]
            for prop in tree.iter('P'):
                if prop.get('Name')=='script' and prop.text:scripts.append(prop.text)
    assert components==baseline['componentes'] and len(components)==11,model
    code=(P/source).read_text(encoding='utf-8')
    assert hashlib.sha256((P/source).read_bytes()).hexdigest()==closed['codigo_sha256'][control]
    assert any(s.replace('\r\n','\n')==code.replace('\r\n','\n') for s in scripts), f'Missing exact script in {model}'
    report['modelos'].append({'modelo':model,'sha256':hashlib.sha256((P/model).read_bytes()).hexdigest(),
                             'controlador_sha256':closed['codigo_sha256'][control],
                             'componentes_identicos':11,'codigo_embebido_identico':True})
(P/'verificacion_modelos.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('Dos modelos: 11 componentes fisicos identicos y codigo exacto verificado.')
