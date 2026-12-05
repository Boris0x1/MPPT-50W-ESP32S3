"""Copia evidencias base sin alterarlas y empaqueta los nuevos firmwares.

El archivo del proyecto conserva el nombre de binario relativo usado por F27.
Se verifica por lectura LittleFS cada archivo fuente contenido en la imagen.
"""
from pathlib import Path
from hashlib import sha256
from struct import unpack_from
import json,shutil
from littlefs import LittleFS,UserContext

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'ir2101_corregido'
NAMES=[('P1_po_corregido_STC','PO',10,5,1),('P2_adaptive_meng_local_STC','AM',10,5,1),
 ('P3_adaptive_meng_probing_completo_STC','AMP',1,0,10),('P4_escalon_carga_20_30_20','AMP',1,0,10),
 ('P5_actualizacion_2ms','AMP',1,0,10),('P6_sombreado_parcial_PSC','AMP',1,0,10)]
def build(image,files):
 for pos in range(0x8000,0x9000,32):
  magic,kind,subtype,offset,size,label,_=unpack_from('<HBBII16sI',image,pos)
  if magic!=0x50aa:raise ValueError('No hay partición vfs')
  if kind==1 and subtype==0x83 and label.rstrip(b'\0')==b'vfs':break
 config=dict(block_size=4096,block_count=size//4096,read_size=16,prog_size=16,cache_size=256,lookahead_size=32)
 context=UserContext(buffer=bytearray(b'\xff'*size));fs=LittleFS(context=context,mount=False,**config);fs.format();fs.mount()
 for name,data in files.items():
  with fs.open(name,'wb') as f:f.write(data)
 fs.unmount()
 check=LittleFS(context=UserContext(buffer=bytearray(context.buffer)),**config)
 for name,data in files.items():
  with check.open(name,'rb') as f:assert f.read()==data,name
 check.unmount()
 return image[:offset]+context.buffer+image[offset+size:]
def main():
 report=json.loads((HERE/'cotejo_micropython_vs_c.json').read_text(encoding='utf-8'))
 assert report['correcta'] and all(q['entradas']==20008 and q['discrepancias']==0 for q in report['controladores'])
 template=(HERE/'firmware_micropython/main_plantilla.py').read_text(encoding='utf-8')
 module=(HERE/'firmware_micropython/mppt_nucleo_c_equivalente.py').read_bytes()
 image=(BASE/'ESP32_mppt_po_promediado.merged.bin').read_bytes();manifest=[]
 for name,algo,hold,discard,report_every in NAMES:
  dest=HERE/name;dest.mkdir(exist_ok=True)
  if (dest/'esp32model_ESP1.log').exists():
   previous=json.loads((HERE/'preparacion_pruebas.json').read_text(encoding='utf-8'))
   record=next(x for x in previous if x['prueba']==name)
   assert sha256((dest/'ESP32_mppt_po_promediado.merged.bin').read_bytes()).hexdigest()==record['sha256_binario']
   manifest.append(record)
   continue
  project=HERE.parent/'pruebas_focalizadas_M7b/escalon_carga/Boost_Escalon_20_30.pdsprj' if name.startswith('P4') else BASE/'Boost_ESP32_DevKitC.pdsprj'
  for src in [project,BASE/'ZY50M2C-36.lib',BASE/'PANEL_ZY50M2C.LIB']:
   target=dest/(('Boost_M7_P3.pdsprj' if name.startswith('P3') else 'Boost_'+name+'.pdsprj') if src.suffix=='.pdsprj' else src.name)
   # P4/P6 incluyen modificaciones deliberadas; nunca reemplazarlas por base.
   if not target.exists():shutil.copyfile(src,target)
  main=template.replace("RUN_CASE = 'P1'","RUN_CASE = '"+name.split('_')[0]+"'").replace("ALGORITHM = 'PO'","ALGORITHM = '"+algo+"'")
  main=main.replace('HOLD_SAMPLES = 10','HOLD_SAMPLES = '+str(hold)).replace('DISCARD_SAMPLES = 5','DISCARD_SAMPLES = '+str(discard)).replace('REPORT_EVERY = 1','REPORT_EVERY = '+str(report_every))
  files={'main.py':main.encode(),'mppt_nucleo_c_equivalente.py':module}
  for filename,data in files.items():(dest/filename).write_bytes(data)
  binary=build(image,files);(dest/'ESP32_mppt_po_promediado.merged.bin').write_bytes(binary)
  manifest.append(dict(prueba=name,algoritmo=algo,periodo_adquisicion_us=2000,lecturas_por_actualizacion=hold,lecturas_promediadas=hold-discard,
   proyecto='Boost_M7_P3.pdsprj' if name.startswith('P3') else 'Boost_'+name+'.pdsprj',fuentes_binario={n:sha256(b).hexdigest() for n,b in files.items()},sha256_binario=sha256(binary).hexdigest()))
 (HERE/'preparacion_pruebas.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print('Preparadas',len(manifest),'carpetas; ninguna ejecutada por este script.')
if __name__=='__main__':main()
