# Reproducir las extensiones de simulación

La presentación editorial identifica los diez perfiles como banco principal
de desarrollo. R9 se conserva como comprobación adicional: el artículo ofrece
un resumen breve y `Suplemento_R9.pdf` reúne el protocolo, la tabla completa,
la interpretación y las huellas de sus cuatro trazas. Sus resultados,
incluido el caso adverso de Adaptive Meng with probing, permanecen sin reajuste.

`preparar_tablas_mejora.py` reconstruye también ese resumen y la fuente del
suplemento mediante `generar_fragmentos` de `presentar_R9_como_adicional.py`.
La ejecución directa de este último fue una migración editorial única;
no forma parte de cada repetición de la evaluación. `compilar.ps1` genera
el artículo, la respuesta y el suplemento.

Requiere MATLAB/Simulink R2024b y Specialized Power Systems. Los modelos
originales y las 74 trazas de referencia permanecen intactos. Los nuevos
controladores utilizan el mismo panel nominal de 50.005 W y las mismas
entradas medidas V/I. No se modifica el firmware ni la evidencia física.

Desde la carpeta principal del proyecto, en MATLAB:

```matlab
addpath('simulacion_unificada/mejora_control');
seleccionar_extension('Combinacion_ext','X1_escalones_y_carga');
% O bien: seleccionar_extension('Meng_ext','E1_escalones_articulo');
```

El selector abre el modelo correcto y prepara su configuración y perfil.
`MPPT_50W_Extendido.slx` contiene Adaptive Meng y las ramas de referencia. El modelo
`MPPT_50W_Combinacion_Mejorada.slx` contiene la Adaptive Meng with probing, incluido
el retorno a un punto ya medido. No confundirlo con el prototipo V7 ni con
la primera combinación incluida en el modelo de Adaptive Meng.

## Protocolo y datos

- `protocolo_diseno.json`, `diseno_congelado.json`: pilotos y barrido de la
  primera versión; cuatro ganancias y los tres perfiles U2, PSC-M y X1.
- `seleccion_congelada.json`: ganancias únicas Adaptive Meng 0.032 y C+ 0.024.
- `ajuste.json` y `evaluacion.json`: datos de esa primera versión, incluidos
  todos los candidatos desfavorables.
- `protocolo_retorno.json`: modificación posterior a observar X5. La
  Adaptive Meng with probing conserva su ganancia; sus diez perfiles son desarrollo.
- `cierre_definitivo.json`: código y ganancias definitivos antes de generar R9.
- `retorno_completo.json`: diez perfiles con la combinación final.
- `ablacion_meng.json`, `retorno_ablacion.json`: quince retiradas de reglas.
- `perfil_reservado_R9.json`, `reservado_final.json`: un solo perfil R9
  de ocho segundos, generado una vez y evaluado tras el cierre, sin reajuste.
- `sensibilidad_final.json`: comparación emparejada de P&O y C+ en X5 con
  paso eléctrico de 1 us, conservando adquisición y promedio.
- `verificacion_final.json`, `verificacion_sensibilidad.json`: recomputación
  independiente de energía y comprobaciones de identidad y configuración.

Los MAT conservan señales, referencia externa, parámetros, código exacto,
configuración, versión de MATLAB y métricas. Los JSON incluyen sus huellas.
`datos` corresponde a la primera versión y Adaptive Meng; `datos_retorno` a versiones
del retorno; `datos_reservado` y `datos_sensibilidad` a sus ensayos respectivos.
La tabla final usa sólo las versiones identificadas en `cierre_definitivo.json`.
Los prototipos descartados se preservan y no se presentan como mejora.

## Reejecución

```matlab
test_extension;
test_retorno;
ejecutar_mejora('ajuste');
ejecutar_mejora('evaluacion');
ejecutar_retorno('completo');
ejecutar_retorno('ablacion');
ejecutar_mejora('ablacion_meng');
ejecutar_reservado_final;
verificar_mejora;
ejecutar_sensibilidad_final;
graficar_mejora;
```

Los ejecutores reutilizan un MAT existente sólo si coincide su código y
configuración. Para volver a simular una celda, conservar primero una copia
de su MAT y retirarlo de su ubicación de reutilización. No borrar ni volver
a sortear el perfil reservado ni modificar las ganancias para ese perfil.
No ejecutar varias instancias de MATLAB simultáneamente en este equipo.

Las tablas se reconstruyen con `preparar_tablas_mejora.py` después de las
verificaciones. `actualizar_documentos.py` documenta la migración desde la
versión anterior; se aplica una sola vez, no es parte de cada reproducción.
`version_anterior.zip` conserva las fuentes y PDF previos a las extensiones.

Una ventaja ante los pasos seleccionados no significa dominar todos los
ajustes clásicos. La tabla mantiene P&O/INC de paso 0.002 y sus excepciones,
además de la réplica, P&O with probing y Meng with probing. R9 es un solo perfil;
no constituye una demostración de superioridad universal.
