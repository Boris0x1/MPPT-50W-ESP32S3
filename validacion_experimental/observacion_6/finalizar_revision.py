"""Resolve page locators and publish only the three Observation 6 PDFs."""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import re
import shutil
import sys
from pypdf import PdfReader

H = Path(__file__).resolve().parent
R = H.parents[1]
import sys
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import relativo as ruta_relativa_documento
B = R / '.build_campaign'
DOCS = ['main', 'Respuestas_observaciones', 'Suplemento_Incertidumbre']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def label(stem, key):
    aux = (B / (stem + '.aux')).read_text(encoding='utf-8')
    match = re.search(r'\\newlabel\{' + re.escape(key) + r'\}\{\{([^{}]+)\}\{([^{}]+)\}', aux)
    assert match, (stem, key)
    return match[1], int(match[2])


def locators():
    section, page = label('main', 'sec:gmpp_referencia_exp')
    number, table_page = label('main', 'tab:gmpp_sensibilidad')
    eq, eq_page = label('main', 'eq:gmpp_sens')
    sn, sp = label('Suplemento_Incertidumbre', 'sec:s3_obs6')
    lines = [r'\begin{itemize}',
             f'\\item Manuscrito, sección {section}, página {page}, ecuación ({eq}), página {eq_page}: procedimiento independiente del seguimiento y sensibilidad de los cocientes.',
             f'\\item Manuscrito, tabla {number}, página {table_page}: cinco perfiles con sensibilidad de las medias y de sus diferencias en puntos porcentuales.']
    for stem, key, description in [
        ('main', 'tab:remotos', 'valores numéricos de eficiencia final conservados'),
        ('main', 'fig:campana_iv', 'curvas I--V/P--V experimentales seleccionadas'),
        ('Suplemento_Incertidumbre', 'tab:s3_gmpp', 'quince máximos por ventana e incertidumbres originales'),
        ('Suplemento_Incertidumbre', 'tab:s3_bloques', '25 referencias de bloque enlazadas a las 175 corridas'),
        ('Suplemento_Incertidumbre', 'tab:s3_obs6_inst', 'ocho trazas con sensibilidad del cociente instantáneo y eficiencia final'),
        ('Suplemento_Incertidumbre', 'tab:s3_obs6_sim', 'sesgo equivalente y residuos de los excesos de simulación')]:
        n, p = label(stem, key)
        doc = 'Manuscrito' if stem == 'main' else 'Suplemento S3'
        kind = 'figura' if key.startswith('fig:') else 'tabla'
        lines.append(f'\\item {doc}, {kind} {n}, página {p}: {description}.')
    lines.append(f'\\item Suplemento S3, sección {sn}, página {sp}: análisis por ventanas, hipótesis comunes y específicas, alcance del barrido y dictamen de la Observación 6.')
    n, p = label('Suplemento_Incertidumbre', 'tab:s3_validacion_malla')
    lines.append(f'\\item Suplemento S3, tabla {n}, página {p}: ajuste local y escenarios combinados con la escala residual de F28.')
    n, p = label('Suplemento_Incertidumbre', 'tab:s3_escalado_fisico')
    lines.append(f'\\item Suplemento S3, tabla {n}, página {p}: verificación físico-analítica del escalado de M6.')
    n,p=label('main','fig:validacion_complementaria_M6')
    lines.append(f'\\item Manuscrito, figura {n}, página {p}: ajuste y predicción fuera de muestra de F29; paquete de 60 barridos posteriores, 6000 puntos y auditoría ponderada.')
    n,p=label('Suplemento_Incertidumbre','sec:s3_complementaria_M6')
    lines.append(f'\\item Suplemento S3, sección {n}, página {p}: factores ajustados, 60 LOO, 56 predicciones por anclaje y 24 asignaciones de sensibilidad, con límites de cobertura.')
    lines.append(r'\end{itemize}')
    (H / 'localizadores_respuesta_6.tex').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    # Update the end locator of section 5.6, keeping the Observation 5 body intact.
    five = R / 'validacion_experimental/observacion_5/localizadores_respuesta_5.tex'
    text = five.read_text(encoding='utf-8')
    old_section, start = label('main', 'sec:incertidumbre_exp')
    _, end = label('main', 'fin:incertidumbre_exp')
    text = re.sub(r'(\\item Manuscrito, sección )[^,]+(, páginas )\d+--\d+(: ecuaciones)',
                  lambda m: m[1] + old_section + m[2] + f'{start}--{end}' + m[3], text, count=1)
    five.write_text(text, encoding='utf-8')
    (H / 'localizadores_verificados.json').write_text(json.dumps({
        'main_section': [section, page], 'main_table': [number, table_page],
        'main_equation': [eq, eq_page], 'S3_section': [sn, sp],
        'S3_instantaneous_table': label('Suplemento_Incertidumbre', 'tab:s3_obs6_inst'),
        'S3_simulation_table': label('Suplemento_Incertidumbre', 'tab:s3_obs6_sim')},
        ensure_ascii=False, indent=2), encoding='utf-8')
    print('Observation 6 page, equation and table locators updated.')


