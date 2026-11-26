from pathlib import Path
import json
H=Path(__file__).resolve().parent; R=H.parents[1]
import sys
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import relativo as ruta_relativa_documento
S=json.loads((H/'datos_figuras.json').read_text(encoding='utf-8')); A=json.loads((H/'auditoria.json').read_text(encoding='utf-8')); D=json.loads((H/'contrastes.json').read_text(encoding='utf-8'))
def put(p,t): p.write_text(t,encoding='utf-8')
def esc(s): return str(s).replace('&',r'\&').replace('_',r'\_').replace('%',r'\%')
def num(x): return f'{x:.3f}'.replace('.',',')
lines=[r'\begin{table}[!htbp]\centering\small',r'\caption{Diferencias descriptivas entre medias de los CSV recibidos, en puntos porcentuales de $\eta_E$. La interpretación causal requiere verificar el firmware de ablación.}\label{tab:campana_contrastes}',r'\begin{tabular}{lrrr}\toprule',r'Contraste & X1 & X3 & X5\\\midrule']
for label,key in [('Final $-$ Sondeo previo','Final vs prior probing'),('Final $-$ sin sondeo','Probing ablation'),('Meng V/I+ $-$ original','Meng extension'),(r'Final $-$ P\&O ajustado','Final vs tuned P&O')]:
 lines.append(label+' & '+' & '.join(num(next(q['delta_eta_pp'] for q in D if q['profile']==p and q['comparison']==key)) for p in ['X1','X3','X5'])+r'\\')
put(H/'tabla_contrastes.tex','\n'.join(lines+[r'\bottomrule\end{tabular}\end{table}'])+'\n')
lines=[r'\begin{table}[!htbp]\centering\scriptsize',r'\caption{Datos recibidos: media de $\eta_E$ y semianchura del IC del 95\% en puntos porcentuales, cinco registros por celda. Procedencia física y ablación desplegada pendientes.}\label{tab:s2_35}',r'\begin{tabular}{lccccc}\toprule',r'Controlador & E1 & U2 & X1 & X3 & X5\\\midrule']
for k in range(7):
 cells=[f"${num(S['stats'][j*7+k]['mean_eta'])}\\pm {num(S['stats'][j*7+k]['ci95_halfwidth'])}$" for j in range(5)]
 lines.append(esc(S['stats'][k]['algorithm'])+' & '+' & '.join(cells)+r'\\')
