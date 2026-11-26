"""Build the review report only after all independent verifications pass."""
from pathlib import Path
import json
import verificar_documentos_y_modelos as verify

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_text(encoding='utf-8-sig'))


def number(x, places=6):
    return f'{x:.{places}f}'.replace('.', ',')


def main():
    if (HERE / 'comparacion_controlada.json').exists():
        from comparacion_controlada import generar
        generar()
        (HERE / 'INFORME_OBSERVACION_MAYOR_2.md').write_text(
            '# Informe actualizado de la Observación mayor 2\n\n'
            'El dictamen previo se conserva en antes_comparacion_controlada_20261113.zip. '
            'La comparación reorganizada, los datos y el alcance del cierre están en '
            '[DICTAMEN_COMPARACION_CONTROLADA.md](DICTAMEN_COMPARACION_CONTROLADA.md).\n', encoding='utf-8')
        return
    verify.main()
    audit = read('auditoria_original.json')
    new = read('verificacion_combinacion_final.json')
    independent = read('verificacion_independiente_final.json')
    rows = read('sensibilidad_combinacion_final.json')
    pdf = read('verificacion_pdf.json')
    assert independent['correcta'] and new['correcta'] and len(rows) == 12
    assert pdf['paginas'] == 13 and pdf['referencias_respuestas_1_y_3_vigentes']
    out = ['# Observación mayor 2: comparación y selección de parámetros', '',
           '**Estado: parcialmente corregida.** El barrido de los clásicos, las tablas y las condiciones comunes quedaron verificados. No se demuestra equivalencia del esfuerzo completo de desarrollo entre familias. Por ese motivo, esta observación no se incorpora al documento de respuestas de observaciones completamente corregidas.', '',
           '## Observación y corrección solicitada', '',
           'El segundo punto del apartado 5 de las observaciones cuestiona que P&O e INC sólo usaran un paso de 0,002 frente a controles adaptativos. Pide un barrido del paso o un protocolo de ajuste justo y resultados comparativos bajo presupuestos equivalentes. Se revisaron el Word original, el artículo de 13 páginas, las respuestas existentes, el suplemento R9, los modelos, los scripts y las trazas MAT.', '',
           '## Protocolo original verificado', '',
           '| Control | Parámetro y candidatos | Perfiles | Criterio | Selección histórica | Celdas |',
           '|---|---|---|---|---|---:|',
           '| P&O | h: 0,001; 0,002; 0,004; 0,008 | U2, PSC-M, X1 | Media de ηE, igual peso | 0,004 | 12 |',
           '| INC | h: 0,001; 0,002; 0,004; 0,008 | U2, PSC-M, X1 | El mismo | 0,004 | 12 |',
           '| Meng V/I+ | κ: 0,008; 0,016; 0,024; 0,032 | Los mismos | El mismo | 0,032 | 12 |',
           '| Combinación+ previa | Los mismos cuatro κ | Los mismos | El mismo | 0,024 | 12 |', '',
           'El barrido clásico contiene 24 celdas: 18 simulaciones nuevas y seis trazas originales reutilizadas con verificación de huella. Las catorce ejecuciones posteriores conservan un paso único por controlador, 0,004. Una regresión adicional de P&O en E1 completa las 33 simulaciones históricas nuevas. No se eligió el mejor paso de cada escenario.', '',
           'Los cuatro pilotos de las extensiones precedieron al barrido; algunas trazas se reutilizaron. Los diseños contienen otras reglas y constantes, y Combinación+ fue modificada después de observar X5 y X3. La igualdad de doce celdas de selección no equivale a igualdad de ese desarrollo. Tampoco prueba que los rangos discretos exploren con igual cobertura todas las posibilidades de cada familia.', '',
           '## Condiciones comunes y tablas', '',
           'Se verificaron los tres modelos: sus once componentes eléctricos y condiciones iniciales coinciden. Las funciones de adquisición, amortiguamiento y PWM son idénticas. Se conservaron el panel nominal de 50,005 W, duty inicial 0,4, consigna de 10 bits, PWM de 75 kHz, adquisición de 2 ms, promedio de 1 ms y paso eléctrico de 2 µs en las comparaciones de selección. Los perfiles mantienen la misma irradiancia, carga y temperatura de 25 °C. La referencia GMPP se utiliza para evaluar, no para decidir el control.', '',
           f'Se reintegraron {audit["trazas_unicas"]} MAT originales únicos con la ecuación (10). La mayor diferencia frente a las eficiencias archivadas fue {audit["max_delta_eta_pp"]:.3g} puntos porcentuales. Los ocho resultados de la Tabla 8 y los 99 valores de la Tabla 9, incluidas las medias, coinciden al redondeo de tres decimales.', '',
           'Se conserva el resultado adverso PSC-D: INC a 0,002 obtiene 95,054 %, por encima de Meng V/I+ (87,522 %) y Combinación+ (93,873 %). Se conservaron también todos los demás resultados originales y los prototipos desfavorables.', '',
           '## Comprobación nueva del código final de Combinación+', '',
           'La selección histórica de κ=0,024 se hizo con el código previo. Para comprobar la sensibilidad del código final sin presentar ese barrido anterior como si perteneciera a la versión final, se guardó un protocolo antes de simular los cuatro candidatos en los mismos tres perfiles. Esta comprobación es posterior al desarrollo y descriptiva; no cambia la ganancia publicada ni sustituye la Tabla 9 o R9.', '',
           '| κ | U2 ηE (%) | PSC-M ηE (%) | X1 ηE (%) | Media (%) |',
           '|---:|---:|---:|---:|---:|']
    for score in new['puntuaciones']:
        values = [next(q['eta_E'] for q in rows if q['perfil'] == profile and abs(q['ganancia'] - score['ganancia']) < 1e-12)
                  for profile in ['U2_rampa', 'PSC_moderado', 'X1_escalones_y_carga']]
        out.append('| ' + ' | '.join([number(score['ganancia'], 3), *[number(v) for v in values], number(score['media_eta_E'])]) + ' |')
    out += ['', f'El mejor candidato de esta comprobación finita es κ={number(new["mejor_candidato_descriptivo"], 3)}. Este resultado no se utiliza para reajustar ningún resultado histórico.', '',
            'Se realizaron diez simulaciones reales nuevas: una regresión de U2 a κ=0,024 y nueve celdas de sensibilidad. Las otras tres celdas a 0,024 reutilizan las trazas finales previas, verificando código, configuración, perfil y huellas. La regresión reproduce las señales eléctricas archivadas; una segunda lectura independiente verifica los diez MAT nuevos y las doce celdas del barrido. Los registros de ejecución y tiempos quedan conservados.', '',
            '## Desarrollo y R9', '',
            'Los diez perfiles principales eran conocidos durante el desarrollo de Combinación+ final. No son una evaluación externa independiente. R9 conserva exactamente su perfil, semilla, controladores, ganancias, MAT, resultados y conclusiones. No se lo utilizó para seleccionar parámetros en esta revisión. La comprobación nueva no convierte retrospectivamente R9 en una validación de otro controlador.', '',
            '## Correcciones en el manuscrito', '',
            '- Página 5, sección 3.3: presupuesto explícito del barrido, separación entre celdas nuevas y reutilizadas, selección única y comprobación numérica de las tablas.',
            '- Página 5, sección 3.5: se distingue la selección histórica sobre el código previo de la ganancia heredada por el código final; se documenta la comprobación posterior y su alcance.',
            '- Página 6, sección 4.5: se aclara que el valor 0,024 proviene de la versión previa. La Tabla 8 permanece en la página 7 y la Tabla 9 en la página 8, sin cambios numéricos.',
            '- Las secciones 6 y 7 mantienen la delimitación ya existente. Las figuras, ecuaciones, ablación y datos experimentales se conservan.', '',
            'Las páginas anteriores se verifican en el PDF final regenerado. Las respuestas de las observaciones mayores 1 y 3 se conservaron sin cambios, incluidas sus referencias a páginas, secciones y ecuaciones.', '',
            '## Qué falta para cerrar la observación bajo el criterio estricto', '',
            'El registro disponible no permite igualar retrospectivamente todas las decisiones de diseño, pilotos, cambios de código y consultas a los perfiles. La comprobación añadida iguala el número de evaluaciones escalares sobre diseños ya fijados; no iguala el esfuerzo histórico completo. Se necesita una comparación futura con familias, espacios de búsqueda, reglas de parada y presupuesto total definidos antes del desarrollo, conservando un conjunto de evaluación ajeno a ese proceso. No se declara esta exigencia como cumplida.', '',
            '## Archivos modificados', '',
            '- `main.pdf`: artículo regenerado, con 13 páginas; sólo las páginas 5 y 6 cambian visualmente.',
            '- `secciones/03_configuracion_validacion.tex`: secciones 3.3 y 3.5.',
            '- `simulacion_unificada/mejora_control/resultados_manuscrito.tex`: aclaración de la selección heredada en la sección 4.5.',
            '- `simulacion_unificada/mejora_control/preparar_tablas_mejora.py`: conserva esa aclaración al reconstruir el fragmento.',
            '- Se actualizaron las referencias al PDF y a sus fuentes en los índices de entrega y se añadió una entrada al archivo de lectura del proyecto.',
            '- Los scripts, protocolos, datos y evidencias nuevos se reúnen en `simulacion_unificada/revision_mayor2/`.', '',
            '## Archivos y reproducción', '',
            'Desde la carpeta principal del proyecto, en MATLAB R2024b Update 10 con Simulink y Specialized Power Systems:', '',
            '```matlab', "addpath('simulacion_unificada/revision_mayor2');", 'auditar_mayor2;', 'sensibilidad_combinacion_final;', 'verificar_comprobacion_mayor2;', '```', '',
            'El ejecutor reutiliza únicamente archivos que coinciden con el protocolo, código y configuración. No sobrescribe MAT originales ni guarda cambios en los modelos. No es necesario repetir R9.', '',
            '- `auditar_mayor2.m`: verificación independiente de datos históricos, selección y reconstrucción de tablas.',
            '- `sensibilidad_combinacion_final.m`: nueva comprobación y regresión con el código final cerrado.',
            '- `verificar_comprobacion_mayor2.m`: lectura independiente de los resultados nuevos.',
            '- `verificar_documentos_y_modelos.py`: correspondencia de tablas, componentes comunes y huellas de archivos protegidos.',
            '- `protocolo_comprobacion.json`: protocolo anterior a las ejecuciones nuevas.',
            '- `auditoria_original.json`, `tablas_verificadas.json`, `modelos_verificados.json`: evidencias históricas y de modelos.',
            '- `sensibilidad_combinacion_final.csv/.json`, `datos/`: resultados nuevos completos y MAT.',
            '- `verificacion_independiente_final.json`, `verificacion_pdf.json`: comprobaciones finales.',
            '- `archivos_protegidos.json`: huellas de los originales preservados.', '',
            'El generador de tablas de las extensiones también se actualizó para conservar la aclaración sobre la ganancia heredada al regenerar el texto. No se ejecutó ninguna migración que reescribiera R9.']
    (HERE / 'INFORME_OBSERVACION_MAYOR_2.md').write_text('\n'.join(out) + '\n', encoding='utf-8')
    print('Informe generado con todas las verificaciones concluidas. Estado: parcialmente corregida.')


if __name__ == '__main__':
    main()