def verify():
    baseline = json.loads((H / 'integridad_previa.json').read_text(encoding='utf-8'))
    for name, digest in baseline['protected'].items():
        assert sha(R / ruta_relativa_documento(name)) == digest, ('Protected scientific file changed', name)
    removals = {
        'main.tex': '\\input{secciones/04n_referencia_GMPP}\n',
        'Suplemento_Incertidumbre.tex': '\\input{validacion_experimental/observacion_6/referencia_GMPP_suplemento}\n',
    }
    for name, added_line in removals.items():
        original = (R / ruta_relativa_documento(name)).read_text(encoding='utf-8').replace(added_line, '')
        # Baseline hashes use native CRLF where present, so compare both encodings.
        options = [original.encode(), original.replace('\n', '\r\n').encode()]
        assert baseline['baseline_sources'][name] in [hashlib.sha256(s).hexdigest() for s in options], name
    previous = json.loads((R / 'validacion_experimental/observacion_5/integridad_revision_integral.json').read_text(encoding='utf-8'))
    response = (R / ruta_relativa_documento('Respuestas_observaciones.tex')).read_text(encoding='utf-8')
    for n in [1, 2, 3]:
        begin = rf'\section*{{Observación mayor {n}'
        end = rf'\section*{{Observación mayor {n+1}' if n < 3 else r'\input{validacion_experimental/observacion_5/respuesta_5}'
        body = response[response.index(begin):response.index(end)].strip()
        assert hashlib.sha256(body.encode()).hexdigest() == previous['responses_1_2_3_body_sha256'][str(n)]
    with ZipFile(R / 'ENTREGA_ESP32S3_MPPT.zip') as delivery:
        for name, digest in previous['protected_files'].items():
            path = R / ruta_relativa_documento(name)
            if path.exists():
                assert sha(path) == digest, name
            else:
                assert name.startswith('ENTREGA_ESP32S3_MPPT/'), name
                assert hashlib.sha256(delivery.read(name)).hexdigest() == digest, name
    report = json.loads((H / 'verificacion_referencia_GMPP.json').read_text(encoding='utf-8'))
    for name, digest in report['input_sha256'].items():
        assert sha(R / ruta_relativa_documento(name)) == digest
    documents = []
    for stem in DOCS:
        path = B / (stem + '.pdf')
        pdf = PdfReader(path)
        text = '\n'.join(p.extract_text() for p in pdf.pages)
        log = (B / (stem + '.log')).read_text(encoding='utf-8', errors='replace')
        assert 'Overfull' not in log and 'undefined' not in log.lower()
        assert '??' not in text and 'ESP32-C6' not in text
        documents.append(dict(document=stem, pages=len(pdf.pages), sha256=sha(path),
                              unresolved_references=0, overfull_warnings=0))
    for d in documents:
        shutil.copyfile(B / (d['document'] + '.pdf'), R / (ruta_relativa_documento(d['document'] + '.pdf')))
    responses_pdf = PdfReader(R / ruta_relativa_documento('Respuestas_observaciones.pdf'))
    response_start = next(i + 1 for i, p in enumerate(responses_pdf.pages)
                          if 'Observación mayor 6. Referencia GMPP' in p.extract_text())
    report.update(documents=documents, source_changes='Append Observation 6 sections and response; prior scientific sections unchanged',
                  original_csvs_unchanged=True, observation_1_2_3_5_preserved=True,
                  protected_controller_model_data_files=len(previous['protected_files']),
                  locators=json.loads((H / 'localizadores_verificados.json').read_text(encoding='utf-8')))
    report['response_6_pages'] = [response_start, len(responses_pdf.pages)]
    (H / 'verificacion_final.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    loc = report['locators']
    dictamen = f'''DICTAMEN TÉCNICO. OBSERVACIÓN MAYOR 6

ESTADO
Corregida para el procedimiento y las referencias documentadas.

REQUISITO 1. BARRIDOS INDEPENDIENTES POR VENTANA
El procedimiento aportado documenta barridos de cien puntos previos al
bloque de siete algoritmos, máximo de la curva completa y comprobación
posterior. La referencia se obtiene externamente al seguimiento MPPT.
Se verificaron 15 curvas completas de r=3 y el enlace de las 25 referencias
de bloque a las 175 corridas. Otros bloques conservan registros agregados.
Compartir la cadena de medida no impide esa independencia procedimental;
las covarianzas de medida se conservan en el presupuesto anterior.

REQUISITO 2. INCERTIDUMBRE DE REFERENCIA
Se reutiliza S3.2, página 4, y se entrega la tabla derivada de 15 ventanas.
U_G,ref=0,003 G, k=2, es la componente adoptada. Q_IV original conserva
su cobertura total sin asignar. El presupuesto físico permanece separado.

REQUISITO 3. SESGO Y SENSIBILIDAD
Se evalúan 35 medias, 20 contrastes y ocho series representativas.
La perturbación común da eta(b)=eta(0)/(1+b). Se incluyen desajustes
específicos como alternativa y se reutiliza la sensibilidad de malla.
No hay muestras experimentales superiores al 100% en las trazas aportadas.
Los dos excesos simulados publicados se conservan y se cuantifica el
sesgo equivalente y el residuo tras el test numérico de referencia.
La causa concreta de ese residuo no se identifica a partir de los resúmenes.

UBICACIÓN VERIFICADA
Manuscrito, sección {loc['main_section'][0]}, página {loc['main_section'][1]}.
Tabla {loc['main_table'][0]}, página {loc['main_table'][1]}; ecuación ({loc['main_equation'][0]}), página {loc['main_equation'][1]}.
Suplemento S3, sección {loc['S3_section'][0]}, página {loc['S3_section'][1]}.
Tablas {loc['S3_instantaneous_table'][0]} y {loc['S3_simulation_table'][0]}, página {loc['S3_instantaneous_table'][1]}.
Respuesta al evaluador, páginas {response_start}--{len(responses_pdf.pages)}.

INTEGRIDAD Y ALCANCE
Los cuatro CSV de campaña permanecen intactos. No se generaron mediciones
ni simulaciones. Las secciones científicas anteriores y las respuestas
1, 2, 3 y 5 conservan sus resultados. Los intervalos nuevos son sensibilidad
exclusiva a referencia, no IC ni incertidumbre instrumental total.
eta_inst identifica el cociente puntual; eta_f conserva la ventana final
de 170 ms para mantener la definición utilizada por los códigos originales.
Los archivos JSON contienen los hashes, las hipótesis y las verificaciones.
'''
    (H / 'DICTAMEN_OBSERVACION_6.txt').write_text(dictamen, encoding='utf-8')
    print(json.dumps({'documents': documents, 'observation_6_status': report['observation_6_status'],
                      'previous_observations_preserved': True}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'verify':
        verify()
    else:
        locators()
