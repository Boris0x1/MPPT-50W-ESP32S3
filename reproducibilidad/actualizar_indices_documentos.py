"""Refresh document locations and checksums after compilation, without changing measurements."""
from pathlib import Path
import csv,hashlib,json,re,sys
from urllib.parse import quote
from pypdf import PdfReader
R=Path(__file__).resolve().parent.parent;B=R/'.build_campaign';N=R/'revision_trazabilidad_20261119';I=R/'reproducibilidad/indices'
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import DOCUMENTOS,pdf,fuente
URL='https://github.com/Boris0x1/MPPT-50W-ESP32S3'
STEMS=['main','Respuestas_observaciones','Suplemento_R9','Suplemento_Campana_175','Suplemento_Incertidumbre','Suplemento_Presupuesto_Conservador','Informe_Verificacion_Campana_175']
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def readcsv(p):
    with p.open(encoding='utf-8-sig',newline='') as stream:return list(csv.DictReader(stream))
def writecsv(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
reader=PdfReader(pdf('Respuestas_observaciones'))
aux=(B/'Respuestas_observaciones.aux').read_text(encoding='utf8')
ranges={}
for key,page in re.findall(r'\\newlabel\{((?:fin)?consulta:[^}]+)\}\{\{[^}]*\}\{(\d+)\}',aux):
    mode,ident=key.split(':',1);ranges.setdefault(ident,{})['finconsulta' if mode=='finconsulta' else 'consulta']=int(page)
assert len(ranges)==25,len(ranges)
starts={}
def collect(items):
    for item in items:
        if isinstance(item,list):collect(item);continue
        title=item.title;key=None
        match=re.match(r'Observación (mayor|menor) (\d+)',title)
        if match:key=('M' if match[1]=='mayor' else 'm')+match[2]
        elif title.startswith('Requisito C5'):key='C5'
        elif title in ranges:key=title
        if key:starts[key]=reader.get_destination_page_number(item)+1
collect(reader.outline)
assert all(key in starts for key in ranges),(set(ranges)-set(starts))
matrix=readcsv(N/'MATRIZ_REQUISITOS_Y_EVIDENCIAS.csv')
for row in matrix:
    matches=[key for key in ranges if row['Requisito']==key or row['Requisito'].startswith(key+'.')]
    if not matches:continue
    key=max(matches,key=len);row['Respuesta_pagina']=str(starts[key])
    a,b=ranges[key]['consulta'],ranges[key]['finconsulta'];row['Guia_GitHub_paginas']=str(a) if a==b else f'{a}-{b}'
for directory in [N,I]:writecsv(directory/'MATRIZ_REQUISITOS_Y_EVIDENCIAS.csv',matrix)
index=readcsv(N/'INDICE_ARCHIVOS_JUSTIFICACION.csv')
for row in index:
    name=DOCUMENTOS.get(row['Ruta_relativa_proyecto'],row['Ruta_relativa_proyecto']);p=R/name;assert p.is_file(),name
    row.update(Ruta_relativa_proyecto=name,URL_GitHub=URL+'/blob/main/'+quote(name,safe='/'),SHA256=sha(p))
for directory in [N,I]:writecsv(directory/'INDICE_ARCHIVOS_JUSTIFICACION.csv',index)
(N/'registro_archivos_justificacion.json').write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding='utf8')
refs=readcsv(N/'MAPA_CONSULTA_RESPUESTAS.csv')
for row in refs:
    name=DOCUMENTOS.get(row['Ruta_relativa_repositorio'],row['Ruta_relativa_repositorio']);assert (R/name).is_file(),name
    row.update(Ruta_relativa_repositorio=name,URL_GitHub=URL+'/blob/main/'+quote(name,safe='/'))
for directory in [N,I]:writecsv(directory/'MAPA_CONSULTA_RESPUESTAS.csv',refs)
guide = 'GUIA_DE_CONSULTA_POR_OBSERVACION.txt'
(I / guide).write_text((N / guide).read_text(encoding='utf-8-sig'), encoding='utf-8', newline='\r\n')
for directory in [N,I]:
    path=directory/'INDICE_CSV_VALIDACION.csv'
    if path.exists():
        values=readcsv(path)
        for row in values:assert sha(R/row['Ruta_relativa_repositorio'])==row['SHA256'],row['Archivo']
