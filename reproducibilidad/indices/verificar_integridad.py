"""Verify the downloaded repository without modifying research records."""
from pathlib import Path
import csv,hashlib,sys
root=Path(__file__).resolve().parents[2]
manifest=Path(__file__).with_name('Inventario_SHA256.csv')
fail=[];total=0
with manifest.open(encoding='utf-8-sig',newline='') as f:
    for row in csv.DictReader(f):
        total+=1;p=root/row['Ruta_relativa_repositorio']
        if not p.is_file():fail.append(('MISSING',row['Ruta_relativa_repositorio']));continue
        h=hashlib.sha256()
        with p.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
        digest=h.hexdigest()
        if digest!=row['SHA256'] or p.stat().st_size!=int(row['Bytes']):fail.append(('MISMATCH',row['Ruta_relativa_repositorio']))
print(f'{total-len(fail)}/{total} archivos correctos')
for status,name in fail:print(status,name)
sys.exit(bool(fail))
