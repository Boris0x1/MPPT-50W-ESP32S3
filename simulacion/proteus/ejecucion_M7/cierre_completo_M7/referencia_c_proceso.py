"""Referencia C nativa por proceso, sin cargar DLL en Python ni alterar políticas.

El protocolo transporta entradas y salidas binarias double; no aproxima el C.
La memoria se extrae del mismo estado que utiliza el host_wrapper archivado.
"""
from pathlib import Path
import os,re,struct,subprocess,time

class Function:
    def __init__(self,fn):self.fn=fn
    def __call__(self,*args):return self.fn(*args)

class Reference:
    def __init__(self,executable,count):
        # Allow inspection of this same newly built executable to finish.
        # No signature, file contents, or Windows policy is changed on retry.
        for attempt in range(8):
            try:
                self.process=subprocess.Popen([str(executable)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
                break
            except OSError as exc:
                if getattr(exc,'winerror',None)!=4551 or attempt==7:raise
                time.sleep(2)
        self.count=count;self.current=None
        self.review_reset=Function(self.reset);self.review_step=Function(self.step)
        self.review_memory=Function(self.memory)
        self.review_status=Function(lambda kind:int(self.current[-1]))
        self.review_internal_phase=Function(lambda kind:int(self.current[-2]))
    def reset(self,kind):
        self.process.stdin.write(struct.pack('<iiddd',0,kind,0,0,0))
    def step(self,kind,v,i,t,out):
        self.process.stdin.write(struct.pack('<iiddd',1,kind,v,i,t))
        size=8*(self.count+11);data=b''
        while len(data)<size:
            chunk=self.process.stdout.read(size-len(data))
            if not chunk:raise RuntimeError('La referencia C terminó sin devolver un estado completo')
            data+=chunk
        self.current=struct.unpack('<'+'d'*(self.count+11),data)
        for j in range(9):out[j]=self.current[j]
    def memory(self,kind,out):
        for j in range(self.count):out[j]=self.current[j+9]
    def close(self):
        self.process.stdin.write(struct.pack('<iiddd',2,0,0,0,0));self.process.stdin.close()
        code=self.process.wait(timeout=10)
        if code:raise RuntimeError(self.process.stderr.read().decode(errors='replace'))
        self.process.stdout.close();self.process.stderr.close()

def compile_reference(work,root,sources,compiler):
    root=Path(root);work=Path(work);fw=root/'firmware/MPPT_ESP32-S3_7_algoritmos';k=fw/'components/mppt'
    header=(k/'generated/mppt_reference_types.h').read_text()
    fields=re.findall(r'\b(double|boolean_T)\s+(\w+)(?:\[(\d+)\])?;',re.search(r'typedef struct \{(.*?)\} mppt_referencePersistentData;',header,re.S)[1])
    assignments=[];index=0
    for typ,name,n in fields:
        for j in range(int(n or 1)):
            assignments.append(f'out[{index}]=(double)states[kind].memory.{name}'+(f'[{j}]' if n else '')+';');index+=1
    wrapper='#include "'+(root/'reproducibilidad/pruebas/host_wrapper.c').as_posix()+'"\n'
    wrapper+='void review_memory(int kind,double *out){'+''.join(assignments)+'}\n'
    wrapper+=r'''
#include <stdio.h>
#include <stdint.h>
#include <fcntl.h>
#include <io.h>
int main(void){
  int32_t command[2]; double input[3], output[9], result[COUNT+11];
  _setmode(_fileno(stdin),_O_BINARY); _setmode(_fileno(stdout),_O_BINARY);
  while(fread(command,sizeof(int32_t),2,stdin)==2){
    if(fread(input,sizeof(double),3,stdin)!=3)return 2;
    int kind=command[1];
    if(command[0]==2)break;
    if(kind<0 || kind>6)return 3;
    if(command[0]==0){review_reset(kind);continue;}
    review_step(kind,input[0],input[1],input[2],output);
    for(int j=0;j<9;j++)result[j]=output[j];
    review_memory(kind,result+9);
    result[COUNT+9]=review_internal_phase(kind);result[COUNT+10]=review_status(kind);
    if(fwrite(result,sizeof(double),COUNT+11,stdout)!=COUNT+11)return 4;
    fflush(stdout);
  }
  return 0;
}
'''.replace('COUNT',str(index))
    path=work/'reference_process.c';path.write_text(wrapper,encoding='utf-8')
    exe=work/'reference_process.exe'
    files=[p for p in sources if Path(p).name!='host_wrapper.c']
    cmd=[compiler,'-std=c11','-O2','-static','-fno-fast-math','-ffp-contract=off','-I'+str(k/'include'),'-I'+str(k/'generated'),'-I'+str(fw/'main'),*[str(p) for p in files],str(path),'-Wl,--no-insert-timestamp','-Wl,--wrap=quietWindow','-lm','-o',str(exe)]
    result=subprocess.run(cmd,capture_output=True,text=True)
    if result.returncode:raise RuntimeError(result.stderr)
    return Reference(exe,index)
