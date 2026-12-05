"""Traducción verificable del subconjunto C de los tres núcleos congelados.

Requiere pycparser; el módulo generado solo requiere math (CPython/MicroPython).
No modifica el C. Conserva orden de operaciones, ramas, anillos e historias.
Los parámetros escalares por referencia se convierten en retornos múltiples;
las matrices conservan su semántica mutable. Rechaza sintaxis no implementada.
Licencia académica de las fuentes MATLAB Coder conservada en el resultado.
"""
from pathlib import Path
from hashlib import sha256
import json
import re
from pycparser import c_parser, c_ast

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
K=ROOT/'firmware/MPPT_ESP32-S3_7_algoritmos/components/mppt/generated'
FILES=['mppt_unificado_50w.c','mppt_extendido_50w.c','mppt_combinacion_mejorada_50w.c','mppt_reference.c','mppt_reference_initialize.c']
SELECT={'quietWindow','localArticle_init','fastLocal_init','fastRule_init','fastRule','b_fastRule_init','c_mppt_combinacion_mejorada_50w','mppt_combinacion_mejorada_50w','mppt_reference','mppt_reference_initialize'}

class Translator:
 def __init__(self,functions):
  self.functions=functions;self.info={};self.lines=[];self.level=0;self.current=None
  for f in functions:
   params=f.decl.type.args.params
   pointers=[p.name for p in params if isinstance(p.type,c_ast.PtrDecl) and p.name!='SD']
   ret=f.decl.type.type.type.names[0]
   self.info[f.decl.name]=(pointers,ret!='void')
 def emit(self,s):self.lines.append('    '*self.level+s)
 def ex(self,n):
  if isinstance(n,c_ast.ID):return {'true':'True','false':'False','rtNaN':'_NAN','rtInf':'_INF'}.get(n.name,n.name)
  if isinstance(n,c_ast.Constant):
   return re.sub(r'[uUlLfF]+$','',n.value) if n.type!='string' else n.value
  if isinstance(n,c_ast.StructRef):
   if isinstance(n.field,c_ast.ID) and n.field.name=='pd':return self.ex(n.name)
   return self.ex(n.name)+'.'+self.ex(n.field)
  if isinstance(n,c_ast.ArrayRef):return self.ex(n.name)+'['+self.ex(n.subscript)+']'
  if isinstance(n,c_ast.BinaryOp):
   op={'&&':'and','||':'or'}.get(n.op,n.op)
   return '('+self.ex(n.left)+' '+op+' '+self.ex(n.right)+')'
  if isinstance(n,c_ast.UnaryOp):
   if n.op in ['*','&']:return self.ex(n.expr)
   if n.op=='!':return '(not '+self.ex(n.expr)+')'
   if n.op in ['+','-','~']:return '('+n.op+self.ex(n.expr)+')'
  if isinstance(n,c_ast.Cast):
   typ=n.to_type.type.type.names[0]
   return ('float' if typ=='double' else 'bool' if typ=='boolean_T' else 'int')+'('+self.ex(n.expr)+')'
  if isinstance(n,c_ast.TernaryOp):return '('+self.ex(n.iftrue)+' if '+self.ex(n.cond)+' else '+self.ex(n.iffalse)+')'
  if isinstance(n,c_ast.FuncCall):
   name=self.ex(n.name);args=list(n.args.exprs) if n.args else []
   if name in self.info and self.info[name][0]:raise ValueError('Llamada con salidas anidada no soportada: '+name)
   name={'fabs':'abs','sqrt':'sqrt','floor':'floor','rtIsNaN':'isnan','rtIsInf':'isinf','maximum':'max','minimum':'min'}.get(name,name)
   return name+'('+', '.join(self.ex(x) for x in args)+')'
  if isinstance(n,c_ast.InitList):return '['+', '.join(self.ex(v) for v in n.exprs)+']'
  raise TypeError(type(n).__name__+' '+str(n))
 def call(self,n,target=None):
  name=self.ex(n.name);args=list(n.args.exprs) if n.args else []
  if name=='memset':
   a=args[0].expr if isinstance(args[0],c_ast.UnaryOp) else args[0]
   assert isinstance(a,c_ast.ArrayRef)
   self.emit(self.ex(a.name)+' = [0.0] * 32');return
  if name=='rt_InitInfAndNaN':return
  if name in self.info:
   outs,returns=self.info[name];params=self.functions_by_name[name].decl.type.args.params
   outargs=[self.ex(a) for p,a in zip(params,args) if p.name in outs]
   rhs=name+'('+', '.join(self.ex(a) for a in args)+')'
   left=(([target or '_unused'] if returns else [])+outargs)
   if left:self.emit(', '.join(left)+' = '+rhs)
   else:self.emit(rhs)
  else:self.emit((target+' = ' if target else '')+self.ex(n))
 def stmt(self,n):
  if n is None:return
  if isinstance(n,c_ast.Compound):
   for item in n.block_items or []:self.stmt(item)
  elif isinstance(n,c_ast.Decl):
   if isinstance(n.type,c_ast.ArrayDecl):
    value=self.ex(n.init) if n.init else '[0.0] * '+self.ex(n.type.dim)
   else:value=self.ex(n.init) if n.init else '0.0' if 'double' in str(n.type) else '0'
   self.emit(n.name+' = '+value)
  elif isinstance(n,c_ast.Assignment):
   target=self.ex(n.lvalue)
   if isinstance(n.rvalue,c_ast.FuncCall) and self.ex(n.rvalue.name) in self.info and self.info[self.ex(n.rvalue.name)][0]:
    assert n.op=='=';self.call(n.rvalue,target)
   else:self.emit(target+' '+n.op+' '+self.ex(n.rvalue))
  elif isinstance(n,c_ast.If):
   self.emit('if '+self.ex(n.cond)+':');self.level+=1;start=len(self.lines);self.stmt(n.iftrue)
   if start==len(self.lines):self.emit('pass')
   self.level-=1
   if n.iffalse:
    self.emit('else:');self.level+=1;self.stmt(n.iffalse);self.level-=1
  elif isinstance(n,c_ast.For):
   self.stmt(n.init);self.emit('while '+self.ex(n.cond)+':');self.level+=1;self.stmt(n.stmt);self.stmt(n.next);self.level-=1
  elif isinstance(n,c_ast.While):
   self.emit('while '+self.ex(n.cond)+':');self.level+=1;self.stmt(n.stmt);self.level-=1
  elif isinstance(n,c_ast.UnaryOp) and n.op in ['p++','++','p--','--']:
   self.emit(self.ex(n.expr)+(' += 1' if '+' in n.op else ' -= 1'))
  elif isinstance(n,c_ast.FuncCall):self.call(n)
  elif isinstance(n,c_ast.Return):
   outs,returns=self.info[self.current]
   values=([self.ex(n.expr)] if returns else [])+outs
   self.emit('return '+('('+', '.join(values)+',)' if values else 'None'))
  elif isinstance(n,c_ast.Break):self.emit('break')
  elif isinstance(n,c_ast.Continue):self.emit('continue')
  elif isinstance(n,c_ast.EmptyStatement):self.emit('pass')
  else:raise TypeError('Sentencia no soportada '+type(n).__name__)
 def generate(self):
  self.functions_by_name={f.decl.name:f for f in self.functions}
  for f in self.functions:
   self.current=f.decl.name
   self.emit('def '+self.current+'('+', '.join(p.name for p in f.decl.type.args.params)+'):')
   self.level=1;self.stmt(f.body)
   if not f.body.block_items or not isinstance(f.body.block_items[-1],c_ast.Return):
    outs,returns=self.info[self.current]
    assert not returns,self.current
    self.emit('return '+('('+', '.join(outs)+',)' if outs else 'None'))
   self.level=0;self.emit('')
  return '\n'.join(self.lines)

