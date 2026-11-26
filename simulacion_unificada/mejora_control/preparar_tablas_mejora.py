"""Generate comparisons from verified, frozen-parameter Simulink results."""
from pathlib import Path
import json, csv, hashlib, math

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent

def read(path):
    value = json.loads(Path(path).read_text(encoding='utf-8'))
    return value

def rows(name):
    value = read(HERE / name)
    return value if isinstance(value, list) else [value]

def fmt(x, n=3):
    if abs(x)<.5*10**(-n):x=0.0
    return f'{x:.{n}f}'.replace('.', ',')

def main():
    assert read(HERE / 'verificacion_final.json')['correcta']
    frozen = read(HERE / 'seleccion_congelada.json')
    assert frozen['codigo_sha256'] == hashlib.sha256((HERE / 'mppt_extendido_50w.m').read_bytes()).hexdigest()
    plan = read(HERE / 'protocolo_diseno.json')
    closed = read(HERE / 'cierre_definitivo.json')
    assert closed['codigo_sha256']['Combinacion_ext'] == hashlib.sha256((HERE / 'mppt_combinacion_mejorada_50w.m').read_bytes()).hexdigest()
    train, test = rows('ajuste.json'), rows('evaluacion.json')
    combined = rows('retorno_completo.json')
    ablations = rows('ablacion_meng.json') + rows('retorno_ablacion.json')
    reserved = rows('reservado_final.json')
    assert len(train) == 24 and len(test) == 14 and len(reserved) == 4
    assert len(ablations) == 15 and len(combined) == 10
    old = {(q['perfil'], q['variante']): q for q in read(STUDY / 'metricas.json') if q['etapa'] == 'final'}
    fixed = {(q['perfil'], q['variante']): q for q in read(STUDY / 'revision_docente/resultados.json') if abs(q['paso'] - .004) < 1e-12}
    full = {(q['perfil'], q['control']): q for q in train + test
            if q['control'] == 'Meng_ext' and q['variante'] == 'Completo' and abs(q['ganancia'] - frozen['seleccion'][q['control']]) < 1e-12}
    full.update({(q['perfil'], q['control']): q for q in combined})
    assert len(full) == 20
    sensitivity=rows('sensibilidad_final.json')
    assert len(sensitivity)==2 and read(HERE/'verificacion_sensibilidad.json')['correcta']
    all_rows = train + test + combined + ablations + reserved + [dict(etapa='sensibilidad',variante='Completo',**q) for q in sensitivity]
    for q in all_rows:
        f = HERE / q['archivo']
        assert hashlib.sha256(f.read_bytes()).hexdigest() == q['sha256']
    fields = list(dict.fromkeys(k for q in all_rows for k in q))
    with (HERE / 'resultados_completos.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(all_rows)

    names = {'E1_escalones_articulo': 'E1', 'E2_rampa20_articulo': 'E2', 'E3_rampa50_articulo': 'E3',
             'U2_rampa': 'U2', 'PSC_fuerte': 'PSC-F', 'PSC_moderado': 'PSC-M', 'PSC_dinamico': 'PSC-D',
             'X1_escalones_y_carga': 'X1', 'X3_lobulo_remoto': 'X3', 'X5_lobulos_secundarios': 'X5'}
    profiles = list(names)
    table = r'''\begin{table*}[!t]\centering\small
\caption{Eficiencia energética (\%) con paso eléctrico de \SI{2}{\micro\second}. $h^*=0{,}004$ es el paso único seleccionado para P\&O e INC. Meng V/I es la réplica; el signo $+$ identifica las extensiones propias, con una ganancia por controlador. Los diez perfiles son desarrollo de Combinación+ final. Se resalta el máximo de cada fila y se conservan los clásicos a 0,002. La media da igual peso a cada perfil.}\label{tab:pasos_evaluacion}
\setlength{\tabcolsep}{3pt}
\begin{tabular}{lrrrrrrrrr}\toprule
Perfil & P\&O$_{0,002}$ & P\&O$_{h^*}$ & INC$_{0,002}$ & INC$_{h^*}$ & \shortstack{Meng V/I\\réplica} & Meng V/I+ & Sondeo & \shortstack{Combinación\\base} & Combinación+\\\midrule
'''
    matrix=[]
    for p in profiles:
        values = [old[p, 'PO']['eta_E'], fixed[p, 'PO']['eta_E'], old[p, 'INC']['eta_E'], fixed[p, 'INC']['eta_E'],
                  old[p, 'Meng_VI']['eta_E'], full[p, 'Meng_ext']['eta_E'], old[p, 'Sondeo_base']['eta_E'],
                  old[p, 'Integrado']['eta_E'], full[p, 'Combinacion_ext']['eta_E']]
        matrix.append(values)
        top = max(values)
        cells = [r'\textbf{' + fmt(v) + '}' if fmt(v) == fmt(top) else fmt(v) for v in values]
        table += names[p] + ' & ' + ' & '.join(cells) + r'\\' + '\n'
    means=[math.fsum(row[j] for row in matrix)/len(matrix) for j in range(9)]
    cells=[r'\textbf{'+fmt(v)+'}' if fmt(v)==fmt(max(means)) else fmt(v) for v in means]
    table += r'\midrule Media & '+' & '.join(cells)+r'\\'+'\n'
    table += '\\bottomrule\n\\end{tabular}\\end{table*}\n'
    (HERE / 'tabla_comparativa.tex').write_text(table, encoding='utf-8')

    scores = r'''\begin{tabular}{rrrr}\toprule
$\kappa$ & Meng V/I+ & Combinación+ & Criterio\\\midrule
'''
    for gain in plan['ganancias']:
        vals = [next(q['media_eta_E'] for q in frozen['puntuaciones'] if q['control'] == a and abs(q['ganancia'] - gain) < 1e-12)
                for a in ['Meng_ext', 'Combinacion_ext']]
        scores += fmt(gain) + ' & ' + ' & '.join(fmt(v) for v in vals) + r' & Media de tres perfiles\\' + '\n'
    scores += '\\bottomrule\n\\end{tabular}\n'
    (HERE / 'tabla_seleccion.tex').write_text(scores, encoding='utf-8')

    ab = r'''\begin{table*}[!t]\centering\small
\caption{Ablación de las extensiones. $\Delta E=E_{variante}-E_{completo}$: un valor positivo favorece la retirada. El paso fijo es 0,004. El rango usa potencia sin promediar y $N$ cuenta exploraciones antes del fin. La retirada del sondeo conserva auditorías completas y recuperación.}\label{tab:ablacion_extension}
\setlength{\tabcolsep}{4pt}
\begin{tabular}{lllrrrr}\toprule
Control & Perfil & Variante & $\eta_E$ (\%) & $\Delta E$ (J) & Rango (mW) & $N$\\\midrule
'''
    labels = {'Completo': 'Completo', 'Sin_memoria': 'Sin memoria', 'Paso_fijo': 'Sin adaptación',
              'Sin_sondeo': 'Sin sondeo', 'Sin_memoria_adaptacion': 'Sin memoria ni adaptación',
              'Retorno_original_regresion': 'Sin retorno acelerado'}
    for algorithm, title in [('Meng_ext', 'Meng V/I+'), ('Combinacion_ext', 'Combinación+')]:
        cases = ['U2_rampa', 'X1_escalones_y_carga'] if algorithm == 'Meng_ext' else ['U2_rampa', 'X1_escalones_y_carga', 'X3_lobulo_remoto', 'X5_lobulos_secundarios']
        for p in cases:
            base = full[p, algorithm]
            subset = [base] + [q for q in ablations if q['perfil'] == p and q['control'] == algorithm]
            for q in subset:
                ab += ' & '.join([title, names[p], labels[q['variante']], fmt(q['eta_E']),
                                  fmt(q['energia_J'] - base['energia_J']), fmt(q['rizado_W'] * 1000), str(q['exploraciones'])]) + r'\\' + '\n'
            ab += r'\addlinespace[2pt]' + '\n'
    ab += '\\bottomrule\n\\end{tabular}\\end{table*}\n'
    (HERE / 'tabla_ablacion.tex').write_text(ab, encoding='utf-8')

    summary = {'ganancias': frozen['seleccion'], 'codigo_sha256': closed['codigo_sha256'],
               'simulaciones_nuevas_unicas': len({q['archivo'] for q in all_rows}), 'celdas_ajuste': 24,
               'celdas_evaluacion_version_previa': 14, 'celdas_combinacion_final_desarrollo': 10,
               'celdas_ablacion': len(ablations), 'celdas_reservadas': 4, 'celdas_sensibilidad':2, 'metodos': {}}
    for a, previous in [('Meng_ext', 'Meng_VI'), ('Combinacion_ext', 'Integrado')]:
        subset = [full[p, a] for p in profiles]
        v = [q['eta_E'] for q in subset]
        delta = [full[p, a]['eta_E'] - max(fixed[p, 'PO']['eta_E'], fixed[p, 'INC']['eta_E']) for p in profiles]
        summary['metodos'][a] = {'media_diez': math.fsum(v) / 10,
            'media_siete': math.fsum(full[p, a]['eta_E'] for p in plan['evaluacion']) / 7,
            'media_previa': math.fsum(old[p, previous]['eta_E'] for p in profiles) / 10,
            'media_PO_seleccionado': math.fsum(fixed[p, 'PO']['eta_E'] for p in profiles) / 10,
            'media_INC_seleccionado': math.fsum(fixed[p, 'INC']['eta_E'] for p in profiles) / 10,
            'supera_ambos_seleccionados_mas_001pp': sum(x > .01 for x in delta),
            'supera_ambos_seleccionados': sum(x > 1e-8 for x in delta),
            'min_delta_seleccionados_pp': min(delta),
            'casos_perdida_mayor_001pp': [names[p] for p, x in zip(profiles, delta) if x < -.01],
            'ganancia_media_vs_previa_pp': math.fsum(v) / 10 - math.fsum(old[p, previous]['eta_E'] for p in profiles) / 10}
    summary['reservado'] = reserved
    summary['sensibilidad']=read(HERE/'verificacion_sensibilidad.json')
    x3_without=next(q for q in ablations if q['control']=='Combinacion_ext' and q['perfil']=='X3_lobulo_remoto' and q['variante']=='Sin_sondeo')
    summary['ablacion_sondeo_X3']={'completo_eta':full['X3_lobulo_remoto','Combinacion_ext']['eta_E'],
                                  'sin_sondeo_eta':x3_without['eta_E']}
    x5_without=next(q for q in ablations if q['control']=='Combinacion_ext' and q['perfil']=='X5_lobulos_secundarios' and q['variante']=='Sin_sondeo')
    summary['ablacion_sondeo_X5']={'completo_eta':full['X5_lobulos_secundarios','Combinacion_ext']['eta_E'],
                                  'sin_sondeo_eta':x5_without['eta_E']}
    (HERE / 'resumen_final.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')

    text = r'\input{simulacion_unificada/mejora_control/tabla_comparativa.tex}' + '\n'
    gm=fmt(frozen['seleccion']['Meng_ext']).replace(',','{,}')
    gc=fmt(frozen['seleccion']['Combinacion_ext']).replace(',','{,}')
    text += 'La Tabla~\\ref{tab:pasos_evaluacion} conserva la réplica y los comparadores e incorpora ambas extensiones. El barrido selecciona $\\kappa=' + gm + '$ para Meng V/I+ y $\\kappa=' + gc + '$ para la versión previa de Combinación+. La versión final hereda 0,024; las ganancias se mantienen en todos los perfiles y ablaciones.\n\n'
    text += 'El barrido de la combinación corresponde a su versión previa; tras observar X5 se acelera únicamente el retorno a una referencia ya medida, conservando su ganancia. Por ello los diez perfiles de la versión final se presentan como desarrollo. R9 se utiliza como comprobación adicional, fuera de la media del banco principal.\n\n'
    for a, title in [('Meng_ext', 'Meng V/I+'), ('Combinacion_ext', 'Combinación+')]:
        z = summary['metodos'][a]
        text += title + ' obtiene una media de ' + fmt(z['media_diez']) + '\\%, frente a ' + fmt(z['media_previa']) + '\\% de su versión previa. Supera numéricamente a ambos comparadores seleccionados en ' + str(z['supera_ambos_seleccionados']) + ' de diez perfiles; en ' + str(z['supera_ambos_seleccionados_mas_001pp']) + ' el margen es mayor que 0,01 puntos porcentuales. '
        if z['casos_perdida_mayor_001pp']:
            text += 'Los casos que quedan por debajo de alguno de ellos son ' + ', '.join(z['casos_perdida_mayor_001pp']) + '. '
        text += '\n\n'
    text += 'Las medias de P\\&O e INC seleccionados son ' + fmt(summary['metodos']['Meng_ext']['media_PO_seleccionado']) + '\\% y ' + fmt(summary['metodos']['Meng_ext']['media_INC_seleccionado']) + '\\%. Los recuentos y el umbral de 0,01 puntos son descriptivos del banco finito: no representan significancia estadística ni dominancia universal.\n\n'
    p = 'PSC_dinamico'
    text += 'La mejora frente a los pasos seleccionados no equivale a superar todos los ajustes clásicos: en PSC-D, INC con paso 0,002 alcanza ' + fmt(old[p, 'INC']['eta_E']) + '\\%, frente a ' + fmt(full[p, 'Meng_ext']['eta_E']) + '\\% de Meng V/I+ y ' + fmt(full[p, 'Combinacion_ext']['eta_E']) + '\\% de Combinación+. Esta excepción se mantiene visible en la tabla.\n\n'
    e1 = 'E1_escalones_articulo'
    text += 'En E1, las eficiencias de Meng V/I+ y Combinación+ son ' + fmt(full[e1, 'Meng_ext']['eta_E']) + '\\% y ' + fmt(full[e1, 'Combinacion_ext']['eta_E']) + '\\%, frente a ' + fmt(fixed[e1, 'PO']['eta_E']) + '\\% de P\\&O seleccionado. Sus rangos finales son ' + fmt(full[e1, 'Meng_ext']['rizado_W'] * 1000) + '\\,mW y ' + fmt(full[e1, 'Combinacion_ext']['rizado_W'] * 1000) + '\\,mW, frente a ' + fmt(fixed[e1, 'PO']['rizado_W'] * 1000) + '\\,mW de ese comparador. Se informa conjuntamente energía y rango, sin presentar una métrica como sustituto de la otra.\n'
    x1='X1_escalones_y_carga'
    text += '\nEn X1, Combinación+ eleva la eficiencia de ' + fmt(old[x1,'Integrado']['eta_E']) + '\\% de la integración base a ' + fmt(full[x1,'Combinacion_ext']['eta_E']) + '\\%, mientras su rango final disminuye de ' + fmt(old[x1,'Integrado']['rizado_W']*1000) + '\\,mW a ' + fmt(full[x1,'Combinacion_ext']['rizado_W']*1000) + '\\,mW. En este perfil mejoran simultáneamente energía y rango; ello no implica que ocurra en todas las métricas y perfiles.\n'
    (HERE / 'resultados_manuscrito.tex').write_text(text, encoding='utf-8')

    probe_text = r'\input{simulacion_unificada/mejora_control/tabla_ablacion.tex}' + '\n'
    for p in ['U2_rampa', 'X1_escalones_y_carga', 'X3_lobulo_remoto', 'X5_lobulos_secundarios']:
        base = full[p, 'Combinacion_ext']
        q = next(v for v in ablations if v['perfil'] == p and v['control'] == 'Combinacion_ext' and v['variante'] == 'Sin_sondeo')
        gain = base['energia_J'] - q['energia_J']
        if abs(gain)<.0005:
            probe_text += 'En ' + names[p] + ', mantener el sondeo no cambia la energía a la precisión mostrada; ambas variantes alcanzan ' + fmt(base['eta_E']) + '\\%. '
        else:
            probe_text += 'En ' + names[p] + ', mantener el sondeo cambia la energía en $' + ('+' if gain >= 0 else '-') + fmt(abs(gain)) + '$\\,J y la eficiencia de ' + fmt(q['eta_E']) + '\\% a ' + fmt(base['eta_E']) + '\\%. '
    probe_text += '\n\n'
    for p in ['U2_rampa', 'X1_escalones_y_carga']:
        variants = {q['variante']: q for q in ablations if q['perfil'] == p and q['control'] == 'Combinacion_ext'}
        contrast = full[p, 'Combinacion_ext']['eta_E'] - variants['Paso_fijo']['eta_E'] - variants['Sin_memoria']['eta_E'] + variants['Sin_memoria_adaptacion']['eta_E']
        probe_text += 'El contraste factorial de memoria y adaptación es ' + fmt(contrast) + ' puntos porcentuales en ' + names[p] + '. '
    probe_text += 'Las diferencias son deterministas y condicionales; no constituyen un contraste de significancia estadística ni contribuciones aditivas independientes.\n'
    nm=next(q for q in ablations if q['perfil']=='X1_escalones_y_carga' and q['control']=='Combinacion_ext' and q['variante']=='Sin_memoria')
    fc=full['X1_escalones_y_carga','Combinacion_ext']
    probe_text += 'En X1, retirar memoria cambia la eficiencia de ' + fmt(fc['eta_E']) + '\\% a ' + fmt(nm['eta_E']) + '\\%, mientras el rango pasa de ' + fmt(fc['rizado_W']*1000) + '\\,mW a ' + fmt(nm['rizado_W']*1000) + '\\,mW. La pequeña diferencia energética y el aumento del rango se informan juntos; no se atribuye una ventaja energética general a la memoria.\n'
    x5 = next(q for q in ablations if q['variante'] == 'Retorno_original_regresion')
    probe_text += 'En X5, retirar sólo el retorno acelerado cambia la eficiencia de ' + fmt(full['X5_lobulos_secundarios','Combinacion_ext']['eta_E']) + '\\% a ' + fmt(x5['eta_E']) + '\\%. La retirada reproduce exactamente la versión previa, lo que permite atribuir esa diferencia a la política de retorno bajo este perfil.\n'
    (HERE / 'ablacion_manuscrito.tex').write_text(probe_text, encoding='utf-8')

    from presentar_R9_como_adicional import generar_fragmentos
    generar_fragmentos()
    # Preserve the controlled primary comparison and the separate final C+ stage.
    import sys
    sys.path.insert(0, str(STUDY / 'revision_mayor2'))
    from comparacion_controlada import generar as generar_controlada
    generar_controlada()
    print(json.dumps({'trazas_publicadas':summary['simulaciones_nuevas_unicas'],'medias':{k:v['media_diez'] for k,v in summary['metodos'].items()}},ensure_ascii=False))

if __name__ == '__main__':
    main()
