"""Apply the verified extension results to the article and review response."""
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

def replace(name, old, new):
    path = ROOT / name
    text = path.read_text(encoding='utf-8-sig')
    if old not in text:
        raise ValueError(f'Expected pre-revision text missing in {name}: {old[:80]}')
    path.write_text(text.replace(old, new, 1), encoding='utf-8')

def fmt(x):
    return f'{x:.3f}'.replace('.', ',')

def main():
    s = json.loads((HERE / 'resumen_final.json').read_text(encoding='utf-8'))
    m, c = s['metodos']['Meng_ext'], s['metodos']['Combinacion_ext']
    gains = s['ganancias']
    article = ROOT / 'main.tex'
    text = article.read_text(encoding='utf-8')
    first, last = text.index(r'\begin{abstract}'), text.index(r'\end{abstract}')
    abstract = r'''\begin{abstract}
Se estudian dos extensiones propias de MPPT para elevar la captación y reducir la oscilación en un panel de 50,005 W. Meng V/I+ emplea pendiente normalizada, contracción y memoria acotada; Combinación+ añade retención de tensión, espera adaptativa y retorno direccional a puntos medidos. La réplica publicada se conserva. Se selecciona una ganancia por controlador en tres perfiles; la política final de retorno se desarrolla con X3 y X5. '''
    abstract += 'En diez perfiles, las medias de eficiencia energética son ' + fmt(m['media_diez']) + r'\% para Meng V/I+ y ' + fmt(c['media_diez']) + r'\% para Combinación+, frente a ' + fmt(m['media_PO_seleccionado']) + r'\% de P\&O y ' + fmt(m['media_INC_seleccionado']) + r'\% de INC con paso seleccionado, sobre la misma planta y adquisición de 2 ms. '
    a=s['ablacion_sondeo_X3']
    abstract += 'En X3, retirar sólo el sondeo reduce $\\eta_E$ de ' + fmt(a['completo_eta']) + '\\% a ' + fmt(a['sin_sondeo_eta']) + '\\%. '
    a=s['ablacion_sondeo_X5']
    abstract += 'En X5 lo eleva de ' + fmt(a['completo_eta']) + '\\% a ' + fmt(a['sin_sondeo_eta']) + '\\%. '
    hr={q['control']:q for q in s['reservado']}
    abstract += 'En el perfil reservado R9, generado tras el cierre, Meng V/I+ obtiene ' + fmt(hr['Meng_ext']['eta_E']) + '\\% y Combinación+ ' + fmt(hr['Combinacion_ext']['eta_E']) + '\\%, frente a ' + fmt(hr['PO']['eta_E']) + '\\% de P\\&O: la combinación no conserva la ventaja. '
    abstract += r'''La ablación cuantifica mejoras y compromisos condicionales, sin una teoría nueva ni dominancia universal. Las 5002 muestras experimentales conservadas corresponden al control base; la validación de las extensiones es numérica.
'''
    text = text[:first] + abstract + text[last:]
    text = text.replace(r'\graphicspath{{simulacion_unificada/figuras/}{figuras/}}', r'\graphicspath{{simulacion_unificada/mejora_control/figuras/}{simulacion_unificada/figuras/}{figuras/}}')
    article.write_text(text, encoding='utf-8')

    replace('secciones/01_introduccion.tex',
        'La contribución es un estudio incremental de integración y ablación cuantificado sobre una planta común',
        'La contribución es un estudio incremental de extensión, integración y ablación cuantificado sobre una planta común')
    replace('secciones/01_introduccion.tex',
        r'Integración investigada & Memoria con pausa acotada y paso normalizado dentro del supervisor & Cuantificación de energía, oscilación y exploración; ablación e interacción entre componentes.',
        r'Meng V/I+ y Combinación+ & Pendiente normalizada, contracción y pausa acotada; integración con retención, espera adaptativa y retorno acelerado & Extensiones propias contrastadas con referencias conservadas y una ganancia por control; ablación de mecanismos y perfil posterior al cierre.')
    replace('secciones/01_introduccion.tex',
        r'\item Una integración de mecanismos existentes con pausa acotada, paso normalizado, retención de tensión y sondeos, evaluada frente a cinco estrategias y frente a P\&O e INC con selección explícita de paso fijo.',
        r'\item Dos extensiones propias, Meng V/I+ y Combinación+, con contracción del paso y memoria acotada; la segunda incorpora retención, espera adaptativa y retorno acelerado a puntos ya medidos. La réplica de Meng y la integración base se conservan como referencias.')
    replace('secciones/01_introduccion.tex',
        r'\item Una ablación de memoria, adaptación y sondeo en cuatro perfiles, que evalúa energía, recuperación, oscilación y coste de exploración.',
        r'\item Una comparación con selección explícita de parámetros y ablación de memoria, adaptación y sondeo, que conserva los casos favorables y desfavorables y evalúa energía, oscilación y exploración.')
    replace('secciones/01_introduccion.tex',
        r'\item Una validación experimental de P\&O y Combinación en X1 y X3, con registros de potencia y tensión y una referencia GMPP obtenida de barridos físicos previos.',
        r'\item Registros experimentales de P\&O y Combinación base en X1 y X3 como antecedente diferenciado. Estos registros no se atribuyen a las extensiones nuevas.')
    replace('secciones/01_introduccion.tex',
        'La evaluación conjunta permite identificar el alcance de cada mecanismo y contrastar la respuesta numérica con las corridas experimentales disponibles, manteniendo diferenciada la procedencia de ambos conjuntos de resultados.',
        'La evaluación distingue los mecanismos mediante simulación y ablación. Las extensiones se contrastan numéricamente; los registros experimentales corresponden a la integración base y se mantienen diferenciados.')
    replace('secciones/03_configuracion_validacion.tex',
        'Las seis estrategias principales son', 'Las seis estrategias del banco de referencia son')
    replace('secciones/03_configuracion_validacion.tex',
        'El código quedó fijado en un manifiesto tras los pilotos',
        'El código de la integración base quedó fijado en un manifiesto tras los pilotos')
    replace('secciones/05_discusion.tex',
        'La normalización propuesta recupera esa escala local',
        'La normalización de la integración base recupera esa escala local')
    replace('secciones/05_discusion.tex',
        'En la simulación de X1, Sondeo previo entrega más energía que la combinación,',
        'En el banco de referencia de X1, Sondeo previo entrega más energía que la combinación base,')
    replace('secciones/05_discusion.tex',
        'Los ensayos experimentales de X1 y X3 muestran mayor energía capturada por la Combinación que por P\\&O',
        'Los ensayos experimentales de X1 y X3 muestran mayor energía capturada por la Combinación base que por P\\&O')
    replace('secciones/05_discusion.tex',
        'X3 y X5 se separan del ajuste de esta integración dentro de un banco conocido. Las comprobaciones de paso cubren dos perfiles',
        'Para la integración base, X3 y X5 se separan del ajuste dentro de un banco conocido. Sus comprobaciones históricas de paso cubren dos perfiles')
    replace('secciones/02_modelado_metodologia.tex',
        r'\subsection{Sondeo previo e integración investigada}',
        r'\subsection{Sondeo previo e integración de referencia}')
    replace('secciones/03_configuracion_validacion.tex',
        'Los controles adaptativos conservan el diseño histórico, cuyo esfuerzo de desarrollo no se equipara retrospectivamente con este barrido.',
        'Los controles adaptativos de referencia conservan el diseño histórico, cuyo esfuerzo de desarrollo no se equipara retrospectivamente con este barrido.')
    with (ROOT / 'secciones/02_modelado_metodologia.tex').open('a', encoding='utf-8') as f:
        f.write(r'''
\subsection{Extensiones propias Meng V/I+ y Combinación+}\label{sec:extension}
Las variantes nuevas conservan la planta y las entradas medidas. Se identifican con un signo $+$ para distinguirlas de la réplica publicada y de la Combinación base. El duty inicial es 0,4 y la primera dirección de perturbación es negativa. La regla local utiliza la pendiente incremental $S_k=\Delta P_k/\Delta V_k$ cuando $|\Delta V_k|>\SI{0.0025}{V}$ y define
\begin{align}
\rho_k&=\min\left(1{,}5,\frac{|S_k|}{\max(I_k,\SI{0.05}{A})}\right),\\
r_k&=\sqrt{\operatorname{sat}_{[0{,}25;4]}\left(\frac{V_k/I_k}{R_n}\right)},\\
h_k^+&=\operatorname{sat}_{[0{,}00015;0{,}040]}\left(\kappa r_k\max(0{,}015,\rho_k)z_k\right).
\label{eq:paso_extension}
\end{align}
Si el incremento de tensión es menor se conserva la última dirección y se usa $\rho_k=0{,}025$. El factor $z_k\in[0{,}03;1]$ empieza en uno, se contrae por 0,55 al cambiar la dirección y aumenta por 1,12 cuando ésta persiste. Un cambio de potencia superior a $\max(\SI{0.5}{W},0{,}12P_k)$ permite recuperar ese factor antes de la contracción. Las saturaciones y el orden completo se conservan en el código. La dirección sigue el signo de la pendiente con la convención del boost.

La memoria puede pausar cuando $\rho_k<0{,}5$ y $\Delta P_k\Delta P_{k-1}\leq0$, durante una sola llamada válida. Así se limita la pausa a una región de pendiente reducida y se exige una nueva perturbación. La pendiente, la contracción y esta condición de pausa son cambios propios; no se presentan como la reproducción literal de Meng.

Combinación+ utiliza ese núcleo en el supervisor y mantiene la ventana de 32 pares, el margen de mejora y ocho muestras de confirmación. La retención se habilita tras al menos \SI{80}{ms} de refinamiento; su servo usa ganancia 0,003 y límite de duty 0,006 por llamada. El recorrido y la aproximación a candidatos nuevos usan límite 0,030. Al regresar a una referencia ya medida y sin candidato por validar, la aproximación admite 0,100 por llamada sólo si aumenta el duty; al disminuirlo conserva 0,030; su servo posterior usa ganancia 0,004 y límite 0,010. La confirmación sigue siendo necesaria y puede rechazar la referencia o reiniciar el refinamiento. Tras visitas sin mejora, el periodo efectivo de sondeo es $T_s\min(3,1+\lfloor f/2\rfloor)$, con $T_s=\SI{1}{s}$ y $f$ el contador de fallos. Un cambio o mejora confirmados reinician el contador. La auditoría completa tiene periodo nominal de \SI{6}{s}, sujeto a habilitación; se explicita su compromiso entre coste y demora. El perfil adicional de ocho segundos incluye ese vencimiento.

La retirada de adaptación fija $h=0{,}004$. La retirada de sondeo conserva recuperación y auditoría. Las decisiones sólo emplean tensión, corriente, sus historias, el reloj y constantes nominales. No se utilizan irradiancia, carga ni GMPP para decidir. La implementación y sus diagramas están en el material complementario.
''')
    with (ROOT / 'secciones/03_configuracion_validacion.tex').open('a', encoding='utf-8') as f:
        f.write(r'''
\subsection{Selección y comprobación de las extensiones}
Después de cuatro pilotos en U2 y X1 se cierra una primera versión de las extensiones. Cada una se evalúa con $\kappa\in\{0{,}008;0{,}016;0{,}024;0{,}032\}$ en U2, PSC-M y X1, con el mismo criterio de media de $\eta_E$ y igual peso por perfil. Se conserva un valor por controlador antes de los otros siete perfiles, conocidos previamente. Tras observar una pérdida en X5 se ensaya un retorno acelerado. La aceleración en ambas direcciones perjudica X3 y se descarta; la versión final acelera sólo cuando aumenta el duty hacia una referencia ya medida, sin cambiar la ganancia. Se repiten los diez perfiles. Por ello, el banco completo se considera desarrollo de la Combinación+ final. Los candidatos desfavorables y prototipos sin mejora se archivan. El número de candidatos del barrido coincide con el de los comparadores; esto no equipara todo el esfuerzo de desarrollo.

Un perfil R9 de ocho segundos se genera una sola vez después del cierre final de ambos códigos. La semilla, las cuatro condiciones de irradiancia y la huella del cierre se guardan antes de simularlo. Se contrasta con P\&O e INC seleccionados, sin reajuste posterior. El ensayo observa un horizonte mayor que el periodo nominal de auditoría; un único perfil adicional no demuestra generalización universal. Además se repite X5 con P\&O seleccionado y Combinación+ a paso eléctrico de \SI{1}{\micro\second}, conservando promedios de \SI{1}{ms} y adquisición de \SI{2}{ms}. Las figuras de las extensiones muestran el promedio retenido cada \SI{1}{ms}; las métricas conservan el registro de \SI{0.1}{ms} y la ventana eléctrica sin promediar de \SI{170}{ms}.
''')
    replace('secciones/04_resultados.tex',
        r'\section{Resultados de simulación}\label{sec:resultados}',
        r'\section{Resultados de simulación}\label{sec:resultados}' + '\n' + r'Las secciones iniciales conservan el banco de referencia. La sección~\ref{sec:resultados_ajuste} incorpora las extensiones propias y las contrasta con los controles anteriores; Combinación base y Combinación+ se mantienen diferenciadas.')
    replace('secciones/04_resultados.tex', r'\subsection{Estudio de ablación}', r'\subsection{Ablación de la integración base}')
    replace('secciones/04_resultados.tex', r'\subsection{Comparación tras la selección de paso fijo}', r'\subsection{Extensiones y comparación con paso seleccionado}')
    replace('secciones/04_resultados.tex',
        r'\input{simulacion_unificada/revision_docente/resultados_manuscrito.tex}',
        r'''El ajuste de los comparadores clásicos y la Tabla~\ref{tab:barrido_pasos} se conservan como referencia.
\input{simulacion_unificada/revision_docente/tabla_barrido.tex}
\input{simulacion_unificada/mejora_control/resultados_manuscrito.tex}
\input{simulacion_unificada/mejora_control/sensibilidad_manuscrito.tex}

\begin{figure*}[!t]\centering
\includegraphics[width=.98\linewidth]{comparacion_extensiones.pdf}
\caption{Potencia de las extensiones y P\&O seleccionado en cuatro perfiles. Se representa el promedio retenido de \SI{1}{ms} con puntos cada \SI{1}{ms}, sin suavizado adicional. La Tabla~\ref{tab:pasos_evaluacion} conserva los diez perfiles y las otras referencias.}\label{fig:extensiones}
\end{figure*}

\begin{figure*}[!t]\centering
\includegraphics[width=.98\linewidth]{rango_extensiones_E1.pdf}
\caption{Potencia eléctrica sin promediar al final de E1. El panel derecho amplía las desviaciones de las extensiones en la ventana mostrada; los rangos numéricos usan la ventana completa de \SI{170}{ms}.}\label{fig:rango_extensiones}
\end{figure*}

\subsection{Ablación de las extensiones}
\input{simulacion_unificada/mejora_control/ablacion_manuscrito.tex}

\subsection{Perfil adicional tras el cierre}
\input{simulacion_unificada/mejora_control/reservado_manuscrito.tex}

Los registros físicos de la sección siguiente pertenecen al control base. La validación de las extensiones de esta revisión es numérica; sus resultados no se atribuyen a la placa implementada.
''')
    with (ROOT / 'secciones/05_discusion.tex').open('a', encoding='utf-8') as f:
        f.write(r'''
Las extensiones se distinguen de las configuraciones de referencia mediante un signo $+$. Sus mejoras frente a los clásicos seleccionados se evalúan con una única ganancia por controlador y todos los perfiles, incluidas las pérdidas. Cambiar la regla local y los tiempos del supervisor no transfiere las afirmaciones de estabilidad del artículo reproducido. La ablación mide retiradas dentro del diseño y no identifica efectos independientes de todos los umbrales. R9 aporta un contraste posterior al cierre y un horizonte mayor que el periodo nominal de auditoría; no reemplaza una campaña amplia de robustez.

El estudio utiliza simulación determinista a temperatura fija. Los rangos pequeños son indicadores numéricos y no límites de incertidumbre experimental. La comprobación nueva de paso cubre el margen pequeño de X5; tampoco prueba convergencia general. Las extensiones requieren validación física propia antes de atribuirles los resultados experimentales del control base.
''')
    p = ROOT / 'secciones/06_conclusiones.tex'
    conclusion = r'''\section{Conclusiones}\label{sec:conclusiones}
Se desarrollaron Meng V/I+ y Combinación+ como extensiones propias basadas en tensión y corriente del panel. La primera adapta la perturbación mediante pendiente normalizada, contracción y pausa acotada; la segunda añade retención y una política de exploración y retorno. Se conservaron el panel de \SI{50}{W}, el circuito conmutado, la adquisición y las condiciones iniciales entre comparadores. La réplica de Meng y la combinación anterior permanecen como referencias.

'''
    conclusion += 'Las medias de $\\eta_E$ en los diez perfiles son ' + fmt(m['media_diez']) + '\\% para Meng V/I+ y ' + fmt(c['media_diez']) + '\\% para Combinación+, frente a ' + fmt(m['media_PO_seleccionado']) + '\\% de P\\&O y ' + fmt(m['media_INC_seleccionado']) + '\\% de INC seleccionados. Respecto de sus versiones previas, las ganancias medias son ' + fmt(m['ganancia_media_vs_previa_pp']) + ' y ' + fmt(c['ganancia_media_vs_previa_pp']) + ' puntos porcentuales. Se utiliza una ganancia por controlador; la política final de retorno se desarrolla después de observar X5 y se considera parte del desarrollo, sin reinterpretar ese banco como una validación independiente.\n\n'
    conclusion += 'En R9, Meng V/I+ obtiene ' + fmt(hr['Meng_ext']['eta_E']) + '\\% frente a ' + fmt(hr['PO']['eta_E']) + '\\% de P\\&O seleccionado. Combinación+ obtiene ' + fmt(hr['Combinacion_ext']['eta_E']) + '\\% y queda por debajo de los dos clásicos seleccionados. Este caso posterior al cierre demuestra que la mejora del banco de desarrollo no se extiende automáticamente a un perfil nuevo.\n\n'
    conclusion += r'''La ablación de las reglas nuevas cuantifica memoria, adaptación, sondeo y retorno, manteniendo las retiradas favorables y desfavorables. Las diferencias incluyen la interacción temporal del supervisor, por lo que no se atribuyen efectos aditivos independientes a todos los mecanismos. R9 aporta un contraste posterior al cierre; la comprobación numérica de X5 examina su pequeño margen de ventaja. La Tabla~\ref{tab:pasos_evaluacion} conserva las configuraciones clásicas de paso 0,002 que todavía ganan en PSC-D. Los resultados delimitan una mejora en el banco declarado, sin una teoría nueva ni superioridad universal.

Las 5002 muestras experimentales conservadas corresponden a P\&O y Combinación base en X1 y X3. En esas corridas la combinación base capturó \SI{6.924}{J} y \SI{4.997}{J} adicionales respecto de P\&O. Estos registros no validan físicamente las extensiones nuevas. Su continuación requiere ensayos propios con repeticiones e incertidumbre, además de ruido, tolerancias, temperatura y una campaña más amplia de perfiles reservados.
'''
    p.write_text(conclusion, encoding='utf-8')

    response = ROOT / 'Respuesta_observaciones.tex'
    t = response.read_text(encoding='utf-8')
    t = t.replace('Revisión del 12 de noviembre de 2026','Revisión del 13 de noviembre de 2026')
    old = 'El controlador combinado, las ablaciones, los perfiles, el panel y el convertidor conservan el diseño original.'
    t = t.replace(old, 'Los controles y datos originales se conservan como referencias. Se añaden dos extensiones propias en un modelo separado, con el mismo panel, convertidor, adquisición y perfiles.')
    point = r'\section*{Observaciones experimentales pendientes}'
    addition = r'''\section*{Mejora del desempeño de la tabla comparativa}
\textbf{Solicitud adicional.} Mejorar realmente el desempeño de Meng V/I y de la combinación frente a los clásicos ajustados, mediante el controlador y una nueva evaluación.

\textbf{Respuesta.} Se conservó la réplica de Meng y se añadió Meng V/I+. Combinación+ incorpora ese núcleo, espera entre visitas sin mejora y retorno acelerado a puntos medidos. Se eligió una ganancia por variante con cuatro candidatos en los mismos tres perfiles de ajuste. Tras observar X5 se modificó sólo el retorno, sin reajustar la ganancia, y se repitieron los diez perfiles. Éstos se consideran desarrollo de la combinación final. Los candidatos desfavorables y las pérdidas se conservan.

'''
    addition += 'Meng V/I+ alcanza una media de ' + fmt(m['media_diez']) + r'\% y Combinación+ de ' + fmt(c['media_diez']) + r'\%, frente a ' + fmt(m['media_PO_seleccionado']) + r'\% de P\&O seleccionado y ' + fmt(m['media_INC_seleccionado']) + r'\% de INC seleccionado. Superan a ambos en ' + str(m['supera_ambos_seleccionados_mas_001pp']) + ' y ' + str(c['supera_ambos_seleccionados_mas_001pp']) + ' de diez perfiles, respectivamente, con margen mayor que 0,01 puntos porcentuales. '
    addition += 'En R9, generado tras el cierre definitivo, Meng V/I+ logra ' + fmt(hr['Meng_ext']['eta_E']) + '\\%, mientras Combinación+ logra ' + fmt(hr['Combinacion_ext']['eta_E']) + '\\% frente a ' + fmt(hr['PO']['eta_E']) + '\\% de P\\&O: este contraejemplo se conserva y no se considera resuelta una superioridad universal. '
    addition += r'''La tabla mantiene los valores de referencia para distinguir réplica y extensión propia, incluidas las configuraciones clásicas que siguen ganando. Se añadieron la ablación de las nuevas reglas, las trazas, la comprobación de paso en X5 y R9, generado una vez después del cierre final. No se reajusta con R9. El resultado tiene el alcance observado; no demuestra una teoría nueva ni dominancia en cualquier condición.

\textbf{Implementación entregada.} \path{MPPT_50W_Extendido.slx} contiene Meng V/I+ y la primera combinación; \path{MPPT_50W_Combinacion_Mejorada.slx} contiene Combinación+ final. El selector prepara la variante y el perfil solicitados. El modelo original permanece intacto. Selección, código, métricas y verificación independiente quedan en el material complementario. Los experimentos anteriores pertenecen al control base; no validan físicamente estas extensiones.

'''
    assert point in t
    t = t.replace(point, addition + point, 1)
    response.write_text(t, encoding='utf-8')
    print('Verified extension results applied to article and response. Experimental source section unchanged.')

if __name__ == '__main__':
    main()