info={}
for stem in STEMS:
    p=pdf(stem);info[stem]=dict(ruta_pdf=p.relative_to(R).as_posix(),ruta_fuente=fuente(stem).relative_to(R).as_posix(),paginas=len(PdfReader(p).pages),bytes=p.stat().st_size,sha256=sha(p))
state=dict(fecha='2026-12-04',repositorio=URL,alcance='F30: caracterización instrumental posterior NEW-1 con 90 lecturas, OLS por canal y 18 compatibilidades nominales; presupuesto primario separado de OLS/Fluke, ganancia común invariante en 20 contrastes y sensibilidad afín limitada a ocho trazas y cuatro pares de repetición 3. Sin certificado acreditado ni inferencia afín sobre 167 resúmenes. F29: campaña posterior de 60 barridos/6000 puntos, 15 ventanas y cuatro bloques; factores ajustados por media de 15 razones. Error ajustado 0,178179%; LOO 60/60, máximo 0,190934%; anclaje 56/56, máximo 0,183291%. Auditoría 139/139; impacto ponderado con 480/480 clasificaciones invariantes en 24 escenarios, cambio máximo 0,004291 pp. No reemplaza barridos históricos ni certifica cobertura k=2 o calibración acreditada. F27: 428/428 criterios; tres cotejos C/CPython de 20008 entradas, sin discrepancias; seis ejecuciones reales Proteus, supervisor completo, 20–30–20 ohm y patrón PSC auxiliar. P5 final: 180 actualizaciones en 1998–2002 us con ICOUNT1. Sin WCET ni osciloscopio físicos, sin identidad de plataformas. Históricos y discrepancia D1 conservados. M5 y A8.4 incorporan la reejecución consolidada F28: 462 comprobaciones, contribuciones individuales, covarianzas y escenarios con cobertura y limitaciones explícitas. M3 incorpora la matriz individual de los dos requisitos experimentales y el cotejo integral de 175 registros (F13), con diagnóstico de redondeo y límites temporales/causales conservados. M2 incorpora la auditoría automática del ajuste escalar común, selección congelada y casos adversos (F10). C5 incorpora la solicitud de aceptación del alcance metrológico y la verificación del contraste funcional (F25). M5 y M6 incluyen la validación de hipótesis, escalado y sensibilidad archivada en F28. M7 incluye la matriz de equivalencia funcional y las pruebas focalizadas de F27. La carta contiene la enmienda editorial de M7.',documentos=info,paginas_guias=ranges,paginas_respuestas=starts,referencias_de_consulta=len(refs),rutas_distintas=len(set(row['Ruta_relativa_repositorio'] for row in refs)),archivos_catalogados=len(index))
for path in [N/'consultas_respuestas_verificadas.json',N/'verificacion_revision_final.json',I/'verificacion_entrega_github.json']:
    path.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf8')
inventory=I/'Inventario_SHA256.csv'
def visible(p):
    rel=p.relative_to(R)
    return p.is_file() and '.git' not in rel.parts and not p.name.endswith('.workspace') and not any(part.startswith('.build') or part in ['__pycache__','slprj'] for part in rel.parts) and p.suffix not in ['.pyc','.slxc'] and not (len(rel.parts)>2 and rel.parts[:2]==('reproducibilidad','resultados') and rel.name!='.gitkeep')
with inventory.open('w',encoding='utf-8-sig',newline='') as stream:
    writer=csv.DictWriter(stream,fieldnames=['Ruta_relativa_repositorio','Bytes','SHA256']);writer.writeheader()
    for p in sorted((p for p in R.rglob('*') if visible(p) and p!=inventory),key=lambda p:p.relative_to(R).as_posix()):
        writer.writerow(dict(Ruta_relativa_repositorio=p.relative_to(R).as_posix(),Bytes=p.stat().st_size,SHA256=sha(p)))
print(f'Actualizados {len(refs)} enlaces de consulta y las páginas de las 25 guías; archivos científicos conservados.')
