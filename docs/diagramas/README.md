# Diagramas y correspondencia con el código MPPT

`Diagramas_MPPT.pdf` reúne ocho diagramas que documentan los controladores y las retiradas de mecanismos estudiadas en el manuscrito:

1. P&O.
2. INC.
3. Fixed-step Meng y Meng V/I: dos reglas de paso del algoritmo original.
4. Adaptive Meng.
5. P&O with probing.
6. Meng with probing, correspondiente a la integración base.
7. Adaptive Meng with probing: versión final y política de retorno convencional utilizada para comparación.
8. Configuraciones de ablación.

Las ocho láminas no representan ocho estrategias de la campaña física actual. Esta campaña comprende P&O, INC, Meng V/I, Adaptive Meng, P&O with probing, Adaptive Meng with probing y Adaptive Meng without periodic probing. Fixed-step Meng se estudia numéricamente. Meng with probing tiene un antecedente experimental separado de la campaña actual.

## Archivos de correspondencia

- `Correspondencia_diagramas_codigo.csv` conserva los 135 identificadores de nodo y sus etiquetas. Los núcleos publicados se localizan en `../../simulacion/nucleos_simulink/`, tomando la raíz del repositorio como base de las rutas del CSV. Las columnas `original_*` preservan las rutas, funciones y líneas del registro histórico.
- Para los nueve nodos de configuración de ablaciones se indican puntos de implementación de las banderas en los núcleos publicados. Esas líneas no se presentan como si fueran los ejecutores históricos. Las columnas `reference_source` y sus intervalos remiten a copias intactas de los ejecutores en `fuentes_referencia/`.
- `Correspondencia_estados_firmware.csv` enlaza S0–S5 de la versión final con sus implementaciones MATLAB/C y presenta las entradas C y los modos serie de los siete controladores físicos. La fase interna 5 se informa como fase 2 en el vector de diagnóstico; ambas se conservan diferenciadas en la tabla.
- `Configuraciones_ablacion.csv` identifica los mecanismos habilitados en cada variante. Desactivar el sondeo periódico no elimina la recuperación ni las auditorías globales completas.

Las rutas de ambos CSV se expresan desde la raíz del repositorio. Los números de línea se refieren a los archivos suministrados, contando las líneas delimitadas por LF; pueden cambiar si se reformatea el código. La versión de referencia del firmware es `firmware/MPPT_ESP32-S3_7_algoritmos/`.

## Uso de los ejecutores históricos

`fuentes_referencia/ejecutar_lote.m`, `ejecutar_mejora.m` y `ejecutar_retorno.m` se incorporan sin cambios para conservar la trazabilidad del banco y de las ablaciones. No son ejecutores autónomos: su reejecución completa requiere la estructura, manifiestos y datos históricos que referencian, fuera del paquete compacto de Simulink y códigos MATLAB.

Para preparar los casos de los siete controladores con la estructura compacta publicada, utilice las instrucciones de `../../reproducibilidad/`. La tabla de estados y los pseudocódigos explican la lógica; el código completo conserva las condiciones, saturaciones, memorias y prioridades de decisión.

Los archivos de este paquete de actualización deben sincronizarse con GitHub. Su preparación local no modifica automáticamente el repositorio remoto.