put(H/'tabla_35_grupos.tex','\n'.join(lines+[r'\bottomrule\end{tabular}\end{table}'])+'\n')
# Only scope statements outside experimental section are changed.
p=R/ruta_relativa_documento('main.tex'); t=p.read_text(encoding='utf-8'); old='Las 5002 muestras experimentales conservadas corresponden al control base; la validación de las extensiones es numérica.'
new='Se conserva el antecedente físico de P\\&O/Combinación base y se analizan 175 registros recibidos, con siete controles y cinco perfiles. La final supera a la variante sin sondeo en 6,690 y 8,804 puntos en X1/X3, pero pierde 0,903 en X5. La procedencia física y el firmware de esta ampliación están pendientes de trazabilidad; sus intervalos no cuantifican incertidumbre instrumental.'
assert old in t or new in t; put(p,t.replace(old,new))
p=R/'secciones/01_introduccion.tex'; t=p.read_text(encoding='utf-8')
t=t.replace('\\item Registros experimentales de P\\&O y Combinación base en X1 y X3 como antecedente diferenciado. Estos registros no se atribuyen a las extensiones nuevas.','\\item Conservación separada del antecedente experimental de P\\&O/Combinación base y análisis reproducible de 175 registros recibidos de siete controladores, con intervalos y contraste sin sondeo. Su atribución física y las versiones desplegadas requieren trazabilidad adicional.')
t=t.replace('Las extensiones se contrastan numéricamente; los registros experimentales corresponden a la integración base y se mantienen diferenciados.','La evidencia numérica, el antecedente físico base y la campaña ampliada recibida se presentan con alcances diferenciados; esta última no se considera verificada únicamente por su consistencia interna.'); put(p,t)
p=R/'secciones/04_resultados.tex';t=p.read_text(encoding='utf-8');t=t.replace('Los registros físicos de la sección siguiente pertenecen al control base. La validación de las extensiones de esta revisión es numérica; sus resultados no se atribuyen a la placa implementada.','La sección siguiente conserva el antecedente del control base y analiza por separado la campaña ampliada recibida. No se atribuyen a una ejecución física verificada los resultados de las extensiones mientras falte la trazabilidad de sus registros y firmware.');put(p,t)
p=R/'secciones/05_discusion.tex';t=p.read_text(encoding='utf-8');t=t.replace('Los registros experimentales de X1 y X3 corresponden al control base y a corridas sucesivas de dos estrategias. Las extensiones requieren validación física propia con repeticiones, incertidumbre y comparadores adicionales.','El antecedente físico de X1/X3 corresponde al control base y permanece separado. La campaña ampliada recibida contiene cinco registros por grupo y los comparadores solicitados: en sus medias, la final aventaja al Sondeo previo y a la variante sin sondeo en X1/X3, pero esta última gana en X5. La coincidencia con copias de distinta etiqueta de procedencia y la ausencia de firmware de los ensayos impiden confirmar la atribución física y la retirada exclusiva del sondeo. El análisis no convierte correlaciones descriptivas en ventajas causales ni resuelve la incertidumbre instrumental o el sesgo de referencia.');put(p,t)
p=R/'secciones/06_conclusiones.tex';t=p.read_text(encoding='utf-8');t=t.replace('Las 5002 muestras experimentales conservadas pertenecen al control base en X1 y X3. Las extensiones requieren validación física propia con repeticiones e incertidumbre, además de ampliar ruido, tolerancias, temperatura y comprobaciones adicionales tras el cierre.','Se mantiene separado el antecedente experimental base. Los 175 registros recibidos amplían a siete controladores y cinco perfiles el análisis documental, con cinco repeticiones declaradas y 5002 muestras temporales de cuatro controles en X1/X3. La diferencia final menos sin sondeo es 6,690 y 8,804 puntos en X1/X3 y $-0{,}903$ en X5. Para cerrar la ampliación física se requieren los registros primarios y la trazabilidad del firmware de la ablación. Los intervalos entre registros no sustituyen la incertidumbre instrumental ni la evaluación del sesgo GMPP.');put(p,t)
PRE=r'''\documentclass[10pt,a4paper]{article}
\usepackage[T1]{fontenc}\usepackage[utf8]{inputenc}\usepackage{lmodern}
\usepackage[spanish,es-tabla,es-nodecimaldot]{babel}
\usepackage[margin=1.8cm]{geometry}\usepackage{amsmath,booktabs,graphicx,longtable,xurl,hyperref,microtype}
\hypersetup{hidelinks}\setlength{\parindent}{0pt}\setlength{\parskip}{5pt}
\begin{document}
'''
supp=PRE+r'''\begin{center}{\Large\bfseries Suplemento S2. Campaña de 175 registros recibida}\\Revisión del 14 de noviembre de 2026\end{center}
\textbf{Alcance.} Los autores recibieron cuatro CSV de su compañero, responsable de la experimentación, quien los comunicó como resultados físicos. Todas las cifras, tablas y figuras siguientes se calculan exclusivamente de esos archivos. La revisión confirma consistencia numérica; no confirma la adquisición física ni el firmware ejecutado. La coincidencia numérica con copias etiquetadas como sintéticas no queda explicada por el cambio de etiquetas informado. El estado de la ampliación de la Observación mayor 3 es parcial.

\section{Fuentes y procedimiento reproducible}
La carpeta \path{validacion_experimental/campana_175_revision/} incluye copias de los cuatro originales, \path{fuentes.json} con sus SHA-256, los scripts \path{analizar_campana.py} y \path{generar_figuras_campana.m}, los resultados derivados y \path{auditoria.json}. Ningún CSV original ni controlador se modifica. La tabla estadística entregada es una comprobación cruzada; no sustituye a las 175 filas individuales.

Para cada ensayo se calcula $\eta_i=100E_{PV,i}/E_{GMPP,i}$. Para cada grupo de cinco se usa $s^2=\sum_i(\eta_i-\bar\eta)^2/4$ y el intervalo $\bar\eta\pm t_{0,975;4}s/\sqrt5$, con $t=2{,}776445105$. No se promedian primero las energías para calcular un cociente agrupado. Los intervalos suponen independencia entre repeticiones; los CSV no proporcionan cronología o aleatorización que permitan verificarla. Las diferencias entre medias son descriptivas; no se aplica una prueba pareada sin evidencia del emparejamiento físico.

\textbf{Incertidumbre.} No se utilizan como incertidumbre validada los campos \texttt{u\_instrumental\_k2\_pp}, \texttt{u\_GMPP\_W} o \texttt{Incertidumbre\_Combinada\_W}: sus notas indican incertidumbre no cuantificada. No se cierran las observaciones 5 o 6. La resolución nominal del modelo y la configuración física no se equiparan.

\section{Tabla completa de eficiencias}
\input{validacion_experimental/campana_175_revision/tabla_35_grupos.tex}
\clearpage
\section{Trazas originales X1/X3}
Solo existen columnas temporales para P\&O ajustado, Meng V/I+, Combinación+ final y sin sondeo. Se conservan sus 2001 filas X1 y 3001 filas X3 y la separación de 2 ms. Cada una se vincula al identificador de la repetición 3 de la tabla siguiente. No se suministra duty; no se reconstruyen curvas de los tres algoritmos restantes. Los historiales alineados por tiempo relativo no prueban simultaneidad de adquisición.
\begin{center}\small\begin{tabular}{llrr}\toprule Perfil / controlador & Identificador & $E_{PV}$ (J) & $\eta_E$ (\%)\\\midrule
'''
for q in A['trace_runs']:supp+=esc(q['profile']+' / '+q['algorithm'])+' & '+esc(q['run_id'])+' & '+num(q['energy_J'])+' & '+num(q['eta'])+r'\\'+'\n'
supp+=r'''\bottomrule\end{tabular}\end{center}
\includegraphics[width=\linewidth]{validacion_experimental/campana_175_revision/figuras/campaign_time_X1_X3.pdf}
\clearpage
\section{Corriente y estados suministrados}
Las corrientes son columnas originales; $P=VI$ coincide dentro de $2\times10^{-7}$ W. Los estados se limitan a arranque, retención y sondeo. La bandera de auditoría completa es cero en todas las muestras; no se infiere de ello una validación de ese mecanismo ni se inventan estados ausentes.
\includegraphics[width=\linewidth]{validacion_experimental/campana_175_revision/figuras/campaign_current_states.pdf}

\section{Contraste de la ablación}
En el código numérico final \path{simulacion_unificada/mejora_control/mppt_combinacion_mejorada_50w.m}, ambas variantes conservan $\kappa=0{,}024$, retorno acelerado, recuperación y auditorías. Solo \texttt{cfg(10)} cambia de 1 a 0 para retirar sondeo programado; \texttt{cfg(9)=10} conserva la exploración global. La huella SHA-256 del código es \path{e8c045d339c498cdd2823339cbce255f5a7789cc9968a516ce493a9a0668215c}. No se dispone de la versión/configuración efectivamente cargada para contrastar la ablación física.

Las diferencias final menos sin sondeo son $+6{,}690$ puntos y $+6{,}605$ J en X1, $+8{,}804$ puntos y $+7{,}537$ J en X3, y $-0{,}903$ puntos y $-0{,}688$ J en X5. No son contribuciones causales verificadas sin controlar firmware, configuración y condiciones del ensayo.
\clearpage
\section{Las quince curvas I--V/P--V recibidas}
Hay 100 puntos originales por ventana, sin interpolación ni generación de muestras. Las líneas unen puntos. Los pentágonos señalan máximos globales de la malla suministrada y los cuadrados otros máximos locales. El máximo continuo podría estar entre puntos: no se lo estima ni se cuantifica esa incertidumbre.
\includegraphics[height=.83\textheight,width=\linewidth,keepaspectratio]{validacion_experimental/campana_175_revision/figuras/campaign_IV_PV_all_windows.pdf}
\clearpage
\section{Máximos observados y referencia suministrada}
\begin{center}\small\begin{tabular}{llrrr}\toprule Perfil & Ventana (s) & $V_{GMPP}$ (V) & $I_{GMPP}$ (A) & $P_{GMPP}$ (W)\\\midrule
'''
for q in A['iv_peaks']:supp+=esc(q['profile'])+' & '+esc(q['window'])+' & '+num(q['vmpp_V'])+' & '+num(q['impp_A'])+' & '+num(q['gmpp_W'])+r'\\'+'\n'
supp+=r'''\bottomrule\end{tabular}\end{center}
En X1/X3 los niveles de la referencia temporal coinciden con máximos de puntos existentes en la ventana correspondiente. En los cambios se mantiene la convención trapezoidal común. Esta comprobación interna no acredita un barrido independiente por ensayo. Para E1/U2/X5 no se entregan historiales temporales: las energías de los 175 registros no pueden reintegrarse en su totalidad a partir de ocho trazas disponibles.

\section{Procedencia y evidencia todavía necesaria}
El autor confirmó el 14 de noviembre que los CSV fueron enviados por su compañero como resultados experimentales y pidió usar exclusivamente esos cuatro para el análisis. Esto queda registrado como declaración de procedencia. Se detectó que todos sus campos numéricos coinciden exactamente, fila a fila, con copias locales cuyo campo de origen dice \texttt{SINTETICO\_MODIFICADO}. No se emplean esas copias para calcular ni completar ninguna figura o resultado. La comparación y las huellas se documentan en \path{auditoria.json}; cambiar una etiqueta no permite decidir qué origen es correcto.

Para cerrar la ampliación se necesitan: (1) exportaciones primarias o registro de adquisición del equipo, con fecha e identificadores de ensayo, y explicación de la discrepancia de procedencia; (2) código o huella de firmware y configuración de Combinación+ final/sin sondeo, vinculados a las corridas, que permitan verificar que solo se retiró el mecanismo declarado. Debe identificarse también la placa de esta campaña, frente a la aclaración previa ESP32-S3/IR2110. No se solicita inventar ni repetir ensayos si esos registros ya existen.

\textbf{Estado.} Cobertura documental y consistencia aritmética verificadas; ampliación experimental y equivalencia de ablación pendientes de evidencia primaria. No se afirma superioridad universal ni cierre de otras observaciones.
\end{document}
'''
put(R/ruta_relativa_documento('Suplemento_Campana_175.tex'),supp)
report=PRE+r'''\begin{center}{\Large\bfseries Informe de verificación de la campaña MPPT}\\Observación mayor 3 --- 14 de noviembre de 2026\end{center}
\section{Dictamen}
La entrega incorpora los comparadores solicitados y permite recalcular las cifras y generar nuevas figuras. No permite todavía declarar «Corregida mediante ampliación experimental»: falta resolver la procedencia física ante evidencia contradictoria y verificar la equivalencia de las dos variantes ejecutadas en hardware. La declaración del autor sobre su compañero se conserva expresamente; no se atribuyen los datos a una nueva ejecución realizada durante esta revisión.

\section{Comprobaciones realizadas}
\begin{itemize}
\item Cuatro originales conservados byte a byte mediante SHA-256 y copias de trabajo; no se modificaron los controladores ni se ejecutaron simulaciones o ensayos nuevos.
\item 175 filas e identificadores únicos, 35 grupos, siete rótulos de controlador, cinco perfiles y repeticiones 1--5 completas por celda. No se encuentran celdas perdidas ni duplicadas.
\item Eficiencia recalculada como cociente de energías de la ecuación (10), media por grupo, desviación estándar muestral e intervalo Student del 95\% con cuatro grados de libertad. La tabla entregada coincide dentro de $3\times10^{-6}$ en sus unidades respectivas.
\item 5002 muestras originales y ocho trazas identificadas de cuatro controladores. Cada traza corresponde al perfil/algoritmo y repetición 3 indicados; la energía trapezoidal coincide dentro de $10^{-7}$ J. No existen columnas duty ni trazas de los otros tres controladores.
\item 1500 puntos, quince curvas de 100 puntos, $P=VI$ dentro de $2\times10^{-6}$ W; los máximos de referencia X1/X3 son muestras existentes de sus ventanas I--V/P--V.
\item En MATLAB, la ablación numérica usa el mismo archivo final y solo cambia \texttt{cfg(10)}; conserva recuperación, auditorías y retorno. Esto no verifica el firmware físico.
\end{itemize}
\section{Resultados que deben conservarse}
La final menos Sondeo previo gana 1,376 puntos en X1 y 2,156 en X3. Meng V/I+ menos el original gana 2,992 y 3,291. La final menos P\&O ajustado gana 6,884 y 8,151. La variante sin sondeo tiene un resultado desfavorable para la propuesta en X5: 99,045\% frente a 98,142\% de la final. No se oculta, no se modifica y no se convierte el contraste en superioridad universal.

Las seis figuras nuevas (PDF vectorial y PNG de 300 dpi) muestran únicamente muestras y columnas suministradas. Sus títulos, ejes, leyendas y notas visibles están en inglés. Se distinguen las gráficas del nuevo conjunto recibido y los antecedentes físicos base; no se reutiliza la figura temporal anterior para representar la nueva campaña.

\section{Qué falta para cerrar la observación}
\textbf{Procedencia física.} Los números de los cuatro CSV coinciden exactamente con copias de distinta etiqueta de origen, incluidas copias marcadas \texttt{SINTETICO\_MODIFICADO}. El autor responde que su compañero le pasó los archivos como resultados físicos y que pudieron cambiar etiquetas. No se conoce el registro primario que determine la procedencia correcta. Se necesitan exportaciones originales o bitácora del equipo con fechas e identificadores y explicación de esa coincidencia; no basta renombrar archivos.

\textbf{Equivalencia de la ablación física.} Se requieren firmware/configuración usados en las dos variantes y su vínculo a las corridas. La configuración MATLAB verifica la intención numérica, no lo efectivamente cargado. Debe aclararse la identidad de la placa (nueva entrega: ESP32-C6; aclaración previa: ESP32-S3/IR2110).

Los intervalos reflejan variabilidad entre registros bajo independencia; no validan instrumentación, sesgo GMPP o independencia física. No se declaran resueltas las observaciones 5 o 6 ni se modifican las respuestas 1 y 2 o las observaciones 4, 7 y 8.

\section{Archivos de respaldo y reproducción}
\path{validacion_experimental/campana_175_revision/} contiene \path{datos/}, \path{fuentes.json}, \path{analizar_campana.py}, \path{generar_figuras_campana.m}, \path{estadisticas_recalculadas.csv}, \path{contrastes_descriptivos.csv}, \path{correspondencia_trazas.csv}, \path{auditoria.json} y \path{figuras/}. El suplemento S2 contiene la tabla completa y las curvas adicionales. Ejecutar el análisis con Python/NumPy y, después, \texttt{generar\_figuras\_campana} en MATLAB; no requiere Simulink ni una nueva simulación.
\end{document}
'''
put(R/ruta_relativa_documento('Informe_Verificacion_Campana_175.tex'),report)
print('Prepared two tables, scope updates, S2 and audit report. No original CSVs or controllers modified.')
