"""Refresh reviewer-response locations from the compiled manuscript, without recalculating data."""
from pathlib import Path
from contextlib import redirect_stdout
import io, json, re, runpy, sys
from pypdf import PdfReader

R=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import relativo as ruta_relativa_documento
B=R/'.build_campaign'
aux=(B/'main.aux').read_text(encoding='utf-8')
def groups(s):
    out=[];depth=0;start=0
    for i,c in enumerate(s):
        if c=='{':
            if depth==0:start=i+1
            depth+=1
        elif c=='}':
            depth-=1
            if depth==0:out.append(s[start:i])
    return out
labels={}
for line in aux.splitlines():
    m=re.match(r'\\newlabel\{([^}]+)\}\{(.*)\}$',line)
    if m:
        q=groups(m[2])
        if len(q)>=2:labels[m[1]]=(q[0],int(q[1]))
def number(k):return labels[k][0]
def page(k):return labels[k][1]
def write(name,s):(R/ruta_relativa_documento(name)).write_text(s+'\n',encoding='utf-8')
def ul(items):return '\\begin{itemize}\n'+'\n'.join('\\item '+s for s in items)+'\n\\end{itemize}'
def norm(s):return re.sub(r'[-\s\u00ad]+','',s).lower()
pdf=PdfReader(B/'main.pdf')
integral_page=next(i+1 for i,p in enumerate(pdf.pages) if 'hay2001muestras' in norm(p.extract_text()))
reejecucion_page=next(i+1 for i,p in enumerate(pdf.pages) if 'lareintegraciónenunacopialimpiadelrepositorio' in norm(p.extract_text()))
proteus_discussion_page=next(i+1 for i,p in enumerate(pdf.pages) if 'f27documentaellazoelectrónicoejecutadoenproteus' in norm(p.extract_text()))
method_start=page('sec:campana_fuentes')
method_range=f'{method_start}--{page("sec:campana_eficiencia")}'
architecture_location = (
    f'Fig. {number("fig:arquitectura_prototipo")}, página {page("fig:arquitectura_prototipo")}'
)
architecture_asset = (
    'https://github.com/Boris0x1/MPPT-50W-ESP32S3/tree/main/'
    'figuras/Arquitectura_electrica_MPPT/Version_simplificada'
)

p=R/ruta_relativa_documento('Respuestas_observaciones.tex');text=p.read_text(encoding='utf-8')
text=re.sub(r'(\\path\{(?:docs/manuscrito/)?main\.pdf\}, )\d+( páginas)',lambda m:m[1]+str(len(pdf.pages))+m[2],text)
text=re.sub(r'La respuesta 1 remite al procedimiento de integración.*?página \d+\.',
    f'La respuesta 1 remite al procedimiento de integración de la sección {number("sec:campana_fuentes")}, cuya regla trapezoidal se describe en la página {integral_page}.',text,flags=re.S)
text=re.sub(r'energética en la ecuación \(10\), página \d+\.',
            f'energética en la ecuación (10), página {page("eq:eta")}.',text)
text=re.sub(r'La página \d+, sección 3\.2',f'La página {page("eq:eta")}, sección 3.2',text)
text=re.sub(r'La página \d+, sección 5\.1',f'La página {integral_page}, sección 5.1',text)
start=text.index('\\textbf{Evidencias en el artículo.}',text.index('\\section*{Observación mayor 2.'))
end=text.index('\\textbf{Estado.}',start)
text=text[:start]+'\\textbf{Evidencias en el artículo.}\n'+ul([
    f'Sección {number("sec:ajuste_paso")}, página {page("sec:ajuste_paso")}: candidatos y selección única del paso. Sección {number("sec:extension")}, página {page("sec:extension")}: presupuesto común y separación del desarrollo posterior del retorno.',
    f'Sección {number("sec:resultados_ajuste")}, páginas {page("sec:resultados_ajuste")}--{page("tab:pasos_evaluacion")}: comparación principal, medias y alcance de las versiones.',
    f'Tabla {number("tab:barrido_pasos")}, página {page("tab:barrido_pasos")}: barrido de P\\&O e INC. Tabla {number("tab:pasos_evaluacion")}, página {page("tab:pasos_evaluacion")}: perfiles A/E, ajuste común y desarrollo, con las referencias y los resultados adversos.',
    f'Sección {number("sec:comparacion_ajuste_m2")}, página {page("sec:comparacion_ajuste_m2")}, y Tabla {number("tab:archivos_verificacion")}, páginas {page("anexo:archivos")}--{page("fin:archivos")}: verificación automática de cumplimiento de M2 y registro de sus archivos en F10.'
])+'\n\n'+text[end:]
write('Respuestas_observaciones.tex',text.rstrip())

