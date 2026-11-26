"""Check the saved SLX, rather than relying only on an in-memory simulation."""
from pathlib import Path
import hashlib
import json
import zipfile
import xml.etree.ElementTree as E

root = Path(__file__).resolve().parent
plan = json.loads((root/'manifiesto_final.json').read_text(encoding='utf-8'))
path = root/'MPPT_50W_Unificado.slx'
with zipfile.ZipFile(path) as z:
    scripts = []
    for name in z.namelist():
        if not name.endswith('.xml'): continue
        tree = E.fromstring(z.read(name))
        for node in tree.iter('P'):
            if node.get('Name') == 'script' and 'function [D,step,holdFlag,diag]=mppt_unificado_50w' in (node.text or ''):
                scripts.append(node.text)
    assert len(scripts) == 1, 'No se localizó un único controlador guardado.'
    assert scripts[0].replace('\r','').strip() == plan['codigo_controlador'].strip(), 'El SLX contiene otro controlador.'
    parent = E.fromstring(z.read('simulink/systems/system_250.xml'))
    blocks = {b.get('SID'): b for b in parent.findall('Block')}
    names = {sid: b.get('Name') for sid,b in blocks.items()}
    cfg = next(b for b in blocks.values() if b.get('Name') == 'Configuracion')
    assert cfg.get('BlockType') == 'FromWorkspace'
    assert next(p.text for p in cfg.findall('P') if p.get('Name') == 'VariableName') == 'cfg_profile'
    connections = {}
    for line in parent.findall('Line'):
        src = next((p.text for p in line.findall('P') if p.get('Name') == 'Src'),None)
        for dest in line.iter('P'):
            if dest.get('Name') != 'Dst': continue
            sid,port = dest.text.split('#')
            if names.get(sid) == 'MPPT':
                srcsid,srcport = src.split('#')
                connections[port] = [names[srcsid],srcport]
    assert connections == {'in:1':['PV_y_Boost','out:2'], 'in:2':['PV_y_Boost','out:3'],
                           'in:3':['Tiempo','out:1'], 'in:4':['Configuracion','out:1'],
                           'in:5':['Algoritmo','out:1']}, connections
    plant = next(b for b in blocks.values() if b.get('Name')=='PV_y_Boost')
    sub = E.fromstring(z.read('simulink/systems/'+plant.find('System').get('Ref')+'.xml'))
    pwm = next(b for b in sub.findall('Block') if b.get('Name')=='PWM_75kHz')
    assert pwm is not None
    for name,index in [('Seleccion_2','2'),('Seleccion_3','3')]:
        block = next(b for b in sub.findall('Block') if b.get('Name')==name)
        assert next(p.text for p in block.findall('P') if p.get('Name')=='Indices') == index

report={'controlador_guardado_igual_al_manifiesto':True, 'configuracion_portable':True,
        'entradas_del_controlador':connections, 'rotulo_PWM_75kHz':True,
        'modelo_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
(root/'verificacion_modelo_final.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(report,indent=2,ensure_ascii=False))
