"""Check file identities and state/function/line locators; no target-board build."""
from pathlib import Path
import csv,json,hashlib,re
H=Path(__file__).resolve().parent;R=H.parent
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
manifest=json.loads((R/'reproducibilidad/configuracion/FIRMWARE_SHA256.json').read_text(encoding='utf-8'))
files=[]
for name,digest in manifest['files'].items():
    p=R/'firmware'/name
    assert p.is_file() and sha(p)==digest,name
    files.append({'archivo':p.relative_to(R).as_posix(),'sha256':digest})
checks=[]
for name,fields in [('Correspondencia_estados_firmware.csv',[('matlab_source','matlab_line_start','matlab_line_end','matlab_function'),('c_source','c_line_start','c_line_end','c_function')]),('Correspondencia_diagramas_codigo.csv',[('source','line_start','line_end','function')])]:
    with (R/'docs/diagramas'/name).open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    for i,q in enumerate(rows,1):
        for pathkey,startkey,endkey,functionkey in fields:
            if not q.get(pathkey):continue
            p=R/q[pathkey];assert p.is_file(),q[pathkey]
            text=p.read_text(encoding='utf-8');lines=text.splitlines()
            start,end=int(q[startkey]),int(q[endkey]);assert 1<=start<=end<=len(lines),(name,i,start,end,len(lines))
            function=q.get(functionkey,'')
            # The tables may denote an enclosing function; check the identifier
            # in the source without claiming a formal proof of each transition.
            assert not function or function in text,(name,i,function)
            checks.append({'tabla':name,'fila':i,'archivo':q[pathkey],'linea_inicial':start,'linea_final':end,'funcion':function,'sha256':sha(p),'archivo_y_localizador_validos':True})
with (H/'correspondencias_comprobadas.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(checks[0]));w.writeheader();w.writerows(checks)
old=json.loads((R/'reproducibilidad/evidencias/prueba_paquete_firmware.json').read_text(encoding='utf-8'))
assert old['passed'] and old['rows']==434098 and old['target_build_performed'] is False
report={'fecha_revision':'2026-11-19','firmware_files_matching_frozen_manifest':len(files),'locator_checks':len(checks),'files':files,'archived_logic_test':{'passed':old['passed'],'rows':old['rows'],'compiler':old['compiler'],'scope':old['scope']},'new_target_build_performed':False,'new_logic_replay_performed':False,'physical_measurements_generated':0,'scope':'File identity, function identifier and line-range checks; archived replay results kept distinct from a new replay or ESP-IDF target build.'}
(H/'verificacion_correspondencias_firmware.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='files'},ensure_ascii=False,indent=2))
