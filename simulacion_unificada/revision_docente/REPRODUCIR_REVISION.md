# Revisión de las observaciones de simulación

Esta carpeta añade sensibilidad al paso de P&O e INC y documentación de la
contribución. La combinación, las ablaciones, el modelo y el banco original
de 74 simulaciones permanecen iguales. El respaldo compacto
`fuentes_antes_revision.zip` permite recuperar las fuentes del artículo
restaurado, cuyo PDF original también está en el archivo aportado por los
autores en Descargas.

## Protocolo y selección

`protocolo.json` se guardó antes de las simulaciones adicionales. Define:

- Cuatro pasos candidatos iguales para P&O e INC: 0.001, 0.002, 0.004 y 0.008.
- Tres perfiles de ajuste comunes: U2, PSC-M y X1.
- Función objetivo: media aritmética de eficiencia energética de los tres
  perfiles, con igual peso por perfil. En empate a 1e-9 puntos porcentuales,
  se elige el paso menor.
- Un único paso por comparador, congelado antes de los siete perfiles
  restantes. No se selecciona un ganador distinto por fila.
- Los mismos parámetros del panel de 50.005 W, convertidor, adquisición,
  PWM, estados iniciales y ventanas de evaluación del banco original.

Los candidatos a 0.002 reutilizan los archivos originales después de
comprobar su SHA-256. Antes del estudio se repite E1/P&O/0.002 como
regresión del ejecutor. `regresion.json` documenta esa comprobación.

`seleccion_congelada.json` se escribe al terminar el ajuste y antes de las
ejecuciones de evaluación. Contiene los pasos elegidos, las puntuaciones,
la fecha y la huella del protocolo. No se modifica durante la evaluación.

El presupuesto es equivalente entre P&O e INC. Los controles adaptativos
mantienen su desarrollo histórico; no se reconstruye retrospectivamente
un presupuesto de desarrollo equivalente. Todos los perfiles eran
conocidos. Esta separación no es una validación externa ciega.

## Ejecutar y verificar

Usar una sesión nueva de MATLAB/Simulink R2024b Update 10 y Specialized
Power Systems. Desde `simulacion_unificada`:

```matlab
addpath('revision_docente');
ejecutar_revision;
verificar_revision;
```

El ejecutor carga el SLX original y modifica los parámetros del ensayo en
memoria. No guarda cambios en el SLX ni modifica el controlador original.
Los resultados anteriores solo se reutilizan si coinciden configuración,
protocolo y código. Las trazas quedan en `datos/` de esta revisión.

`verificar_revision` vuelve a integrar las 74 trazas originales y las
celdas adicionales mediante la suma explícita de trapecios, comprueba las
huellas de entrada, el panel, el paso eléctrico y la selección congelada.
La prueba de reglas de Meng y de equivalencia del supervisor también se
ejecuta al inicio del estudio.

Al terminar, regenerar tablas y conclusiones desde el proyecto:

```text
python simulacion_unificada/revision_docente/generar_resultados.py
```

Este generador solo necesita la biblioteca estándar de Python. El barrido
se calcula en Simulink, no mediante una aproximación externa de la planta.
Para regenerar las figuras históricas del banco original siguen siendo
necesarios NumPy, SciPy y Matplotlib, como indica `../REPRODUCIR.md`.

## Archivos de evidencia

| Archivo | Contenido |
| --- | --- |
| `barrido.json` | Las 24 celdas de ajuste, incluidas las reutilizadas |
| `resultados.json` y `resultados.csv` | Ajuste y catorce celdas de evaluación |
| `datos/*.mat` | Trazas nuevas y metadatos de configuración |
| `regresion.json` | Diferencia frente al caso original del ejecutor |
| `seleccion_congelada.json` | Selección previa a la evaluación |
| `verificacion.json` | Integración y comprobaciones independientes |
| `resumen.json` | Resumen derivado de los resultados, sin transcripción manual |
| `FLUJOS_CONTROL.md` | Diagramas de control y mapa de modos y ablaciones |
| `INDICE_ENTREGA.json` | Archivos de simulación y huellas para la entrega |

En cada MAT nuevo, `t`, `y` y `reference` conservan el registro promediado
usado en la energía. `t_raw` y `P_raw` conservan la potencia eléctrica sin
promediar de la ventana final usada para el rango. Se guardan código,
configuración, panel, perfil, versión de MATLAB, tiempo de ejecución y
huellas. Se omiten únicamente los otros canales eléctricos de alta tasa
que no intervienen en las métricas de este barrido, para limitar el espacio.

Las carpetas de compilación y caché se pueden regenerar y se retiran al
cerrar esta revisión. No son evidencia de resultados.

## Documento y alcance de la respuesta

`main.pdf` es el artículo actualizado. `Respuesta_observaciones.pdf`
relaciona cada observación atendida con la corrección y distingue las
tareas pendientes. Los diagramas resumidos también se incluyen en ese
documento de respuesta.

La contribución se formula como integración y ablación incremental.
La revisión no añade una teoría nueva de control ni una garantía de
superioridad universal. No se cambian resultados experimentales. La
documentación del firmware, las repeticiones, la incertidumbre y el montaje
se completarán en la revisión experimental a cargo de los autores.

El material está disponible localmente para entrega. Su difusión pública
mediante repositorio o depósito con URL/DOI no se considera realizada.
