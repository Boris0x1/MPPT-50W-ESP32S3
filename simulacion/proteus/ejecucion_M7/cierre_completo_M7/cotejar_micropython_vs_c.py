"""Cotejo de tres controladores con 20 008 entradas F03 por controlador.

Solo entradas existentes. No genera una planta ni nuevas mediciones.
Compila el C sin cambios en un directorio temporal; compara nueve salidas,
fase interna, status y memoria persistente completa en cada actualización.
"""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import ctypes,csv,importlib.util,json,math,os,re,shutil,subprocess,sys,tempfile,time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FW=ROOT/'firmware/MPPT_ESP32-S3_7_algoritmos'
K=FW/'components/mppt'
MODULE=HERE/'firmware_micropython/mppt_nucleo_c_equivalente.py'
TRACE=ROOT/'validacion_experimental/campana_175_revision/datos/3_Trazas_X1_X3_5002_Muestras.csv'
sha=lambda p:sha256(p.read_bytes()).hexdigest()

def main():
 spec=importlib.util.spec_from_file_location('pure_mppt',MODULE);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 fields=re.findall(r'\b(double|boolean_T)\s+(\w+)(?:\[(\d+)\])?;',re.search(r'typedef struct \{(.*?)\} mppt_referencePersistentData;', (K/'generated/mppt_reference_types.h').read_text(),re.S)[1])
 fields=[(typ,name,int(size) if size else 1) for typ,name,size in fields]
 memory_names=[name if size==1 else name+'['+str(i)+']' for typ,name,size in fields for i in range(size)]
 classes=[mod.POController,mod.AdaptiveMengController,mod.AdaptiveMengProbingController]
 sources=[*sorted((K/'generated').glob('*.c')),*sorted((K/'src').glob('*.c')),FW/'main/mppt_control.c',FW/'main/quiet_window.c']
 metadata=json.loads((HERE/'procedencia_portado.json').read_text(encoding='utf-8'))
 for p,h in metadata['fuentes_SHA256'].items():assert sha(ROOT/p)==h,p
 for p,h in json.loads((ROOT/'reproducibilidad/configuracion/FIRMWARE_SHA256.json').read_text())['files'].items():assert sha(ROOT/'firmware'/p)==h,p
 before={p.relative_to(ROOT).as_posix():sha(p) for p in sources}
 before[TRACE.relative_to(ROOT).as_posix()]=sha(TRACE)
 with TRACE.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
 channels=[('V_PO_004_V','I_PO_A'),('V_MengVI_Plus_V','I_MengPlus_A'),('V_Comb_Plus_V','I_Comb_A'),('V_Comb_Plus_SinSondeo_V','I_SinSondeo_A')]
 cases=[];overall=[]
 cc=shutil.which('gcc');assert cc,'GCC debe estar disponible en PATH'
 build_root=ROOT/'.build_M7_reference';build_root.mkdir(exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='mppt_exact_',dir=build_root,ignore_cleanup_errors=True) as td:
  work=Path(td);wrapper=work/'wrapper.c'
  contents='#include "'+(ROOT/'reproducibilidad/pruebas/host_wrapper.c').as_posix()+'"\nvoid review_memory(int kind,double *out){\n'
  index=0
  for typ,name,size in fields:
   for j in range(size):
    contents+=f'out[{index}]=(double)states[kind].memory.{name}'+(f'[{j}]' if size!=1 else '')+';\n';index+=1
  wrapper.write_text(contents+'}\n',encoding='utf-8')
  libpath=work/('exact.dll' if os.name=='nt' else 'exact.so')
  command=[cc,'-shared','-std=c11','-O2','-fno-fast-math','-ffp-contract=off','-I'+str(K/'include'),'-I'+str(K/'generated'),'-I'+str(FW/'main'),*[str(p) for p in sources],str(wrapper),'-Wl,--wrap=quietWindow','-lm','-o',str(libpath)]
  if os.name!='nt':command.insert(2,'-fPIC')
  if os.name=='nt':
   from referencia_c_proceso import compile_reference
   lib=compile_reference(work,ROOT,sources,cc)
  else:
   build=subprocess.run(command,capture_output=True,text=True)
   if build.returncode:raise RuntimeError(build.stderr)
   lib=ctypes.CDLL(str(libpath))
  lib.review_reset.argtypes=[ctypes.c_int]
  lib.review_step.argtypes=[ctypes.c_int,ctypes.c_double,ctypes.c_double,ctypes.c_double,ctypes.POINTER(ctypes.c_double)]
  for name in ['review_status','review_internal_phase']:
   getattr(lib,name).argtypes=[ctypes.c_int];getattr(lib,name).restype=ctypes.c_int
  lib.review_memory.argtypes=[ctypes.c_int,ctypes.POINTER(ctypes.c_double)]
  out=(ctypes.c_double*9)();mem=(ctypes.c_double*len(memory_names))()
  for kind,cls in enumerate(classes):
   aggregate=dict(controlador=cls.__name__,entradas=0,discrepancias=0,max_error_salida=0.,max_error_memoria=0.,estados_C={},banderas_C={},primeras_discrepancias=[])
   counts=Counter();flags=Counter()
   for profile in ['X1','X3']:
    z=[q for q in rows if q['Perfil']==profile]
    for vk,ik in channels:
     lib.review_reset(kind);controller=cls();bad=0;maxerr=0.;maxmem=0.;phases=Counter()
     for q in z:
      v,i,t=float(q[vk]),float(q[ik]),float(q['t_rel_s'])+.02
      lib.review_step(kind,v,i,t,out);controller.update(v,i,t)
      expected=list(out);actual=list(controller.outputs())
      errors=[abs(a-b) for a,b in zip(actual,expected)]
      output_bad=any(e!=0 if j in [2,3,4,6,7,8] else e>1e-11+1e-12*abs(expected[j]) for j,e in enumerate(errors))
      state=int(lib.review_internal_phase(kind));status=int(lib.review_status(kind))
      lib.review_memory(kind,mem)
      actual_memory=[]
      for typ,name,size in fields:
       value=getattr(controller.memory,name);actual_memory.extend(value if size!=1 else [float(value)])
      me=[abs(a-b) for a,b in zip(actual_memory,mem)]
      memory_bad=any(e>1e-11+1e-12*abs(b) for e,b in zip(me,mem))
      failed=output_bad or controller.state!=state or controller.status!=status or memory_bad
      bad+=failed;maxerr=max(maxerr,*errors);maxmem=max(maxmem,*me);phases[state]+=1;counts[state]+=1;flags[(int(out[2]),int(out[4]),int(out[7]))]+=1
      if failed and len(aggregate['primeras_discrepancias'])<4:
       aggregate['primeras_discrepancias'].append(dict(perfil=profile,canal=vk,t=t,salida_C=expected,salida_Python=actual,
        estado_C=state,estado_Python=controller.state,memoria=[dict(campo=n,C=b,Python=a) for n,a,b,e in zip(memory_names,actual_memory,mem,me) if e>1e-11+1e-12*abs(b)][:6]))
     cases.append(dict(controlador=cls.__name__,perfil=profile,canal=vk,entradas=len(z),discrepancias=bad,max_error_salida=maxerr,max_error_memoria=maxmem,estados=dict(phases)))
     aggregate['entradas']+=len(z);aggregate['discrepancias']+=bad;aggregate['max_error_salida']=max(aggregate['max_error_salida'],maxerr);aggregate['max_error_memoria']=max(aggregate['max_error_memoria'],maxmem)
   aggregate['estados_C']=dict(counts);aggregate['banderas_C']={str(k):v for k,v in flags.items()};overall.append(aggregate)
  # Casos de frontera tomados del contrato público C, sin datos de laboratorio
  # nuevos: t<20ms, entradas inválidas, reinicio y tiempo no creciente.
  boundary=[]
  for kind,cls in enumerate(classes):
   lib.review_reset(kind);ctrl=cls()
   for t,v,i in [(0,12,2),(.002,12,2),(.018,12,2),(.020,12,2),(.022,12,2),(.024,float('nan'),2),(.026,12,float('inf')),(.028,0,2),(.028,12,2),(.030,12,2)]:
    lib.review_step(kind,v,i,t,out);ctrl.update(v,i,t)
    assert all(abs(a-b)<=1e-11+1e-12*abs(b) for a,b in zip(ctrl.outputs(),out)),(kind,t)
    assert ctrl.status==lib.review_status(kind),(kind,t)
   boundary.append(dict(controlador=cls.__name__,casos=10,correcta=True))
  compiler=subprocess.check_output([cc,'--version'],text=True).splitlines()[0]
  if os.name=='nt':lib.close()
 after={name:sha(ROOT/name) for name in before}
 passed=all(q['entradas']==20008 and q['discrepancias']==0 for q in overall) and before==after
 report=dict(correcta=passed,resultado='CONCILIADO' if passed else 'DISCREPANCIAS',controladores=overall,casos=cases,fronteras=boundary,
  cobertura=dict(entradas_por_controlador=20008,trazas=8,filas_F03=5002,repeticion=3,perfiles=['X1','X3'],tiempo_C_s='t_rel_s + 0.020; mismo alineamiento del cotejo anterior',
   salidas=9,campos_memoria=len(memory_names),comparacion='duty, paso/dirección, hold, seis diagnósticos, estado interno S0..S5 y memoria completa',
   nota='No afirma cobertura de todos los estados solo por número de entradas; los estados realmente recorridos se listan por controlador.'),
  tolerancia=dict(continua_absoluta=1e-11,continua_relativa=1e-12,categorica=0),compilador=compiler,
  sha256_modulo=sha(MODULE),sha256_script=sha(Path(__file__)),fuentes_sha256=metadata['fuentes_SHA256'],
  integridad=dict(antes=before,despues=after,alterados=[k for k in before if before[k]!=after[k]]))
 (HERE/'cotejo_micropython_vs_c.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
 with (HERE/'cotejo_micropython_vs_c.csv').open('w',encoding='utf-8',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(cases[0]),lineterminator='\n');writer.writeheader();writer.writerows(cases)
 print(json.dumps(dict(resultado=report['resultado'],controladores=overall,campos_memoria=len(memory_names)),ensure_ascii=False,indent=2))
 return 0 if passed else 1

if __name__=='__main__':raise SystemExit(main())