ns=len(PdfReader(B/'Suplemento_Campana_175.pdf').pages)
write('validacion_experimental/campana_175_revision/localizadores_respuesta_3.tex',ul([
    f'Sección {number("sec:campana_fuentes")}, página {page("par:verificacion_M3")}, y Tabla {number("tab:archivos_verificacion")}, páginas {page("anexo:archivos")}--{page("fin:archivos")}: matriz individual de M3.a/M3.b e informe automático en F13; archivos e instrucciones en la guía GitHub de esta respuesta.',
    f'Sección {number("sec:campana_fuentes")}, página {page("par:bitacora")}; tablas {number("tab:archivos_verificacion")} y {number("tab:ids_bitacora")}, páginas {page("tab:archivos_verificacion")}--{page("tab:ids_bitacora")}: bitácora F26, 175 vinculaciones por ensayo y correspondencia de identificadores.',
    f'Sección {number("sec:campana_fuentes")}, páginas {method_range}: plataforma, siete controladores, 175 registros, ablación e integración energética.',
    f'Sección {number("sec:campana_eficiencia")}, página {page("sec:campana_eficiencia")}; tabla {number("tab:campana_contrastes")}, página {page("tab:campana_contrastes")}: P\\&O with probing y diferencias entre comparadores. Figura {number("fig:campana_eficiencia")}, página {page("fig:campana_eficiencia")}, y figura {number("fig:campana_ablacion")}, página {page("fig:campana_ablacion")}: medias e intervalos con cinco repeticiones.',
    f'Sección {number("sec:campana_correspondencia")}, página {page("sec:campana_correspondencia")}; tabla {number("tab:correspondencia_ablacion")}, página {page("tab:correspondencia_ablacion")}: correspondencia con simulación, exploraciones y E1.',
    f'Sección {number("sec:campana_trazas")}, página {page("sec:campana_trazas")}: trazas disponibles y recuperación rectificada. Figuras {number("fig:campana_trazas")} y {number("fig:campana_iv")}, páginas {page("fig:campana_trazas")} y {page("fig:campana_iv")}: potencia/tensión y curvas I--V/P--V.',
    f'Sección {number("sec:campana_antecedente")} y tabla {number("tab:exp_energia")}, páginas {page("sec:campana_antecedente")} y {page("tab:exp_energia")}: antecedente base separado. Suplemento S2, páginas 1--{ns}: originales y verificaciones.'
]))
for rel in ['validacion_experimental/observacion_5/finalizar_revision.py',
            'validacion_experimental/observacion_6/finalizar_revision.py']:
    with redirect_stdout(io.StringIO()):runpy.run_path(str(R/ruta_relativa_documento(rel)))['locators']()
sys.path.insert(0,str(R/'simulacion_unificada'))
from nombres_controladores import latex
for name in ['validacion_experimental/observacion_5/localizadores_respuesta_5.tex',
             'validacion_experimental/observacion_6/localizadores_respuesta_6.tex']:
    write(name,latex((R/ruta_relativa_documento(name)).read_text(encoding='utf-8')).rstrip())

