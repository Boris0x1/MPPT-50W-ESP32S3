"""Remove repeated scope statements while retaining the measured trade-offs."""
from pathlib import Path
P=Path(__file__).resolve().parents[2]
f=P/'secciones/05_discusion.tex'
assert 'Las extensiones se distinguen' in f.read_text(encoding='utf-8')
f.write_text(r'''\section{Discusión}\label{sec:discusion}
Las extensiones mejoran la comparación del banco de desarrollo con una ganancia por controlador y sin cambiar la planta ni las entradas medidas. Meng V/I+ alcanza una media de 94,765\% y Combinación+ de 95,581\%, frente a 93,679\% de P\&O y 93,677\% de INC seleccionados. La combinación obtiene la mayor media de las nueve configuraciones de la Tabla~\ref{tab:pasos_evaluacion}. Esto no significa que gane cada fila: Sondeo previo conserva los mejores valores de X1 y X3, e INC a paso 0,002 supera ambas extensiones en PSC-D. El ajuste de los comparadores y sus reglas discretas forman parte del alcance de la comparación \cite{sera2013,liu2008}.

La ablación explica mejor la mejora que la estabilidad final por sí sola. En X1, retirar adaptación reduce la eficiencia de Combinación+ de 87,826\% a 76,761\%. Retirar memoria apenas modifica la energía, pero aumenta el rango de 0,185 a 1,450 mW. Mantener el sondeo añade 6,781 puntos porcentuales en X3 y resta 0,707 en X5. La elección modifica la secuencia del supervisor; sus efectos no son contribuciones aditivas independientes. Evaluar conjuntamente energía y oscilación evita presentar la reducción del rango como sustituto del aprovechamiento integral \cite{hohm2003,brito2013}.

R9 delimita la extrapolación del resultado. Meng V/I+ obtiene 96,209\% frente a 95,767\% de P\&O seleccionado, mientras Combinación+ queda en 94,755\%. Su eficiencia final es 75,214\% pese al rango pequeño: una referencia estable puede permanecer en una región inferior al GMPP. Hubo dos exploraciones, incluida una auditoría completa, pero estos registros no bastan para atribuir toda la pérdida a un solo mecanismo. El controlador no se reajusta con R9. Los diez perfiles anteriores son desarrollo de la combinación final; este único contraste posterior al cierre no establece una capacidad general de seguimiento.

La contribución es incremental: reglas propias de refinamiento y retorno, integración evaluada y ablación trazable a \SI{50}{W}. La réplica publicada se conserva como referencia diferenciada. La comparación cuantifica cuándo los mecanismos ayudan o interfieren; no constituye una teoría nueva, una garantía de estabilidad ni una demostración de superioridad universal. Los cuatro candidatos de ganancia no equiparan retrospectivamente todo el esfuerzo de desarrollo de las familias comparadas ni demuestran un óptimo global.

La simulación incluye cuantización y latencia fija a \SI{25}{\celsius}, pero no ruido, tolerancias aleatorias ni cambios térmicos. Los rangos pequeños son indicadores numéricos, no límites de incertidumbre física. Al reducir el paso eléctrico en X5 se conserva el signo de la ventaja, pero la eficiencia de Combinación+ cambia 0,191 puntos porcentuales; no se establece convergencia general. Los registros experimentales de X1 y X3 corresponden al control base y a corridas sucesivas de dos estrategias. Las extensiones requieren validación física propia con repeticiones, incertidumbre y comparadores adicionales.
''',encoding='utf-8')
print('Discusion abreviada con mejoras, ablacion y limites medidos.')
