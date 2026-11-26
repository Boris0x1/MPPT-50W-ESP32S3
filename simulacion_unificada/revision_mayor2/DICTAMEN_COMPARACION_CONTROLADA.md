# Comparación controlada para la Observación mayor 2

**Estado:** Corregida en el alcance de la comparación principal con ajuste escalar común.

La alternativa correctiva se resuelve reorganizando la comparación principal; no se rediseñó ni se simuló ningún algoritmo. Adaptive Meng with probing, su retorno y todos los datos anteriores se conservan.

La comparación de presupuesto común se limita a P&O, INC, Adaptive Meng y Adaptive Meng with probing **previa al retorno acelerado**. No se atribuye el mismo presupuesto de desarrollo a la versión final.

La recomendación literal del apartado 5, observación mayor 2, es:

> Add a baseline step sweep or a fair tuning protocol and report comparative results under equivalent tuning budgets.

El dictamen anterior sobre la versión final no se revoca: su desarrollo del retorno sigue sin un presupuesto total equiparado. La corrección consiste en reconstruir una comparación principal distinta, usando el cierre inicial ya archivado y el mismo presupuesto escalar. La final queda separada como evolución de desarrollo y se conservan sus comprobaciones posteriores.

## Regla de reconstrucción y ausencia de selección por resultados

La versión previa es exactamente la vinculada a `mejora_control/seleccion_congelada.json`, con código SHA-256 `6fb54ca0c6caa40a921162131cbf3ee5a48a5c19ce650d8a9c11e804e07dc257`, modo 8 y ganancia 0,024. Meng with probing es la integración de referencia y no debe confundirse con esta versión previa de Adaptive Meng with probing. La regla usa el cierre existente, no el resultado de los perfiles. Se utilizan todos los tres perfiles A y todos los siete perfiles E declarados en los dos protocolos originales. No se elimina PSC-D, X5 ni ninguna pérdida.

## Presupuesto comprobado

| Control principal | Parámetro | Candidatos | Ajuste | Celdas | Selección única |
|---|---|---|---|---:|---:|
| P&O | h | 0,001; 0,002; 0,004; 0,008 | U2, PSC-M, X1 | 12 | 0,004 |
| INC | h | Los mismos | Los mismos | 12 | 0,004 |
| Adaptive Meng | κ | 0,008; 0,016; 0,024; 0,032 | Los mismos | 12 | 0,032 |
| Adaptive Meng with probing (conventional return) | κ | Los mismos | Los mismos | 12 | 0,024 |

Hay 48 celdas de selección y 28 celdas posteriores (cuatro controles por siete perfiles), respaldadas por 76 MAT únicos ya existentes y por la auditoría anterior de sus energías. Todos los candidatos y celdas se incluyen. Reutilizar un MAT verificado no añade un candidato ni cambia el presupuesto. Las regresiones comprueban el ejecutor; no son oportunidades adicionales de selección.

El objetivo es la media aritmética de ηE con igual peso por perfil; se conserva un escalar por controlador, con la misma planta, adquisición y condiciones iniciales. La equivalencia es de ajuste escalar condicionado al código congelado. No es igualdad del desarrollo histórico completo, de complejidad, ni garantía de que los rangos discretos contengan un óptimo global.

## Resultados de la comparación principal

| Conjunto | P&O | INC | Adaptive Meng | Adaptive Meng with probing (conventional return) |
|---|---:|---:|---:|---:|
| Siete perfiles E, posteriores a la selección | 93,532436 | 93,529654 | 94,605215 | 95,783382 |
| Diez perfiles, descripción del banco | 93,678614 | 93,677065 | 94,765098 | 95,561536 |

Los perfiles E son E1, E2, E3, PSC-F, PSC-D, X3 y X5. Ya eran conocidos y no son una validación externa ciega. Se los separa porque no intervienen en el criterio de selección escalar de estas cuatro implementaciones. La media de los diez incluye los tres perfiles de ajuste y se conserva con ese alcance.

## Versiones, perfiles de desarrollo y cierres

| Etapa | Evidencia de desarrollo o selección | Evaluación posterior admisible |
|---|---|---|
| P&O/INC | Barrido de cuatro pasos en U2, PSC-M, X1; selección congelada | Siete perfiles E con el paso único; banco conocido |
| Adaptive Meng y Adaptive Meng with probing (conventional return) | Cuatro pilotos documentados en U2/X1; cierre de código; cuatro ganancias en U2/PSC-M/X1 | Los siete E con ese código y ganancia; no independencia histórica de los perfiles |
| Retorno de Adaptive Meng with probing | X5 motivó la modificación; X3 descartó el retorno acelerado en ambas direcciones; se ensayó la regla direccional y se repitieron los diez perfiles | Las diez ejecuciones finales describen desarrollo; no son una prueba independiente |
| Cierre final y R9 | Cierre con hash del código y ganancias; R9 conserva ese hash y una única semilla/perfil | Cuatro controles congelados en R9, sin reajuste; un único caso adicional |
| Sensibilidad posterior de la ganancia final | Doce celdas en U2/PSC-M/X1 y una regresión; mejor κ sigue en 0,024 | Comprobación descriptiva posterior, no selección prospectiva ni igualación del desarrollo del retorno |

