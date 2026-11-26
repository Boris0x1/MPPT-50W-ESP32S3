"""Generate manuscript tables from actual simulations, without scientific dependencies."""
from pathlib import Path
import json, csv, hashlib, math

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

def read(name):
    return json.loads((HERE / name).read_text(encoding='utf-8'))

def fmt(value, places=3):
    return f'{value:.{places}f}'.replace('.', ',')

def main():
    status = read('estado.json')
    if status['estado'] != 'terminado':
        raise RuntimeError('Wait for the Simulink study to finish before generating final claims.')
    plan = read('protocolo.json')
    selection = read('seleccion_congelada.json')
    assert selection['protocolo_sha256'] == hashlib.sha256((HERE / 'protocolo.json').read_bytes()).hexdigest()
    rows = read('resultados.json')
    assert len(rows) == 38
    original = json.loads((ROOT / 'metricas.json').read_text(encoding='utf-8'))
    original = {(q['perfil'], q['variante']): q for q in original if q['etapa'] == 'final'}
    assert len(original) == 74
    for row in rows:
        file = (HERE / row['archivo']).resolve()
        assert file.is_file() and hashlib.sha256(file.read_bytes()).hexdigest() == row['sha256']
    chosen = selection['seleccion']
    selected = {(q['perfil'], q['variante']): q for q in rows
                if abs(q['paso'] - chosen[q['variante']]) < 1e-12}
    assert len(selected) == 20
    for algorithm in plan['controles']:
        for h in plan['pasos']:
            sample = [q['eta_E'] for q in rows if q['fase'] == 'ajuste'
                      and q['variante'] == algorithm and abs(q['paso'] - h) < 1e-12]
            assert len(sample) == 3
            mean = math.fsum(sample) / len(sample)
            score = next(q for q in selection['puntuaciones'] if q['control'] == algorithm and abs(q['paso'] - h) < 1e-12)
            assert abs(mean - score['media_eta_E']) < 1e-10
    with (HERE / 'resultados.csv').open('w', newline='', encoding='utf-8-sig') as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    names = {'E1_escalones_articulo': 'E1', 'E2_rampa20_articulo': 'E2',
             'E3_rampa50_articulo': 'E3', 'U2_rampa': 'U2', 'PSC_fuerte': 'PSC-F',
             'PSC_moderado': 'PSC-M', 'PSC_dinamico': 'PSC-D',
             'X1_escalones_y_carga': 'X1', 'X3_lobulo_remoto': 'X3',
             'X5_lobulos_secundarios': 'X5'}
    ordered = list(names)
    steps = r'''\begin{table}[!htbp]\centering\small
\caption{Media de $\eta_E$ en U2, PSC-M y X1 para la selección del paso. El mayor valor se marca en negrita en cada columna.}\label{tab:barrido_pasos}
\begin{tabular}{rrr}\toprule
Paso $h$ & P\&O (\%) & INC (\%)\\\midrule
'''
    for h in plan['pasos']:
        vals = []
        for alg in plan['controles']:
            score = next(q for q in selection['puntuaciones'] if q['control'] == alg and abs(q['paso'] - h) < 1e-12)
            text = fmt(score['media_eta_E'])
            if abs(chosen[alg] - h) < 1e-12:
                text = r'\textbf{' + text + '}'
            vals.append(text)
        steps += fmt(h) + ' & ' + ' & '.join(vals) + r'\\' + '\n'
    steps += '\\bottomrule\n\\end{tabular}\\end{table}\n'
    (HERE / 'tabla_barrido.tex').write_text(steps, encoding='utf-8')
    table = r'''\begin{table*}[!t]\centering\small
\caption{Eficiencia energética (\%) con el paso seleccionado $h^*$ por comparador. A identifica perfiles de ajuste; E, los siete perfiles restantes, conocidos previamente. El paso seleccionado es único por algoritmo y no se cambia por fila. Meng V/I, Sondeo y Combinación conservan sus ajustes originales.}\label{tab:pasos_evaluacion}
\setlength{\tabcolsep}{4pt}
\begin{tabular}{lrrrrrrr}\toprule
Perfil & P\&O$_{0,002}$ & P\&O$_{h^*}$ & INC$_{0,002}$ & INC$_{h^*}$ & Meng V/I & Sondeo & Combinación\\\midrule
'''
    for profile in ordered:
        vals = [original[profile, 'PO']['eta_E'], selected[profile, 'PO']['eta_E'],
                original[profile, 'INC']['eta_E'], selected[profile, 'INC']['eta_E'],
                original[profile, 'Meng_VI']['eta_E'], original[profile, 'Sondeo_base']['eta_E'],
                original[profile, 'Integrado']['eta_E']]
        role = 'A' if profile in plan['perfiles_ajuste'] else 'E'
        # Emphasize the largest selected-comparison value, excluding the two
        # historical fixed-step columns retained only as reference.
        top = max(vals[i] for i in [1, 3, 4, 5, 6])
        cells = [(r'\textbf{' + fmt(x) + '}') if i in [1, 3, 4, 5, 6] and abs(x - top) < 1e-9 else fmt(x)
                 for i, x in enumerate(vals)]
        table += names[profile] + ' (' + role + ') & ' + ' & '.join(cells) + r'\\' + '\n'
    table += '\\bottomrule\n\\end{tabular}\\end{table*}\n'
    (HERE / 'tabla_evaluacion.tex').write_text(table, encoding='utf-8')
    e1 = 'E1_escalones_articulo'
    delta_old = original[e1, 'Meng_VI']['eta_E'] - original[e1, 'PO']['eta_E']
    delta_new = original[e1, 'Meng_VI']['eta_E'] - selected[e1, 'PO']['eta_E']
    eval_profiles = plan['perfiles_evaluacion']
    wins_po = sum(original[p, 'Integrado']['eta_E'] > selected[p, 'PO']['eta_E'] + 1e-9 for p in eval_profiles)
    wins_inc = sum(original[p, 'Integrado']['eta_E'] > selected[p, 'INC']['eta_E'] + 1e-9 for p in eval_profiles)
    son_po = sum(original[p, 'Sondeo_base']['eta_E'] > selected[p, 'PO']['eta_E'] + 1e-9 for p in eval_profiles)
    son_inc = sum(original[p, 'Sondeo_base']['eta_E'] > selected[p, 'INC']['eta_E'] + 1e-9 for p in eval_profiles)
    new_files = list((HERE / 'datos').glob('*.mat'))
    text = r'\input{simulacion_unificada/revision_docente/tabla_barrido.tex}' + '\n'
    text += 'La media de ajuste selecciona $h=' + fmt(chosen['PO']) + '$ para P\\&O y $h=' + fmt(chosen['INC']) + '$ para INC (Tabla~\\ref{tab:barrido_pasos}). '
    text += 'La Tabla~\\ref{tab:pasos_evaluacion} aplica esos pasos a todo el banco. '
    text += f'El estudio adicional comprende 24 celdas de ajuste y catorce de evaluación. Se generan {len(new_files)} simulaciones nuevas, incluida la regresión de E1; las demás celdas reutilizan trazas originales con huella verificada.\n\n'
    text += r'\input{simulacion_unificada/revision_docente/tabla_evaluacion.tex}' + '\n'
    text += 'En E1, P\\&O pasa de ' + fmt(original[e1, 'PO']['eta_E']) + '\\% a ' + fmt(selected[e1, 'PO']['eta_E']) + '\\%, y el contraste Meng V/I menos P\\&O cambia de $+' + fmt(delta_old) + '$ a $' + ('+' if delta_new >= 0 else '-') + fmt(abs(delta_new)) + '$ puntos porcentuales. '
    text += 'Por tanto, la ventaja frente al paso de referencia no se interpreta como una propiedad independiente del ajuste del comparador.\n\n'
    text += 'La Combinación conserva en E1 un rango final de ' + fmt(1000 * original[e1, 'Integrado']['rizado_W']) + '\\,mW, frente a ' + fmt(1000 * selected[e1, 'PO']['rizado_W']) + '\\,mW de P\\&O seleccionado, con eficiencias de ' + fmt(original[e1, 'Integrado']['eta_E']) + '\\% y ' + fmt(selected[e1, 'PO']['eta_E']) + '\\%, respectivamente. El beneficio de estabilidad se presenta junto con su coste energético. '
    dynamic = 'PSC_dinamico'
    text += 'El ajuste por media tampoco mejora todas las filas: en PSC-D, P\\&O pasa de ' + fmt(original[dynamic, 'PO']['eta_E']) + '\\% a ' + fmt(selected[dynamic, 'PO']['eta_E']) + '\\%. Se conservan ambos valores para mostrar ese compromiso.\n\n'
    text += f'En los siete perfiles de evaluación, la Combinación captura más energía que P\\&O seleccionado en {wins_po}/7 casos y que INC seleccionado en {wins_inc}/7; Sondeo previo lo hace en {son_po}/7 y {son_inc}/7, respectivamente. '
    text += 'La ablación se conserva con sus parámetros comunes y sigue identificando los beneficios y costes condicionales de cada retirada. El rango de pasos es finito; si la selección alcanza su extremo superior, no demuestra que se haya encontrado el óptimo de esa familia. La comparación tampoco valida controladores globales no implementados ni generaliza fuera del banco.\n'
    (HERE / 'resultados_manuscrito.tex').write_text(text, encoding='utf-8')
    conclusion = 'El barrido de cuatro pasos y la selección con tres perfiles aportan una comparación más exigente que el único paso de referencia. En E1, P\\&O seleccionado obtiene ' + fmt(selected[e1, 'PO']['eta_E']) + '\\%, frente a ' + fmt(original[e1, 'Meng_VI']['eta_E']) + '\\% de Meng V/I. La Combinación supera a P\\&O seleccionado en ' + str(wins_po) + ' de siete perfiles de evaluación y a INC seleccionado en ' + str(wins_inc) + '. El resultado refuerza el alcance de integración y ablación: las ganancias dependen del mecanismo, del ajuste y del perfil.\n'
    (HERE / 'conclusion_ajuste.tex').write_text(conclusion, encoding='utf-8')
    summary = {'paso_PO': chosen['PO'], 'paso_INC': chosen['INC'], 'corridas_nuevas': len(new_files),
               'celdas_ajuste': 24, 'celdas_evaluacion': 14, 'E1_PO_original': original[e1, 'PO']['eta_E'],
               'E1_PO_seleccionado': selected[e1, 'PO']['eta_E'], 'E1_MengVI': original[e1, 'Meng_VI']['eta_E'],
               'delta_E1_original_pp': delta_old, 'delta_E1_ajustada_pp': delta_new,
               'combinacion_supera_PO_en_siete': wins_po, 'combinacion_supera_INC_en_siete': wins_inc,
               'sondeo_supera_PO_en_siete': son_po, 'sondeo_supera_INC_en_siete': son_inc}
    (HERE / 'resumen.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
    reply = 'Se evaluaron cuatro pasos idénticos para cada comparador y tres perfiles de ajuste. La media de eficiencia seleccionó $h=' + fmt(chosen['PO']) + '$ para P\\&O y $h=' + fmt(chosen['INC']) + '$ para INC. La selección se guardó antes de los siete perfiles restantes. '
    reply += f'Se completaron {len(new_files)} simulaciones nuevas, incluida la regresión del ejecutor, y se conservaron los datos originales. '
    reply += 'En E1, P\\&O seleccionado obtiene ' + fmt(selected[e1, 'PO']['eta_E']) + '\\%, frente a ' + fmt(original[e1, 'Meng_VI']['eta_E']) + '\\% de Meng V/I; se revisaron las afirmaciones para distinguir el ajuste de referencia y el seleccionado. '
    reply += f'La Combinación supera a P\\&O seleccionado en {wins_po} de los siete perfiles de evaluación y a INC seleccionado en {wins_inc}. El barrido y sus resultados quedan íntegros en las tablas del artículo y en el material complementario.\n'
    (HERE / 'resumen_respuesta.tex').write_text(reply, encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