write('validacion_experimental/observacion_7/localizadores_respuesta_7.tex',ul([
    f'Apéndice F.5, página {page("sec:cierre_M7")}: tres cotejos C--CPython sin discrepancias y ejecuciones P1--P6 del supervisor completo; figuras {number("fig:proteus_ciclo_completo")} y {number("fig:proteus_psc_completo")}, páginas {page("fig:proteus_ciclo_completo")} y {page("fig:proteus_psc_completo")}.',
    f'Apéndice F.4, página {page("par:auditoria_M7")}: auditoría consolidada F27 en seis ejes, fuentes exactas de binarios, métricas, diferencias de software y límites de instrumentación física.',
    f'Secciones 2.1 y 3.1; figuras {number("fig:simulink_pv_boost")} y {number("fig:simulink_comparison_bench")}, páginas {page("fig:simulink_pv_boost")} y {page("fig:simulink_comparison_bench")}: planta conmutada y lazo común de Simulink, con un controlador por ejecución y la instancia final identificada.',
    f'Apéndice E, figura {number("fig:anexo_pv_array")}, página {page("fig:anexo_pv_array")}: detalle de los tres grupos de once celdas que representan un único panel de 50 W en el modelo.',
    f'Apéndice F, figuras {number("fig:anexo_proteus")} y {number("fig:proteus_uart")}, páginas {page("fig:anexo_proteus")} y {page("fig:proteus_uart")}: esquema instrumentado y telemetría de P\\&O en Proteus (F27).',
    f'Apéndice F, página {page("sec:comparacion_proteus_m7")}: comparación de P\\&O y la regla local de Adaptive Meng (F27).',
    f'Apéndice F, páginas {page("sec:temporizacion_proteus_m7b")}--{page("sec:equivalencia_m7b")}: pruebas focalizadas y matriz de equivalencia funcional (F27).',
    f'{architecture_location}: interconexiones de potencia, adquisición I\\textsuperscript{{2}}C y accionamiento GPIO4--IR2110--MOSFET (M7.a). \\href{{{architecture_asset}}}{{PDF y SVG de la figura en GitHub}}. Tabla {number("tab:componentes_prototipo")}, página {page("tab:componentes_prototipo")}: componentes físicos.',
    f'Discusión del lazo electrónico en Proteus con modelos equivalentes (F27), sección {number("sec:discusion")}, página {proteus_discussion_page}.',
    f'Apéndice A, figura {number("fig:anexo_esquematico")}, página {page("fig:anexo_esquematico")}; figuras {number("fig:anexo_placa_2d")} y {number("fig:anexo_placa_3d")}, página {page("fig:anexo_placa_2d")}: esquemático y vistas de la PCB.',
    f'Sección {number("sec:disponibilidad")}, página {page("sec:disponibilidad")}; apéndice D, Tabla {number("tab:archivos_verificacion")}, páginas {page("anexo:archivos")}--{page("fin:archivos")}: modelos F08, prueba F21 y fabricación F22--F23.'
]))
write('revision_trazabilidad_20261119/localizadores_generales.tex',
      '\\providecommand{\\TablaArchivos}{'+number('tab:archivos_verificacion')+'}\n'+
      '\\providecommand{\\PaginaInicioArchivos}{'+str(page('anexo:archivos'))+'}\n'+
      '\\providecommand{\\PaginaFinArchivos}{'+str(page('fin:archivos'))+'}\n'+
      '\\providecommand{\\PaginaReejecucionMAT}{'+str(reejecucion_page)+'}')
