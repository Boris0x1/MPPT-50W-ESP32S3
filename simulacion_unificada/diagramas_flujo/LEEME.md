# Diagramas de flujo MPPT

La entrega contiene ocho SVG editables, ocho PDF vectoriales individuales y un PDF conjunto de ocho páginas. Los textos visibles de las figuras están en inglés. El formato de página es A3 vertical y admite ampliación vectorial.

## Archivos y orden

| Página | Archivo | Contenido |
| --- | --- | --- |
| 1 | `01_PO.svg` | P&O, h=0,004 |
| 2 | `02_INC.svg` | INC, h=0,004 |
| 3 | `03_Meng_original.svg` | Fixed-step Meng y Meng V/I |
| 4 | `04_Meng_VI_plus.svg` | Núcleo mejorado, pendiente, contracción y memoria |
| 5 | `05_Sondeo_previo.svg` | Máquina de estados del supervisor previo |
| 6 | `06_Combinacion_base.svg` | Integración base y núcleo local con pausa acotada |
| 7 | `07_Combinacion_plus.svg` | Adaptive Meng with probing y políticas previa/final de retorno |
| 8 | `08_Ablaciones.svg` | Configuración de catorce variantes de las tres familias |

## Edición en Inkscape

1. Abrir el SVG correspondiente desde Inkscape.
2. Usar la tecla 5 para encajar la página y ampliar la zona que se quiere editar.
3. Las capas separan fondo, títulos, flujo y parámetros. Cada bloque y cada flecha conserva su grupo individual.
4. Para editar un rótulo, entrar en su grupo o usar la herramienta de texto.
5. Guardar el SVG después de los ajustes y actualizar el PDF correspondiente desde la versión editada.

Los nombres de las funciones y las referencias entre diagramas permiten seguir los módulos compartidos. La figura 5 representa transiciones entre llamadas. Las figuras 6 y 7 llaman a ese supervisor con sus núcleos y parámetros particulares.

Los bloques siguen una cuadrícula fija. Las flechas usan tramos horizontales y verticales. Los círculos con una misma letra continúan el flujo en el punto de entrada correspondiente. En la figura 5, los círculos S1–S5 conducen al estado del mismo nombre. Varias salidas pueden compartir un punto de continuación. Las condiciones se leen junto a cada salida.

El ZIP incluye copias de consulta de los controladores y ejecutores en `Codigo_referencia/`, con su estructura de rutas del proyecto. La regeneración de las figuras se ejecuta desde la carpeta original `simulacion_unificada/diagramas_flujo/` del proyecto.

## Correspondencia con el código

`Correspondencia_diagramas_codigo.csv` identifica cada bloque, su texto, archivo fuente, función y rango de líneas. `Configuraciones_ablacion.csv` fija M, A, S, F y el paso cuando se desactiva la adaptación.

El núcleo de Adaptive Meng procede de `mppt_extendido_50w.m`. Su función `fastRule` se contrasta con la misma función en `mppt_combinacion_mejorada_50w.m`. La combinación final procede de este último archivo. El manifiesto de verificación conserva las huellas de los archivos leídos.

La elección de familia en la figura 8 pertenece a la preparación del ensayo. Los parámetros se fijan antes de ejecutar el controlador y las historias se reinician al comenzar cada ensayo.

## Condiciones del supervisor