def main():
 parser=c_parser.CParser();functions=[];hashes={}
 prefix='typedef int boolean_T; typedef int signed_char; typedef struct S mppt_referenceStackData;\n'
 for name in FILES:
  p=K/name;s=p.read_text(encoding='utf-8');hashes[p.relative_to(ROOT).as_posix()]=sha256(p.read_bytes()).hexdigest()
  s=re.sub(r'/\*.*?\*/','',s,flags=re.S);s=re.sub(r'//[^\n]*','',s);s=re.sub(r'^\s*#.*$','',s,flags=re.M)
  tree=parser.parse(prefix+s,filename=name)
  functions.extend(f for f in tree.ext if isinstance(f,c_ast.FuncDef) and f.decl.name in SELECT)
 types=K/'mppt_reference_types.h';hashes[types.relative_to(ROOT).as_posix()]=sha256(types.read_bytes()).hexdigest()
 body=re.search(r'typedef struct \{(.*?)\} mppt_referencePersistentData;',types.read_text(),re.S)[1]
 fields=re.findall(r'\b(double|boolean_T)\s+(\w+)(?:\[(\d+)\])?;',body)
 init='\n'.join('        self.'+name+' = '+('[0.0] * '+size if size else 'False' if typ=='boolean_T' else '0.0') for typ,name,size in fields)
 header='''"""Portado mecánico del C congelado; compatible con CPython y MicroPython.

Academic License: for teaching, academic research and degree coursework only.
Not for government, commercial or other organizational use. MATLAB Coder 24.2.
Las funciones mantienen ramas y orden aritmético del C original. Regenerar con
generar_nucleo_desde_c.py; validar con cotejar_micropython_vs_c.py antes de usar.
"""
from math import sqrt, floor, isnan, isinf
try:
    from micropython import native as _native
except ImportError:
    def _native(function):
        return function
_NAN = float('nan')
_INF = float('inf')

def b_mod(x):
    return x % 32.0

class _Memory:
    def __init__(self):
'''+init+'\n\n'
 footer='''
class _Controller:
    KIND = 0
    def __init__(self):
        self.reset()
    def reset(self):
        self.memory = _Memory()
        mppt_reference_initialize(self.memory)
        self.duty = 0.4
        self.last_time = None
        self.step = 0.0
        self.hold_flag = False
        self.diag = [0.0] * 6
        self.state = 0 if self.KIND == 2 else 4
        self.probe_count = 0
        self.last_exploring = False
        self.status = 0
    def update(self, voltage, current, time_s):
        if isnan(time_s) or isinf(time_s) or time_s < 0 or (self.last_time is not None and time_s <= self.last_time):
            self.status = 2
            self.step = 0.0
            return self.duty
        self.last_time = time_s
        if isnan(voltage) or isinf(voltage) or isnan(current) or isinf(current) or isnan(voltage*current) or isinf(voltage*current) or voltage < 0.1 or current < 0.001:
            self.status = 1
            self.step = 0.0
            return self.duty
        self.duty, self.step, self.hold_flag = mppt_reference(self.memory, voltage, current, time_s, self.KIND, self.duty, self.step, self.hold_flag, self.diag)
        self.state = int(self.memory.phase) if self.KIND == 2 else 4
        exploring = bool(self.diag[1])
        if exploring and not self.last_exploring:
            self.probe_count += 1
        self.last_exploring = exploring
        self.status = 0
        return self.duty
    def outputs(self):
        return (self.duty, self.step, float(self.hold_flag)) + tuple(float(x) for x in self.diag)

class POController(_Controller):
    KIND = 0

class AdaptiveMengController(_Controller):
    KIND = 1

class AdaptiveMengProbingController(_Controller):
    KIND = 2
'''
 translated=Translator(functions).generate()
 # Igual optimización de índices que quiet_window.c, sin cambiar el orden
 # de las cinco sumas ni los umbrales. El decorador solo cambia la ejecución.
 translated=translated.replace('def quietWindow(', '@_native\ndef quietWindow(',1)
 start=translated.index('    k = 0\n    while (k < 16):',translated.index('def quietWindow('))
 end=translated.index('    V = (sumV / 16.0)',start)
 translated=translated[:start]+'''    first = int(next)
    for k in range(16):
        earlier = (first - 1 + k) & 31
        later = (first + 15 + k) & 31
        sumOldV += v[earlier]
        sumOldP += p[earlier]
        sumV += v[later]
        sumP += p[later]
        sumD += d[later]
'''+translated[end:]
 module=header+translated+footer
 compile(module,'mppt_nucleo_c_equivalente.py','exec')
 out=HERE/'firmware_micropython/mppt_nucleo_c_equivalente.py';out.parent.mkdir(exist_ok=True)
 out.write_text(module,encoding='utf-8',newline='\n')
 meta=dict(fuentes_SHA256=hashes,funciones_traducidas=[f.decl.name for f in functions],modulo_sha256=sha256(out.read_bytes()).hexdigest(),
           significado='Traducción C, índices enteros del anillo como quiet_window.c y emisor native MicroPython solo en quietWindow; cotejo independiente obligatorio')
 (HERE/'procedencia_portado.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print('Generadas',len(functions),'funciones;',len(module.splitlines()),'líneas Python')

if __name__=='__main__':main()