write('validacion_experimental/observacion_4/localizadores_respuesta_4.tex',ul([
    f'Tabla {number("tab:archivos_verificacion")}, páginas {page("tab:archivos_verificacion")}--{page("fin:archivos")}; Tabla {number("tab:ids_bitacora")}, página {page("tab:ids_bitacora")}: nueva evidencia F26 y relación de catálogo, protocolo serie e índice interno.',
    f'Manuscrito, sección {number("sec:trazabilidad_simulacion")}, página {page("sec:trazabilidad_simulacion")}, y sección {number("sec:disponibilidad")}, página {page("sec:disponibilidad")}: disponibilidad coherente del repositorio y de sus archivos de consulta.',
    f'Sección {number("sec:campana_fuentes")}, páginas {method_range}; tabla {number("tab:componentes_prototipo")}, página {page("tab:componentes_prototipo")}: plataforma, campaña, ADC de 16 bits y componentes.',
    f'Tabla {number("tab:configuracion_calibracion")}, página {page("tab:configuracion_calibracion")}: configuración experimental, contrastación y alcance de la trazabilidad instrumental (C5).',
    f'Apéndice A, páginas {page("anexo:placa")}--{page("fig:anexo_modulo_fotovoltaico")}: documentación física. Apéndices B y C, páginas {page("anexo:diagramas")}--{page("tab:pseudo_fuentes")}: diagramas y pseudocódigos.',
    r'Repositorio GitHub: proyecto, MAT históricos, registros y suplementos. \path{reproducibilidad/indices/Inventario_SHA256.csv} y \path{INDICE_ARCHIVOS_JUSTIFICACION.csv} identifican los archivos de consulta.'
]))
write('validacion_experimental/observacion_4/c5/localizadores_respuesta_C5.tex',
      f'\\textbf{{Ubicación.}} Sección {number("sec:campana_fuentes")}, páginas {method_range}; Tabla {number("tab:configuracion_calibracion")}, página {page("tab:configuracion_calibracion")}, del manuscrito actualizado. La {architecture_location}, muestra cómo se conectan la adquisición, el PWM y la carga descritos en la tabla. En \\path{{validacion_experimental/observacion_4/c5/}} se conservan \\path{{tabla_C5_configuracion_contrastacion.csv}}, sus fuentes y el mapa \\path{{verificacion_tabla_C5.json}}.')
write('validacion_experimental/observacion_8/localizadores_respuesta_8.tex',ul([
    f'Tabla {number("tab:ids_bitacora")}, página {page("tab:ids_bitacora")}: correspondencia de los siete códigos de catálogo con los modos serie y el índice interno del firmware, comprobada en F26.',
    f'Apéndice B, figuras {number("fig:anexo_PO")}--{number("fig:anexo_config_ablacion")}, páginas {page("fig:anexo_PO")}--{page("fig:anexo_config_ablacion")}: ocho diagramas íntegros.',
    f'Apéndice C, tablas {number("tab:pseudo_clasicos")}--{number("tab:pseudo_fuentes")}, páginas {page("tab:pseudo_clasicos")}--{page("tab:pseudo_fuentes")}: decisiones, estados, ablaciones y fuentes.',
    f'Sección {number("sec:disponibilidad")}, página {page("sec:disponibilidad")}: enlace al código y los materiales del repositorio.',
    r'\path{Correspondencia_diagramas_codigo.csv} y \path{Correspondencia_estados_firmware.csv}, en \path{docs/diagramas/}: relaciones de nodos, estados, funciones y líneas.',
    r'\path{firmware/MPPT_ESP32-S3_7_algoritmos/}, en el repositorio: fuentes de los siete controles físicos, archivos de construcción y configuración.'
]))