- La ventana de quietud contiene 32 muestras. Compara las medias de sus dos mitades, con umbrales de potencia `max(0.09 W,0.011 P)`, tensión `max(0.07 V,0.011 V)`, rango de duty 0,016 y rango de tensión 0,80 V. Al aceptar quietud se fijan Vref y los anclajes con la segunda mitad de la ventana y D pasa a su media Dcenter.
- La retención comienza tras al menos 120 ms de refinamiento en la familia base y 80 ms en Adaptive Meng with probing.
- El detector usa `max(|e|/0.80,min(relativeP,relativeI))`, con `relativeP=|Pfast−Pslow|/max(0.5,0.105 Pslow)` y `relativeI=|Ifast−Islow|/max(0.045,0.13 Islow)`. Una desviación al menos 1 tras 50 ms incrementa el contador. Por debajo de 0,65 se reinicia y, en la banda intermedia, decrece hacia cero. Exige cuatro confirmaciones. La recuperación S5 requiere además `|e|>0.65 V`, `|Ifast−Islow|>0.020 A` y signos opuestos entre ambas variaciones.
- La habilitación de exploración exige búsqueda global activa, al menos 50 ms en retención y desviación inferior a 0,65. Una auditoría completa requiere la tensión próxima a la referencia y vencimiento de su periodo, o una auditoría pendiente con separación mínima de 1,20 s.
- La tensión está lista cuando `|e|<max(0.18 V,0.02 Vref)`. En el límite superior se admite la alternativa `Dprev≥Dmax−0.002`, `e>0` y `|Ifast−Islow|<max(0.015 A,0.03 Islow)`.
- La región es elegible cuando `Vref>0` y se cumple `Vref<15 V` o `D≥0.58`. La región baja cumple `0<Vref≤8.5 V`. El sondeo exige además ausencia de auditoría pendiente, vencimiento del periodo, tensión lista o alternativa en el límite superior y `|Pfast−Pslow|<max(0.12 W,0.03 Pslow)`. En región baja exige margen de duty de al menos 0,06 hacia el límite inferior.
- En exploración se puntúa `min(P,Pprev)` después de 10 ms si la separación respecto de Vref es al menos `max(0.45 V,0.12 Vref)` y las dos tensiones difieren como máximo `max(0.30 V,0.065 V)`. Siete muestras en el extremo completan un tramo. Una auditoría completa visita ambos extremos.
- El sondeo corto puede terminar si la tensión supera la referencia en 0,50 V y la puntuación cae por debajo del 80% de la potencia retenida, o si alcanza una extensión de `max(2.4 V,0.35 Vref)`. Se exige que el mejor candidato no supere el margen de aceptación.
- El margen del candidato es `max(0.08 W,0.012 Pinc)`. Una muestra se considera asentada cuando `|e|<max(0.18 V,0.018 Vref)` y el cambio de tensión filtrada es menor de 0,07 V. La confirmación requiere ocho muestras consecutivas y conserva el límite de 260 ms. La rama de retorno acepta, rechaza o reinicia refinamiento según las pruebas de candidato y referencia previa representadas en las figuras 5 y 7.

## Retorno y ablaciones

La política final acelera exclusivamente el retorno a una referencia ya medida cuando el duty debe aumentar y se cumple `cfg(1)=0`. El límite es 0,100 por llamada. En los demás casos de aproximación de Adaptive Meng with probing se conserva 0,030. La variante previa establece `cfg(1)=1` y mantiene 0,030.

La primera decisión local de la figura 6 establece `localStarted=true`. En la figura 7, la aproximación y el servo convergen en la comprobación de confirmación o del límite de 260 ms.

La adaptación retirada fija h=0,002 en la familia base y h=0,004 en las extensiones. Desactivar el sondeo periódico pone `cfg(10)=0` y conserva búsqueda global, recuperación y auditorías. La memoria literal de Meng y la pausa acotada de las extensiones conservan sus condiciones específicas en los diagramas 3, 4 y 6.

## Reproducción de las figuras

La secuencia reproducible usa Python con ReportLab, pypdf y pypdfium2. Las fuentes Arial se leen de Windows.

1. Ejecutar `fuentes/preparar_diagramas.py` para preparar los nodos, las conexiones y su correspondencia con el código.
2. Ejecutar `fuentes/componer_y_exportar.py`. Este programa utiliza `disposicion_ordenada.py` para situar cada bloque en una cuadrícula fija y generar los ocho SVG, los ocho PDF individuales y el PDF conjunto.
3. Revisar visualmente las ocho páginas. La composición verifica que los bloques estén separados y que las flechas ortogonales eviten sus interiores.
4. Ejecutar `fuentes/verificar_y_empaquetar.py` para comprobar textos, conexiones, integridad de fuentes y límites de página, y actualizar el ZIP.

El PDF conserva textos, cajas y flechas vectoriales. El ZIP incluye los programas de la composición vigente. Los archivos intermedios de la disposición anterior que permanezcan en `fuentes/` pueden conservarse como antecedente.

La composición automática vuelve a producir las figuras a partir de sus fuentes. Para conservar ajustes manuales posteriores realizados en Inkscape, guardar una copia antes de regenerar.
