"""Verify the current in-package sources. No calculation, calibration or source edits."""
from pathlib import Path
import csv, hashlib, json

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def verificar_fuentes(base):
    base=Path(base).resolve();project=base.parents[1]
    sources=json.loads((base/'fuentes.json').read_text(encoding='utf-8'))
    for q in sources:
        primary=(base/q['copia']).resolve();mirror=(base/q['fuente']).resolve()
        assert primary.is_relative_to(project) and mirror.is_relative_to(project)
        assert primary.is_file() and mirror.is_file()
        assert sha(primary)==q['sha256'] and sha(mirror)==q['sha256'],q['copia']
    return sources

def verificar_copias_distribuidas(project,primary_files):
    project=Path(project).resolve();checked=[]
    for primary in primary_files:
        mirror=project/'datos'/primary.name
        if not mirror.is_file():continue  # No second copy is claimed for other historical inputs.
        if primary.name=='5_Registros_Contrastacion_Fluke87V_vs_INA226.csv':
            def rows(p):
                with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
            a=rows(primary);b=rows(mirror)
            aliases={'Diferencia_V':'Error_Absoluto_V','Diferencia_I_A':'Error_Absoluto_I_A'}
            normalized=[{aliases.get(k,k):v for k,v in q.items()} for q in b]
            assert a==normalized,'The Fluke export differs beyond the documented header aliases'
        else:assert sha(primary)==sha(mirror),primary.name
        checked.append(primary.name)
    return checked
