"""Index verified deliverables after PDF inspection; preserve historical audit."""
from pathlib import Path
import json,hashlib,zipfile,datetime
from pypdf import PdfReader
P=Path(__file__).resolve().parent;ROOT=P.parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
proof=read(P/'verificacion_final.json');fine=read(P/'verificacion_sensibilidad.json');models=read(P/'verificacion_modelos.json')
assert proof['correcta'] and fine['correcta'] and models['correcta']
closed=read(P/'cierre_definitivo.json');summary=read(P/'resumen_final.json')
assert closed['codigo_sha256']['Meng_ext']==sha(P/'mppt_extendido_50w.m')
assert closed['codigo_sha256']['Combinacion_ext']==sha(P/'mppt_combinacion_mejorada_50w.m')
originals={'simulacion_unificada/MPPT_50W_Unificado.slx':'6896a867f7f5d21dd32057c8b6facd566c9a05261815bfaa18c0e15a1aea38c7',
           'simulacion_unificada/mppt_unificado_50w.m':'03432af1d82c238e8e3f7e34e02c019ddaa3f725e8dc74ac545fb0db82335c5c',
           'simulacion_unificada/manifiesto_final.json':'13b153de7601148bbaced0e860fc65d39838e8f401b9685663a094b002988a2d',
           'validacion_experimental/Validacion_Experimental_Final_X1_X3_Corregida-v2.csv':'d694ff317928792f0cdff375f37cae2c439f291ed1862d1c4f2172df217f98a5'}
for name,value in originals.items():assert sha(ROOT/name)==value,name
with zipfile.ZipFile(P/'version_anterior.zip') as z:
    candidates=[n for n in z.namelist() if n.replace('\\','/').endswith('secciones/04l_validacion_experimental.tex')]
    assert len(candidates)==1
    assert (ROOT/'secciones/04l_validacion_experimental.tex').read_bytes()==z.read(candidates[0])
qa=read(P/'revision_visual_final.json');assert qa['aprobada'] and qa['errores_maquetacion']==0
pdfs=[]
for name in ['main.pdf','Respuesta_observaciones.pdf','Suplemento_R9.pdf']:
    f=ROOT/name;pages=len(PdfReader(f).pages)
    assert sha(f)==qa['PDF'][name]['sha256'] and pages==qa['PDF'][name]['paginas']
    pdfs.append({'archivo':name,'paginas':pages,'sha256':sha(f)})
old=read(ROOT/'Correcciones_simulacion.json')
history=P/'Correcciones_antes_extensiones.json'
if not history.exists():history.write_bytes((ROOT/'Correcciones_simulacion.json').read_bytes())
files=[]
for f in sorted(P.rglob('*')):
    if not f.is_file() or any(part.startswith('.') for part in f.relative_to(P).parts):continue
    if f.suffix.lower() in ['.slxc','.autosave','.png']:continue
    if f.name=='INDICE_MEJORAS.json':continue
    files.append({'archivo':f.relative_to(P).as_posix(),'bytes':f.stat().st_size,'sha256':sha(f)})
sources=[ROOT/'main.tex',ROOT/'Respuesta_observaciones.tex',ROOT/'Suplemento_R9.tex',ROOT/'compilar.ps1']+list((ROOT/'secciones').glob('*.tex'))+list(ROOT.glob('*.bib'))
index={'fecha_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'cierre':closed,'archivos':files,'PDF':pdfs,
       'fuentes_documento':[{'archivo':f.relative_to(ROOT).as_posix(),'sha256':sha(f)} for f in sources]}
(P/'INDICE_MEJORAS.json').write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding='utf-8')
old.update({'revision':'Banco principal y comprobacion adicional R9, 13 de noviembre de 2026',
    'C3':'Se conservan el barrido historico y sus referencias. Se anaden Meng+ y C+ con una ganancia por controlador, desarrollo declarado y R9 posterior al cierre.',
    'corridas_nuevas_historicas':old.get('corridas_nuevas_historicas',old.get('corridas_nuevas',33)),
    'resumen_historico':old.get('resumen_historico',old.get('resumen',{})),
    'resumen_extensiones':summary,'verificacion_extensiones':proof,'verificacion_sensibilidad_extensiones':fine,
    'PDF':pdfs,'revision_visual_paginas':sum(q['paginas'] for q in pdfs),'errores_maquetacion':0,
    'archivos_extensiones_indice':len(files),'experimentos':'CSV y seccion experimental identicos a la version anterior; las extensiones no tienen validacion fisica propia.'})