Se documentan los perfiles comprobables; no se afirma que fueran las únicas fuentes de información usadas en decisiones históricas. En particular, los diez escenarios ya existían antes del desarrollo de la versión final. La igualdad de la fecha archivada del cierre y del perfil R9 no se presenta como prueba cronológica independiente: la dependencia verificable es que R9 incluye la huella del cierre y el ejecutor comprueba código y ganancias.

## Evolución conservada, con resultados adversos

| Perfil | C+ previa (%) | C+ final (%) | Cambio (pp) |
|---|---:|---:|---:|
| E1 | 95,932766 | 95,932766 | -0,000000 |
| E2 | 96,682445 | 96,682445 | 0,000000 |
| E3 | 96,675072 | 96,675072 | -0,000000 |
| U2 | 98,662471 | 98,662471 | 0,000000 |
| PSC-F | 98,258457 | 98,293429 | 0,034972 |
| PSC-M | 98,643214 | 98,620167 | -0,023048 |
| PSC-D | 93,872592 | 93,872592 | 0,000000 |
| X1 | 87,826002 | 87,826002 | 0,000000 |
| X3 | 90,472740 | 90,442809 | -0,029931 |
| X5 | 98,589602 | 98,802374 | 0,212772 |

La media de los diez cambia de 95,561536 % a 95,581013 % (0,019476 pp). El efecto del retorno es desfavorable en PSC-M y X3 y favorable en PSC-F y X5. No se atribuye un efecto idéntico en todos los perfiles.

En X5, C+ previa queda por debajo de los clásicos seleccionados; la final obtiene una ventaja nominal pequeña. En PSC-D se conserva INC a 0,002 por encima de las extensiones. R9 conserva la pérdida de C+ final frente a ambos clásicos y su limitación de recuperación. No hay una ejecución de C+ previa en R9; no se inventa ni se extrapola ese dato.

## Cumplimiento y alcance

Existe una comparación principal con presupuesto explícito equivalente que responde a la alternativa original del evaluador. La modificación posterior del retorno queda fuera de esa atribución y se presenta como evolución de desarrollo. Este cierre delimitado no certifica un presupuesto total equivalente para C+ final; tampoco exige ni demuestra superioridad universal.

No hacen falta simulaciones nuevas para la corrección mediante esta separación: **cero ejecuciones nuevas**. La necesidad de justificar la variante final se atiende con su presentación diferenciada y con R9 como comprobación adicional, sin convertirlo en selección o validación de generalización.

## Mínimo opcional para fortalecer una evaluación futura de la versión final

No se ejecuta este plan. Si se desea una comparación adicional realmente posterior a esta revisión, el mínimo es un perfil nuevo prefijado y cuatro simulaciones de P&O, INC, Adaptive Meng y C+ final. Incluir C+ previa requeriría una quinta simulación. Una sola condición sólo aporta una comprobación adicional; no prueba generalización ni equivalencia retrospectiva del desarrollo.

El protocolo común debe congelar antes del perfil los hashes de código/modelo y los parámetros, mantener presupuesto adicional de ajuste igual a cero, registrar dominio y semilla una sola vez y ejecutar todos los controles sobre el mismo perfil y condiciones. No se descartan ni se vuelven a sortear perfiles según sus resultados. ηE según la ecuación (10) es la métrica primaria; recuperación y oscilación son secundarias. Cualquier cambio posterior del código obliga a identificar otra versión y no reutilizar ese caso como evaluación independiente.

## Reproducción sin simulaciones

`comparacion_controlada.py` comprueba huellas y selección, reconstruye la tabla y los CSV y conserva la proyección completa de los 99 valores de la Tabla 9 anterior. No invoca MATLAB ni modifica MAT o controladores. `comparacion_principal.csv` contiene las cuatro columnas principales; `evolucion_retorno.csv` conserva las dos versiones por perfil; `comparacion_controlada.json` contiene los cierres y la evidencia.

## Ubicaciones verificadas y fuentes modificadas

- Manuscrito, página 5: secciones 3.3 y 3.5, selección, presupuesto y cronología de versiones.
- Página 6: sección 4.5, comparación principal y evolución posterior.
- Página 7: Tabla 8, sensibilidad de los clásicos. Página 8: Tabla 9, grupos, A/E, dos versiones y ambas medias.
- Las interpretaciones correspondientes se actualizaron también en resumen, discusión y conclusiones; se conserva el artículo de 13 páginas.
- Respuestas, página 2: observación mayor 2, respuesta, evidencias y estado. Los textos de las observaciones 1 y 3 se conservan literalmente, con sus referencias aún vigentes.

Fuentes del manuscrito: `main.tex`, `secciones/03_configuracion_validacion.tex`, `secciones/04_resultados.tex` (pie de figura y fila de evidencia), `secciones/05_discusion.tex` y `secciones/06_conclusiones.tex`. Fragmentos: `mejora_control/tabla_comparativa.tex` y `mejora_control/resultados_manuscrito.tex`. El generador `mejora_control/preparar_tablas_mejora.py` llama a esta reconstrucción para conservar la separación al regenerar las tablas. Se actualizan la fuente de respuestas y los índices de entrega. Los controladores, modelos y MAT permanecen intactos.

Los verificadores de `revision_mayor2` reconocen la tabla de diez columnas y comprueban las respuestas 1 y 3 por huella de sus secciones. El informe anterior se conserva en el respaldo `antes_comparacion_controlada_20261113.zip`.
