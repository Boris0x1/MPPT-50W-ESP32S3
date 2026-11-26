"""Condense reference exposition while retaining every table and both ablations."""
from pathlib import Path
P=Path(__file__).resolve().parents[2]
f=P/'secciones/04_resultados.tex'
text=f.read_text(encoding='utf-8')
marker=r'\subsection{Extensiones y comparación con paso seleccionado}'
assert text.count(marker)==1
tail=text[text.index(marker):]
prefix=r'''\section{Resultados de simulación}\label{sec:resultados}
Se conservan primero los controles de referencia para distinguir la réplica publicada, la integración base y las extensiones propias. La sección~\ref{sec:resultados_ajuste} presenta la comparación ampliada; las figuras se concentran en las variantes nuevas. Las trazas y figuras de referencia permanecen en el material complementario.

\subsection{Banco de referencia}
La Tabla~\ref{tab:energia_final} reúne las seis estrategias originales, con P\&O e INC a $h=0{,}002$. Meng V/I alcanza 93,739\% en E1, frente a 87,559\% de P\&O, y 98,506\% y 98,565\% en PSC-F y PSC-M. Su mayor paso acelera el arranque, pero no garantiza estabilidad ni seguimiento global: en PSC-D obtiene 85,896\%, frente a 95,054\% de INC. En E2 y E3 también queda por debajo de P\&O. Estos valores de la réplica no se sustituyen por los de Meng V/I+.

\input{simulacion_unificada/tabla_energia.tex}

En E1, la integración base reduce el rango eléctrico final de 2,324 W de Meng V/I a 0,960 mW, con eficiencias de 93,739\% y 88,490\%, respectivamente. Sondeo previo alcanza 0,415 mW. La retención reduce oscilación, pero esa reducción no implica una ganancia simultánea de energía. El contraste con las extensiones y los clásicos seleccionados se presenta después con ambas métricas.

\subsection{Máximos remotos y coste de explorar}
En las seis configuraciones de referencia, Sondeo previo obtiene los mejores valores de X1 y X3: 91,680\% y 91,327\%, frente a 80,827\% y 91,229\% de la Combinación base. En X1, el supervisor previo confirma el 95\% durante 50 ms en \SI{0.260}{s} desde el cambio de \SI{2.43}{s}; los cruces puntuales de Meng V/I no cumplen ese criterio sostenido. En X3, ambos supervisores confirman recuperación en \SI{1.972}{s}, mientras los cuatro controles locales no la confirman en los \SI{4.87}{s} observados. La Tabla~\ref{tab:remotos} conserva las censuras y tiempos confirmados.

\input{simulacion_unificada/tabla_recuperacion.tex}

X5 muestra el coste contrario: Meng V/I alcanza 99,171\%, frente a 94,834\% de Sondeo previo y 94,789\% de la Combinación base. Las visitas no compensan aquí su coste integral. La ablación mide ese balance sin retirar recuperación ni auditorías globales.

\subsection{Ablación de la integración base}
La Tabla~\ref{tab:ablacion_integrada} conserva las cinco configuraciones en los cuatro perfiles, incluidas las retiradas que superan al integrado. Un $\Delta E$ positivo favorece retirar el componente. En U2, retirar memoria eleva $\eta_E$ de 96,837\% a 97,232\%; retirar adaptación la reduce a 95,613\%. Desactivar sólo el sondeo conserva 96,837\%, coherente con su habilitación condicional.

\input{simulacion_unificada/tabla_ablacion.tex}

En X1, retirar memoria alcanza 81,734\%, retirar adaptación 80,536\% y retirar ambas 91,680\%. Para los indicadores de memoria y adaptación, el contraste factorial
\begin{equation}
\mathcal I=\eta_{11}-\eta_{10}-\eta_{01}+\eta_{00}
\label{eq:interaccion}
\end{equation}
es 10,237 puntos porcentuales en X1 y 0,938 en U2. Cuantifica interacción determinista, sin significancia estadística ni atribución aditiva. Sondeo previo inicia su visita corta en \SI{2.464}{s}, tras el cambio de \SI{2.43}{s}; la combinación base la inicia antes, en \SI{2.276}{s}, y su visita profunda llega en \SI{3.326}{s}. Cambiar el núcleo local altera así qué visita observa el máximo remoto.

Mantener el sondeo añade \SI{8.055}{J} en X1 y \SI{2.183}{J} en X3, frente a su retirada: las eficiencias pasan de 72,697\% a 80,827\% y de 88,680\% a 91,229\%. En X3 mejora la recuperación de 3,042 a \SI{1.972}{s}. En X5 ocurre lo opuesto: retirar el sondeo recupera \SI{1.885}{J}, eleva la eficiencia a 97,258\% y reduce las exploraciones de cinco a una, conservando la auditoría global. Se preservan ambos signos del efecto.

\subsection{Sensibilidad numérica del control base}
\input{simulacion_unificada/tabla_sensibilidad.tex}
Al reducir el paso eléctrico de 2 a \SI{0.5}{\micro\second}, $\eta_E$ cambia $-0{,}001828$ puntos porcentuales en U2 y $+0{,}164705$ en X1 (Tabla~\ref{tab:sensibilidad}). La comprobación no compensa la brecha de X1 frente al supervisor previo ni prueba convergencia general. Se conservan las ventanas y tasas de registro; la comprobación de las extensiones en X5 se presenta por separado.

'''
tail=tail.replace(r'Tabla~\ref{tab:energia_final}; Figs.~\ref{fig:comparacion_replica} y~\ref{fig:estabilidad_e1}; Tabla~\ref{tab:pasos_evaluacion}',
                  r'Tablas~\ref{tab:energia_final} y~\ref{tab:pasos_evaluacion}; Figs.~\ref{fig:extensiones} y~\ref{fig:rango_extensiones}')
tail=tail.replace(r'Fig.~\ref{fig:estabilidad_e1}; Tabla~\ref{tab:energia_final}',
                  r'Fig.~\ref{fig:rango_extensiones}; Tablas~\ref{tab:energia_final} y~\ref{tab:pasos_evaluacion}')
f.write_text(prefix+tail,encoding='utf-8')
print('Exposicion de referencia resumida; tablas y ambas ablaciones conservadas.')