old['corridas_extensiones_publicadas']=summary['simulaciones_nuevas_unicas']
old['verificacion_base_y_barrido']=old.pop('verificacion',old.get('verificacion_base_y_barrido',{}))
old['presentacion_R9']={'banco_principal':'diez perfiles de desarrollo','R9':'comprobacion adicional',
    'detalle':'Suplemento_R9.pdf','datos_y_controladores_conservados':True}
old.pop('resumen',None);old.pop('corridas_nuevas',None)
(ROOT/'Correcciones_simulacion.json').write_text(json.dumps(old,ensure_ascii=False,indent=2),encoding='utf-8')
rootreadme=f'''INVESTIGACION MPPT DE 50 W - EXTENSIONES PROPIAS
REVISION DEL 13 DE NOVIEMBRE DE 2026

Documentos actuales:
- main.pdf: articulo actualizado, {pdfs[0]['paginas']} paginas.
- Respuesta_observaciones.pdf: observacion y respuesta, {pdfs[1]['paginas']} paginas.
- Suplemento_R9.pdf: protocolo, resultados completos y trazabilidad de R9, {pdfs[2]['paginas']} paginas.
- main.tex y secciones: fuentes editables. compilar.ps1 compila los tres PDF.

La Tabla 9 distingue la replica publicada de Meng y las extensiones propias
Meng V/I+ y Combinacion+. Se conserva cada valor original y cada perfil.
Medias de diez perfiles: Meng+ {summary['metodos']['Meng_ext']['media_diez']:.6f} %, Combinacion+
{summary['metodos']['Combinacion_ext']['media_diez']:.6f} %, P&O seleccionado
{summary['metodos']['Meng_ext']['media_PO_seleccionado']:.6f} % e INC seleccionado
{summary['metodos']['Meng_ext']['media_INC_seleccionado']:.6f} %. El articulo incluye las
excepciones frente a otros pasos clasicos, el pequeno margen X5 y su
comprobacion numerica y la ablacion completa. Los diez perfiles forman el
banco principal de desarrollo; R9 se conserva como comprobacion adicional.
El articulo resume brevemente su resultado, y el suplemento S1 contiene
su protocolo, la tabla completa y los archivos verificables, incluido el
resultado adverso de Combinacion+, sin reajustar con ese perfil.
No se afirma una teoria nueva ni superioridad universal.

Los modelos nuevos y la reproduccion estan en:
simulacion_unificada/mejora_control/REPRODUCIR_MEJORAS.md

Para abrir la combinacion final en MATLAB desde la carpeta del proyecto:
addpath('simulacion_unificada/mejora_control');
seleccionar_extension('Combinacion_ext','X1_escalones_y_carga');

Meng+ usa ganancia 0.032 y Combinacion+ 0.024. El modelo original,
el controlador original y las 74 trazas de referencia permanecen intactos.
El barrido historico de P&O/INC conserva sus 33 simulaciones adicionales.
La nueva evaluacion, sus candidatos desfavorables, datos, fuentes y huellas
estan en mejora_control. No confundir las versiones descartadas con el
control definitivo identificado en cierre_definitivo.json.

Las dos ablaciones se conservan: integracion base y extensiones propias.
Los resultados experimentales, su seccion y CSV no se modifican; pertenecen
al control base y no validan fisicamente las extensiones. Las repeticiones,
incertidumbre, calibracion y firmware quedan a cargo de los autores.

INDICE_MEJORAS.json identifica la entrega nueva. version_anterior.zip
conserva un respaldo compacto de las fuentes y PDF anteriores. El material
esta preparado localmente; el deposito publico sigue pendiente.
'''
(ROOT/'LEEME.txt').write_text(rootreadme,encoding='utf-8')
print(json.dumps({'PDF':pdfs,'archivos_indexados':len(files),'originales_y_experimentos_sin_cambios':True},ensure_ascii=False))