entries=json.loads((R/'revision_editorial/verificacion.json').read_text(encoding='utf-8'))
evidence={
 'M1':f'Sección 2.3; ecuación ({number("eq:meng_paso")}), página {page("eq:meng_paso")}.',
 'M2':f'Sección 2.4, página {page("eq:resistencia_nominal")}. La ecuación ({number("eq:resistencia_nominal")}) define $R_n$ y la ecuación ({number("eq:paso_integrado")}) lo utiliza.',
 'M3':f'Resumen, página 1; Tabla {number("tab:planta")}, página {page("tab:planta")}; Tabla {number("tab:remotos")}, página {page("tab:remotos")}; sección 4.5, páginas {page("sec:resultados_ajuste")}--{page("tab:pasos_evaluacion")}; sección 4.6, página {page("tab:ablacion_extension")}.',
 'M4':f'Figura {number("fig:extensiones")}, página {page("fig:extensiones")}; Tabla {number("tab:energia_final")}, página {page("tab:energia_final")}; Tabla {number("tab:pasos_evaluacion")}, página {page("tab:pasos_evaluacion")}.',
 'M5':f'Tabla {number("tab:planta")}, página {page("tab:planta")}; sección 5.1, páginas {method_range}; Tabla {number("tab:componentes_prototipo")}, página {page("tab:componentes_prototipo")}.',
 'M6':f'Sección 5.1, páginas {method_range}; Tabla {number("tab:componentes_prototipo")}, página {page("tab:componentes_prototipo")}; apéndice A, páginas {page("anexo:placa")}--{page("fig:anexo_modulo_fotovoltaico")}.',
 '3c':f'Sección 1; Tabla {number("tab:posicionamiento")}, página {page("tab:posicionamiento")}.',
 '3d':f'Secciones 4 y 5; Tabla {number("tab:evidencia")}, página {page("tab:evidencia")}; figuras {number("fig:campana_eficiencia")} y {number("fig:campana_ablacion")}, páginas {page("fig:campana_eficiencia")} y {page("fig:campana_ablacion")}.',
 '3e':f'Sección 7, '+(f'página {page("sec:conclusiones")}' if page('sec:conclusiones')==page('sec:disponibilidad') else f'páginas {page("sec:conclusiones")}--{page("sec:disponibilidad")}')+', párrafo final.',
 '3f':f'Resumen y sección 1, páginas 1--3; secciones 6 y 7, páginas {page("sec:discusion")}--{page("sec:disponibilidad")}.',
 'A8.1':f'Ecuación ({number("eq:eta")}), página {page("eq:eta")}; reejecución en la sección {number("sec:trazabilidad_simulacion")}, página {reejecucion_page}; sección 5.1, página {integral_page}.',
 'A8.2':f'Ecuaciones ({number("eq:meng_paso")}) y ({number("eq:paso_integrado")}), páginas {page("eq:meng_paso")} y {page("eq:paso_integrado")}.',
 'A8.3':f'Tabla {number("tab:ablacion_integrada")}, página {page("tab:ablacion_integrada")}; Tabla {number("tab:ablacion_extension")}, página {page("tab:ablacion_extension")}.',
 'A8.4':f'Secciones 5.1--5.6; Figura {number("fig:campana_eficiencia")}, página {page("fig:campana_eficiencia")}; Figura {number("fig:campana_ablacion")}, página {page("fig:campana_ablacion")}; S2, tabla S2.1, página 2; S3.',
 'A8.5':f'Figura {number("fig:campana_trazas")}, página {page("fig:campana_trazas")}; sección 5.4, página {page("sec:campana_trazas")}.',
 'A8.6':f'Tablas {number("tab:energia_final")}, {number("tab:remotos")} y {number("tab:ablacion_integrada")}, página {page("tab:remotos")}.'
}
for filename,group in [('respuestas_menores.tex','minor'),('respuestas_recomendaciones.tex','other')]:
    p=R/'revision_editorial'/filename;s=p.read_text(encoding='utf-8')
    for q in entries:
        if (q['group']=='minor')!=(group=='minor'):continue
        prefix=('Observación menor '+q['id'][1:] if group=='minor' else q['id'])+'.'
        start=s.index('\\subsection*{'+prefix)
        end=s.find('\\subsection*{',start+1)
        if end<0:end=len(s)
        block=s[start:end]
        loc=re.search(r'(\\textbf\{Ubicación\.\} ).*?(\n\n)',block,flags=re.S)
        assert loc,q['id']
        block=block[:loc.start()]+loc[1]+evidence[q['id']]+loc[2]+block[loc.end():]
        q['evidence']=evidence[q['id']]
        m=re.search(r'\\textbf\{Respuesta\.\} (.*?)\n\n',block,flags=re.S)
        assert m,q['id'];q['response']=m[1]
        s=s[:start]+block+s[end:]
    write(str(p.relative_to(R)),s.rstrip())
write('revision_editorial/verificacion.json',json.dumps(entries,ensure_ascii=False,indent=2))
p=R/'revision_editorial/cuadro_verificacion.tex';s=p.read_text(encoding='utf-8')
first_minor=re.search(r'(?m)^[mM]1 & ',s)
assert first_minor, 'No se encontró la primera observación menor en el cuadro editorial'
start=first_minor.start();end=s.index('\\end{longtable}',start)
rows='\n'.join(f"{q['id'].lower() if q['group']=='minor' else q['id']} & {q['title']} & {q['state']} & {q['evidence']}\\\\[4pt]" for q in entries)+'\n'
write(str(p.relative_to(R)),s[:start]+rows+s[end:].rstrip())
print(f'Actualizadas las ubicaciones verificables de {len(pdf.pages)} páginas; metodología {method_range}.')
