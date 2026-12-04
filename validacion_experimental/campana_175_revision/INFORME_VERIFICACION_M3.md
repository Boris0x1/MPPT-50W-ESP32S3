# Verificación automática de cumplimiento de M3

**Resultado:** 955/955 comprobaciones aprobadas; código de salida 0.

M3.a y M3.b son los dos requisitos originales. M3.c y M3.d organizan las comprobaciones de soporte; no se presentan como nuevas solicitudes del evaluador. La auditoría comprueba los registros archivados y su correspondencia documental, sin generar mediciones, curvas I-V ni simulaciones.

| ID | Verificación | Conteo | Estado |
|---|---|---|---|
| M3.a | P&O with probing | 25/25 corridas; 5 perfiles; 30 contrastes con seis comparadores | CUMPLE |
| M3.b | Ablación sin sondeo periódico | 25/25 pares; 50 corridas; 4 pares MAT existentes | CUMPLE |
| M3.c | Integridad de 175 corridas y 35 grupos | 175/175 identificadores; 35 grupos; 25 bloques balanceados | CUMPLE |
| M3.d | Antecedente histórico y límites temporales/E1 | 8 trazas + 167 resúmenes; 2 rectificaciones; antecedente F24 separado | CUMPLE |

## P&O con sondeo y ablación

Los 25 registros de Sondeo previo corresponden a P&O with probing: catálogo 5, ID serie 7 e índice interno 5. El catálogo de CSV8 no representa los valores transmitidos al ESP32-S3. Los identificadores se contrastan con F26, las cabeceras C y la Tabla D.2.

La ablación compara 25 pares por bloque. Los flags documentados M, A y F, la recuperación, las auditorías, la ganancia 0,024 y el resto de la configuración se conservan; solo se retira el sondeo periódico. La cadena parametro_ajuste refleja también el cambio de T_s; no se exige que esa cadena sea literalmente igual. Los IDs y nombres de las dos estrategias identifican configuraciones distintas, no otros cambios funcionales del vector cfg.

| Perfil | Final - sin sondeo (pp) | Energía (J) | Exploraciones final/sin sondeo |
|---|---:|---:|---:|
| E1 | +0.738788313 | +0.275531400 | 0/0 |
| U2 | -0.034420111 | -0.034200000 | 0/0 |
| X1 | +6.690392398 | +6.604801800 | 2/1 |
| X3 | +8.804222559 | +7.536514000 | 4/0 |
| X5 | -0.903213049 | -0.688431800 | 3/0 |

Los cuatro pares MAT respaldan la contraparte numérica: cambian solo cfg(10). X1/X3 conservan un efecto positivo y X5 uno negativo, con magnitudes distintas a la campaña. En U2, el efecto numérico es prácticamente cero y el intervalo experimental incluye cero: no se afirma igualdad estricta de signo ni una equivalencia con margen predefinido.

## Integridad y límites conservados

Se recalculan los 175 cocientes y las medias, desviaciones estándar muestrales e IC95 de Student de los 35 grupos, que cumplen la tolerancia 1,5e-6 frente a CSV2. En CSV1, 171/175 filas cumplen ese umbral fijo. Las cuatro restantes (EXP-2026-011, EXP-2026-039, EXP-2026-114 y EXP-2026-137) tienen residuos de 1,57 a 1,74e-6 pp y se aceptan por compatibilidad aritmética de redondeo, según el criterio confirmado por el autor. Se intersecta el intervalo del cociente generado por media unidad del último decimal de E_PV con el intervalo de media unidad del último decimal de eta; se conserva la referencia asignada en CSV7. El JSON conserva los cuatro excesos y sus intervalos. Esta compatibilidad no demuestra qué cifras existían antes de exportar ni se trata como exactitud instrumental. No se afirma que las 175 filas cumplan el umbral fijo. Los campos históricos de incertidumbre de CSV1/CSV2 no se usan como presupuesto instrumental: este se documenta separadamente en S3 y F28.

CSV3 conserva 5002 filas temporales: 2001 instantes en X1 y 3001 en X3, con cuatro series por perfil, ocho corridas de repetición 3 en total. No son 5002 muestras por cada corrida. Las otras 167 corridas conservan resúmenes. Se reintegran las ocho series, se coteja P=VI y se aplica el 95 % del GMPP durante 50 ms, excluyendo el primer milisegundo tras el evento.

Se mantienen las rectificaciones derivadas de EXP-2026-046 (>0,740 s) y EXP-2026-044 (>4,870 s). Los valores originales no se borran ni se extrapolan las censuras a ensayos sin traza. E1 conserva 0/0 exploraciones y una diferencia de causa no establecida, que no se atribuye al sondeo inactivo. El antecedente P&O/Meng with probing (F24) no se mezcla con los 175 registros.

La bitácora procede de los registros conservados según la declaración de los autores. Se cotejan sus fuentes y los 85 archivos vinculados al commit 79ff909, depositado después de las mediciones. Este cruce no aporta hashes leídos de binarios grabados, WCET medido ni una verificación temporal completa de las 175 corridas. La cadena Activa_sin_detencion_PWM se conserva como descripción declarada, sin interpretarla como prueba de plazos cumplidos.

## Reproducción

Requisitos: Python >=3.10, NumPy y SciPy.

```text
python validacion_experimental/campana_175_revision/verificar_cumplimiento_M3.py
```

Solo se regeneran matriz_cumplimiento_M3.csv, informe_verificacion_M3.json e INFORME_VERIFICACION_M3.md. El JSON contiene resultados individuales, grupos, pares, contrastes, trazas y los SHA-256 antes/después de todas las entradas.

## Discrepancias

Ninguna.
