"""Reconstruct a budget-matched main comparison from existing frozen traces.

No MATLAB execution, controller editing, profile generation, or MAT rewriting.
The previous C+ version is selected by its archived selection manifest, never
by ranking its outcomes. The final C+ version remains a development result.
"""
from pathlib import Path
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
import zipfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parent
EXT = STUDY / 'mejora_control'
CLASSIC = STUDY / 'revision_docente'
NAMES = {'E1_escalones_articulo': 'E1', 'E2_rampa20_articulo': 'E2',
         'E3_rampa50_articulo': 'E3', 'U2_rampa': 'U2', 'PSC_fuerte': 'PSC-F',
         'PSC_moderado': 'PSC-M', 'PSC_dinamico': 'PSC-D',
         'X1_escalones_y_carga': 'X1', 'X3_lobulo_remoto': 'X3',
         'X5_lobulos_secundarios': 'X5'}
RECOMMENDATION = ('Add a baseline step sweep or a fair tuning protocol and report '
                  'comparative results under equivalent tuning budgets.')


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, data):
    Path(p).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def fmt(x, digits=3):
    return f'{x:.{digits}f}'.replace('.', ',')


def csv_write(path, rows):
    with Path(path).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build():
    plan = read(CLASSIC / 'protocolo.json')
    chosen = read(CLASSIC / 'seleccion_congelada.json')
    ext_plan = read(EXT / 'protocolo_diseno.json')
    frozen = read(EXT / 'seleccion_congelada.json')
    code_freeze = read(EXT / 'diseno_congelado.json')
    final_freeze = read(EXT / 'cierre_definitivo.json')
    audit = read(HERE / 'auditoria_original.json')
    assert audit['verificacion_correcta'] and audit['trazas_unicas'] == 158
    assert read(HERE / 'modelos_verificados.json')['correcta']
    assert chosen['protocolo_sha256'] == sha(CLASSIC / 'protocolo.json')
    assert frozen['protocolo_sha256'] == sha(EXT / 'protocolo_diseno.json')
    assert frozen['codigo_sha256'] == code_freeze['codigo_sha256'] == sha(EXT / 'mppt_extendido_50w.m')
    assert final_freeze['codigo_sha256']['Combinacion_ext'] == sha(EXT / 'mppt_combinacion_mejorada_50w.m')
    assert frozen['codigo_sha256'] != final_freeze['codigo_sha256']['Combinacion_ext']
    assert plan['perfiles_ajuste'] == ext_plan['ajuste']
    assert plan['perfiles_evaluacion'] == ext_plan['evaluacion']
    assert plan['pasos'] == [.001, .002, .004, .008]
    assert ext_plan['ganancias'] == [.008, .016, .024, .032]
    training = set(plan['perfiles_ajuste'])
    evaluation = set(plan['perfiles_evaluacion'])
    assert len(training) == 3 and len(evaluation) == 7 and not training & evaluation
    assert training | evaluation == set(NAMES)
    snapshots = {str(Path(q['archivo']).resolve()): q for q in audit['evidencias']}
    evidence = {}

    def verify(q, folder, parameter):
        path = (folder / q['archivo']).resolve()
        assert sha(path) == q['sha256']
        old = snapshots[str(path)]
        assert old['sha256'] == q['sha256'] and abs(old['eta_recalculada'] - q['eta_E']) < 1e-8
        assert old['codigo_archivado_igual_fuente']
        assert abs(old['config'][2] - parameter) < 1e-12
        algorithm = q.get('control', q.get('variante'))
        assert old['config'][10] == {'PO': 0, 'INC': 1, 'Meng_ext': 7, 'Combinacion_ext': 8}[algorithm]
        assert old['config'][4:9] == [.4, 0, .7, .02, 10]
        evidence[str(path)] = {'archivo': str(path.relative_to(ROOT)), 'sha256': q['sha256'],
                               'perfil': q['perfil'], 'eta_E': q['eta_E']}

    classic_rows = read(CLASSIC / 'resultados.json')
    gain_rows = read(EXT / 'ajuste.json')
    ext_test = read(EXT / 'evaluacion.json')
    final_rows = read(EXT / 'retorno_completo.json')
    budget = []
    selected = {}
    for algorithm in ['PO', 'INC', 'Meng_ext', 'Combinacion_ext']:
        is_classic = algorithm in ['PO', 'INC']
        param = 'paso' if is_classic else 'ganancia'
        candidates = plan['pasos'] if is_classic else ext_plan['ganancias']
        rows = classic_rows if is_classic else gain_rows
        control_key = 'variante' if is_classic else 'control'
        means = []
        for candidate in candidates:
            subset = [q for q in rows if q[control_key] == algorithm and abs(q[param] - candidate) < 1e-12
                      and (not is_classic or q['fase'] == 'ajuste')]
            assert len(subset) == 3 and {q['perfil'] for q in subset} == training
            for q in subset:
                verify(q, CLASSIC if is_classic else EXT, candidate)
            means.append(math.fsum(q['eta_E'] for q in subset) / 3)
        winner = next(v for v, score in zip(candidates, means) if score >= max(means) - 1e-9)
        selection = chosen if is_classic else frozen
        assert winner == selection['seleccion'][algorithm]
        selected[algorithm] = winner
        budget.append({'control': algorithm, 'codigo': plan['controlador_sha256'] if is_classic else frozen['codigo_sha256'],
                       'parametro': param, 'candidatos': candidates, 'perfiles': plan['perfiles_ajuste'],
                       'objetivo': 'Media aritmetica de eta_E, igual peso por perfil',
                       'celdas_seleccion': 12, 'seleccion': winner,
                       'medias_candidatos': means, 'seleccion_por_escenario': False})
    fixed = {(q['perfil'], q['variante']): q for q in classic_rows
             if q['paso'] == selected[q['variante']]}
    prior = {(q['perfil'], q['control']): q for q in gain_rows + ext_test
             if q['ganancia'] == selected[q['control']] and q['variante'] == 'Completo'}
    assert len(fixed) == 20 and len(prior) == 20
    for q in fixed.values(): verify(q, CLASSIC, q['paso'])
    for q in prior.values(): verify(q, EXT, q['ganancia'])
    assert len(evidence) == 76  # 48 tuning cells + 28 subsequent evaluation cells.
    for p in evaluation:
        for alg in ['PO', 'INC']:
            assert fixed[p, alg]['fase'] == 'evaluacion'
        for alg in ['Meng_ext', 'Combinacion_ext']:
            assert prior[p, alg]['etapa'] == 'evaluacion'
    final = {q['perfil']: q for q in final_rows}
    assert len(final) == 10
    for q in final.values(): verify(q, EXT, .024)
    raw_old = read(STUDY / 'metricas.json')
    old = {(q['perfil'], q['variante']): q for q in raw_old if q['etapa'] == 'final'}
    matrix, evolution, core = [], [], []
    for p, name in NAMES.items():
        values = [fixed[p, 'PO']['eta_E'], fixed[p, 'INC']['eta_E'], prior[p, 'Meng_ext']['eta_E'],
                  prior[p, 'Combinacion_ext']['eta_E'], final[p]['eta_E'],
                  old[p, 'PO']['eta_E'], old[p, 'INC']['eta_E'], old[p, 'Meng_VI']['eta_E'],
                  old[p, 'Sondeo_base']['eta_E'], old[p, 'Integrado']['eta_E']]
        matrix.append(values)
        phase = 'A' if p in training else 'E'
        core.append(dict(perfil=name, fase=phase, PO_h004=values[0], INC_h004=values[1],
                         Meng_mas=values[2], Combinacion_mas_previa=values[3]))
        evolution.append(dict(perfil=name, fase=phase, previa=values[3], final=values[4],
                              delta_retorno_pp=values[4] - values[3]))
    # All 99 numerical results from the old Table 9 are retained exactly.
    old_order = [5, 0, 6, 1, 7, 2, 8, 9, 4]
    assert all(all(abs(v[i] - old_v[j]) < 1e-12 for j, i in enumerate(old_order))
               for v, old_v in zip(matrix, audit['tabla9']))
    averages = [math.fsum(v[j] for v in matrix) / 10 for j in range(10)]
    eval_averages = [math.fsum(v[j] for p, v in zip(NAMES, matrix) if p in evaluation) / 7 for j in range(10)]
    assert all(abs(averages[i] - audit['medias_tabla9'][j]) < 1e-12 for j, i in enumerate(old_order))
    assert core[-1]['Combinacion_mas_previa'] < core[-1]['PO_h004']
    assert matrix[6][6] > matrix[6][2] and matrix[6][6] > matrix[6][4]  # PSC-D.
    r9 = read(EXT / 'reservado_final.json')
    profile = read(EXT / 'perfil_reservado_R9.json')
    assert profile['cierre_sha256'] == sha(EXT / 'cierre_definitivo.json')
    assert next(q['eta_E'] for q in r9 if q['control'] == 'Combinacion_ext') < next(q['eta_E'] for q in r9 if q['control'] == 'PO')
    for q in r9:
        assert sha(EXT / q['archivo']) == q['sha256']
    # The literal reviewer request is checked against the provided Word file.
    docx = Path('C:/Users/dbori/Downloads/OBSERVACIONES.docx')
    with zipfile.ZipFile(docx) as z:
        tree = ET.fromstring(z.read('word/document.xml'))
        text = ''.join(x.text or '' for x in tree.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t'))
    assert RECOMMENDATION in text
    for name, digest in read(HERE / 'protegidos_comparacion_controlada.json').items():
        assert sha(ROOT / name) == digest, name
    return dict(correcta=True, criterio_version='Codigo vinculado a la seleccion inicial archivada; no se elige por rendimiento.',
                controladores_principales=['PO', 'INC', 'Meng_ext', 'Combinacion_ext_previa'],
                presupuesto=budget, celdas_seleccion=48, celdas_posteriores=28,
                MAT_principales_unicos=76, perfiles_ajuste=plan['perfiles_ajuste'],
                perfiles_posteriores=plan['perfiles_evaluacion'], tabla=matrix, medias10=averages,
                medias7=eval_averages, comparacion_principal=core, evolucion=evolution,
                evidencia=list(evidence.values()), recomendacion_literal=RECOMMENDATION,
                documento_observaciones_sha256=sha(docx),
                presupuesto_equivalente_combinacion_final=False,
                equivalencia_afirmada='Solo ajuste escalar explicito de los cuatro controles de la comparacion principal.',
                perfiles_independientes_del_desarrollo=False, nuevas_simulaciones=0)


def table_tex(d):
    text = r'''\begin{table*}[!t]\centering
\fontsize{8.4}{10}\selectfont
\caption{Eficiencia energética (\%). A: tres perfiles de ajuste; E: siete perfiles posteriores a la selección inicial, ya conocidos. El grupo principal comparte cuatro candidatos y tres perfiles por control; $h^*=0{,}004$ y las ganancias son 0,032 para Meng V/I+ y 0,024 para Combinación+ previa. La versión final incorpora el retorno desarrollado con X5/X3 y se separa de esa atribución de presupuesto. Se resalta el máximo del grupo principal. Se conservan todas las referencias anteriores.}\label{tab:pasos_evaluacion}
\setlength{\tabcolsep}{2.2pt}
\begin{tabular}{lrrrrrrrrrr}\toprule
 & \multicolumn{4}{c}{Comparación principal: ajuste común} & Desarrollo & \multicolumn{5}{c}{Referencias conservadas}\\
\cmidrule(lr){2-5}\cmidrule(lr){6-6}\cmidrule(lr){7-11}
Perfil & P\&O$_{h^*}$ & INC$_{h^*}$ & \shortstack{Meng\\V/I+} & \shortstack{Combinación+\\previa} & \shortstack{Combinación+\\final} & P\&O$_{0,002}$ & INC$_{0,002}$ & \shortstack{Meng V/I\\réplica} & Sondeo & \shortstack{Combinación\\base}\\\midrule
'''
    for name, core, values in zip(NAMES.values(), d['comparacion_principal'], d['tabla']):
        top = max(values[:4])
        cells = [r'\textbf{' + fmt(v) + '}' if j < 4 and fmt(v) == fmt(top) else fmt(v)
                 for j, v in enumerate(values)]
        text += name + ' (' + core['fase'] + ') & ' + ' & '.join(cells) + r'\\' + '\n'
    for label, values in [('Media E', d['medias7']), ('Media 10', d['medias10'])]:
        cells = [r'\textbf{' + fmt(v) + '}' if j < 4 and fmt(v) == fmt(max(values[:4])) else fmt(v)
                 for j, v in enumerate(values)]
        text += r'\midrule ' + label + ' & ' + ' & '.join(cells) + r'\\' + '\n'
    return text + '\\bottomrule\n\\end{tabular}\\end{table*}\n'


def prose_tex(d):
    a = d['medias7']
    return (r'\input{simulacion_unificada/mejora_control/tabla_comparativa.tex}' + '\n'
        'La comparación principal de la Tabla~\\ref{tab:pasos_evaluacion} utiliza los códigos vinculados al cierre inicial: '
        'P\\&O e INC a $h=0{,}004$, Meng V/I+ a $\\kappa=0{,}032$ y Combinación+ previa a $\\kappa=0{,}024$. '
        'Cada control dispone de doce celdas de selección; la versión previa corresponde al cierre archivado.\n\n'
        'En los siete perfiles E, posteriores a esa selección, las medias son ' + fmt(a[0]) + '\\% para P\\&O, ' + fmt(a[1]) + '\\% para INC, '
        + fmt(a[2]) + '\\% para Meng V/I+ y ' + fmt(a[3]) + '\\% para Combinación+ previa. A identifica ajuste y la media de los diez describe el banco. E comprende perfiles conocidos, sin validación externa ciega.\n\n'
        'El desarrollo posterior del retorno cambia la media de Combinación+ sobre los mismos diez perfiles de '
        + fmt(d['medias10'][3]) + '\\% a ' + fmt(d['medias10'][4]) + '\\%. En X5, la versión previa obtiene 98,590\\%, por debajo de 98,795\\% de P\\&O seleccionado; la final alcanza 98,802\\%. '
        'El recuento final de diez casos favorables pertenece al desarrollo, sin evaluación independiente ni presupuesto completo equiparado.\n\n'
        'En PSC-D, INC a 0,002 conserva 95,054\\%, por encima de las extensiones. Sondeo previo mantiene los mejores resultados de X1 y X3 entre las referencias.\n\n'
        'Las curvas y la ablación siguientes corresponden a Combinación+ final. En E1 obtiene 95,933\\%, con rango de 1,155\\,mW, frente a 92,847\\% y 394,108\\,mW de P\\&O seleccionado; Meng V/I+ obtiene 96,300\\% y 11,036\\,mW. '
        'En X1, la combinación final pasa de 80,827\\% de la base a 87,826\\%, y su rango de 6,563 a 0,185\\,mW. Son resultados de desarrollo y no una ventaja general en todas las métricas.\n')


def report_md(d):
    a, b = d['medias7'], d['medias10']
    closure_path = HERE / 'cierre_comparacion_controlada.json'
    status = 'Comparación de datos verificada; publicación documental pendiente.'
    if closure_path.exists():
        closure = read(closure_path)
        if all(sha(ROOT / q['archivo']) == q['sha256'] for q in closure['PDF']):
            status = closure['estado'] + ' en el alcance de la comparación principal con ajuste escalar común.'
    out = ['# Comparación controlada para la Observación mayor 2', '',
        '**Estado:** ' + status, '',
        'La alternativa correctiva se resuelve reorganizando la comparación principal; no se rediseñó ni se simuló ningún algoritmo. Combinación+ final, su retorno y todos los datos anteriores se conservan.', '',
        'La comparación de presupuesto común se limita a P&O, INC, Meng V/I+ y Combinación+ **previa al retorno acelerado**. No se atribuye el mismo presupuesto de desarrollo a la versión final.', '',
        'La recomendación literal del apartado 5, observación mayor 2, es:', '',
        '> ' + RECOMMENDATION, '',
        'El dictamen anterior sobre la versión final no se revoca: su desarrollo del retorno sigue sin un presupuesto total equiparado. La corrección consiste en reconstruir una comparación principal distinta, usando el cierre inicial ya archivado y el mismo presupuesto escalar. La final queda separada como evolución de desarrollo y se conservan sus comprobaciones posteriores.', '',
        '## Regla de reconstrucción y ausencia de selección por resultados', '',
        'La versión previa es exactamente la vinculada a `mejora_control/seleccion_congelada.json`, con código SHA-256 `6fb54ca0c6caa40a921162131cbf3ee5a48a5c19ce650d8a9c11e804e07dc257`, modo 8 y ganancia 0,024. Combinación base es la integración de referencia y no debe confundirse con esta versión previa de Combinación+. La regla usa el cierre existente, no el resultado de los perfiles. Se utilizan todos los tres perfiles A y todos los siete perfiles E declarados en los dos protocolos originales. No se elimina PSC-D, X5 ni ninguna pérdida.', '',
        '## Presupuesto comprobado', '',
        '| Control principal | Parámetro | Candidatos | Ajuste | Celdas | Selección única |',
        '|---|---|---|---|---:|---:|',
        '| P&O | h | 0,001; 0,002; 0,004; 0,008 | U2, PSC-M, X1 | 12 | 0,004 |',
        '| INC | h | Los mismos | Los mismos | 12 | 0,004 |',
        '| Meng V/I+ | κ | 0,008; 0,016; 0,024; 0,032 | Los mismos | 12 | 0,032 |',
        '| Combinación+ previa | κ | Los mismos | Los mismos | 12 | 0,024 |', '',
        'Hay 48 celdas de selección y 28 celdas posteriores (cuatro controles por siete perfiles), respaldadas por 76 MAT únicos ya existentes y por la auditoría anterior de sus energías. Todos los candidatos y celdas se incluyen. Reutilizar un MAT verificado no añade un candidato ni cambia el presupuesto. Las regresiones comprueban el ejecutor; no son oportunidades adicionales de selección.', '',
        'El objetivo es la media aritmética de ηE con igual peso por perfil; se conserva un escalar por controlador, con la misma planta, adquisición y condiciones iniciales. La equivalencia es de ajuste escalar condicionado al código congelado. No es igualdad del desarrollo histórico completo, de complejidad, ni garantía de que los rangos discretos contengan un óptimo global.', '',
        '## Resultados de la comparación principal', '',
        '| Conjunto | P&O | INC | Meng V/I+ | Combinación+ previa |',
        '|---|---:|---:|---:|---:|',
        '| Siete perfiles E, posteriores a la selección | ' + ' | '.join(fmt(v, 6) for v in a[:4]) + ' |',
        '| Diez perfiles, descripción del banco | ' + ' | '.join(fmt(v, 6) for v in b[:4]) + ' |', '',
        'Los perfiles E son E1, E2, E3, PSC-F, PSC-D, X3 y X5. Ya eran conocidos y no son una validación externa ciega. Se los separa porque no intervienen en el criterio de selección escalar de estas cuatro implementaciones. La media de los diez incluye los tres perfiles de ajuste y se conserva con ese alcance.', '',
        '## Versiones, perfiles de desarrollo y cierres', '',
        '| Etapa | Evidencia de desarrollo o selección | Evaluación posterior admisible |',
        '|---|---|---|',
        '| P&O/INC | Barrido de cuatro pasos en U2, PSC-M, X1; selección congelada | Siete perfiles E con el paso único; banco conocido |',
        '| Meng V/I+ y Combinación+ previa | Cuatro pilotos documentados en U2/X1; cierre de código; cuatro ganancias en U2/PSC-M/X1 | Los siete E con ese código y ganancia; no independencia histórica de los perfiles |',
        '| Retorno de Combinación+ final | X5 motivó la modificación; X3 descartó el retorno acelerado en ambas direcciones; se ensayó la regla direccional y se repitieron los diez perfiles | Las diez ejecuciones finales describen desarrollo; no son una prueba independiente |',
        '| Cierre final y R9 | Cierre con hash del código y ganancias; R9 conserva ese hash y una única semilla/perfil | Cuatro controles congelados en R9, sin reajuste; un único caso adicional |',
        '| Sensibilidad posterior de la ganancia final | Doce celdas en U2/PSC-M/X1 y una regresión; mejor κ sigue en 0,024 | Comprobación descriptiva posterior, no selección prospectiva ni igualación del desarrollo del retorno |', '',
        'Se documentan los perfiles comprobables; no se afirma que fueran las únicas fuentes de información usadas en decisiones históricas. En particular, los diez escenarios ya existían antes del desarrollo de la versión final. La igualdad de la fecha archivada del cierre y del perfil R9 no se presenta como prueba cronológica independiente: la dependencia verificable es que R9 incluye la huella del cierre y el ejecutor comprueba código y ganancias.', '',
        '## Evolución conservada, con resultados adversos', '',
        '| Perfil | C+ previa (%) | C+ final (%) | Cambio (pp) |',
        '|---|---:|---:|---:|']
    for q in d['evolucion']:
        out.append('| ' + q['perfil'] + ' | ' + ' | '.join(fmt(q[k], 6) for k in ['previa', 'final', 'delta_retorno_pp']) + ' |')
    out += ['', 'La media de los diez cambia de ' + fmt(b[3], 6) + ' % a ' + fmt(b[4], 6) + ' % (' + fmt(b[4] - b[3], 6) + ' pp). El efecto del retorno es desfavorable en PSC-M y X3 y favorable en PSC-F y X5. No se atribuye un efecto idéntico en todos los perfiles.', '',
        'En X5, C+ previa queda por debajo de los clásicos seleccionados; la final obtiene una ventaja nominal pequeña. En PSC-D se conserva INC a 0,002 por encima de las extensiones. R9 conserva la pérdida de C+ final frente a ambos clásicos y su limitación de recuperación. No hay una ejecución de C+ previa en R9; no se inventa ni se extrapola ese dato.', '',
        '## Cumplimiento y alcance', '',
        'Existe una comparación principal con presupuesto explícito equivalente que responde a la alternativa original del evaluador. La modificación posterior del retorno queda fuera de esa atribución y se presenta como evolución de desarrollo. Este cierre delimitado no certifica un presupuesto total equivalente para C+ final; tampoco exige ni demuestra superioridad universal.', '',
        'No hacen falta simulaciones nuevas para la corrección mediante esta separación: **cero ejecuciones nuevas**. La necesidad de justificar la variante final se atiende con su presentación diferenciada y con R9 como comprobación adicional, sin convertirlo en selección o validación de generalización.', '',
        '## Mínimo opcional para fortalecer una evaluación futura de la versión final', '',
        'No se ejecuta este plan. Si se desea una comparación adicional realmente posterior a esta revisión, el mínimo es un perfil nuevo prefijado y cuatro simulaciones de P&O, INC, Meng V/I+ y C+ final. Incluir C+ previa requeriría una quinta simulación. Una sola condición sólo aporta una comprobación adicional; no prueba generalización ni equivalencia retrospectiva del desarrollo.', '',
        'El protocolo común debe congelar antes del perfil los hashes de código/modelo y los parámetros, mantener presupuesto adicional de ajuste igual a cero, registrar dominio y semilla una sola vez y ejecutar todos los controles sobre el mismo perfil y condiciones. No se descartan ni se vuelven a sortear perfiles según sus resultados. ηE según la ecuación (10) es la métrica primaria; recuperación y oscilación son secundarias. Cualquier cambio posterior del código obliga a identificar otra versión y no reutilizar ese caso como evaluación independiente.', '',
        '## Reproducción sin simulaciones', '',
        '`comparacion_controlada.py` comprueba huellas y selección, reconstruye la tabla y los CSV y conserva la proyección completa de los 99 valores de la Tabla 9 anterior. No invoca MATLAB ni modifica MAT o controladores. `comparacion_principal.csv` contiene las cuatro columnas principales; `evolucion_retorno.csv` conserva las dos versiones por perfil; `comparacion_controlada.json` contiene los cierres y la evidencia.', '',
        '## Ubicaciones verificadas y fuentes modificadas', '',
        '- Manuscrito, página 5: secciones 3.3 y 3.5, selección, presupuesto y cronología de versiones.',
        '- Página 6: sección 4.5, comparación principal y evolución posterior.',
        '- Página 7: Tabla 8, sensibilidad de los clásicos. Página 8: Tabla 9, grupos, A/E, dos versiones y ambas medias.',
        '- Las interpretaciones correspondientes se actualizaron también en resumen, discusión y conclusiones; se conserva el artículo de 13 páginas.',
        '- Respuestas, página 2: observación mayor 2, respuesta, evidencias y estado. Los textos de las observaciones 1 y 3 se conservan literalmente, con sus referencias aún vigentes.', '',
        'Fuentes del manuscrito: `main.tex`, `secciones/03_configuracion_validacion.tex`, `secciones/04_resultados.tex` (pie de figura y fila de evidencia), `secciones/05_discusion.tex` y `secciones/06_conclusiones.tex`. Fragmentos: `mejora_control/tabla_comparativa.tex` y `mejora_control/resultados_manuscrito.tex`. El generador `mejora_control/preparar_tablas_mejora.py` llama a esta reconstrucción para conservar la separación al regenerar las tablas. Se actualizan la fuente de respuestas y los índices de entrega. Los controladores, modelos y MAT permanecen intactos.', '',
        'Los verificadores de `revision_mayor2` reconocen la tabla de diez columnas y comprueban las respuestas 1 y 3 por huella de sus secciones. El informe anterior se conserva en el respaldo `antes_comparacion_controlada_20261113.zip`.']
    return '\n'.join(out) + '\n'


def generar():
    d = build()
    save(HERE / 'comparacion_controlada.json', d)
    csv_write(HERE / 'comparacion_principal.csv', d['comparacion_principal'])
    csv_write(HERE / 'evolucion_retorno.csv', d['evolucion'])
    (EXT / 'tabla_comparativa.tex').write_text(table_tex(d), encoding='utf-8')
    (EXT / 'resultados_manuscrito.tex').write_text(prose_tex(d), encoding='utf-8')
    (HERE / 'DICTAMEN_COMPARACION_CONTROLADA.md').write_text(report_md(d), encoding='utf-8')
    print(json.dumps({k: d[k] for k in ['correcta', 'celdas_seleccion', 'celdas_posteriores', 'MAT_principales_unicos', 'medias7', 'medias10', 'nuevas_simulaciones']}, ensure_ascii=False))


if __name__ == '__main__':
    generar()
