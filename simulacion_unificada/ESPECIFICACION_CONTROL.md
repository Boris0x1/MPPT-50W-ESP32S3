# Reglas del banco común de 50 W

Esta descripción corresponde al diseño fijado en `manifiesto_final.json`. Las unidades son SI. El texto del controlador incluido en cada MAT identifica exactamente las reglas ejecutadas.

## Medidas, inicio y límites comunes

- Entradas medidas: tensión y corriente del panel. Además se dispone del reloj local y de constantes de configuración.
- Adquisición cada 2 ms: corriente y tensión se integran en ventanas sucesivas de 140 microsegundos. El par se deposita en un búfer tras 1 ms y se usa en el siguiente tick. Se aplican pasos de cuantización de 0.25 mA y 1.25 mV.
- El duty inicial es 0.4; la búsqueda comienza a los 20 ms. La primera perturbación reduce duty en todas las estrategias. Las historias iniciales se actualizan con las muestras recibidas.
- Intervalo permitido: 0 a 716/1024. Una medida no finita, V < 0.1 V o I < 0.001 A impide decidir una perturbación. No se emplea una división por una corriente próxima a cero.
- El mismo bloque PWM de 75 kHz y cuantización de 10 bits se utiliza en todas las comparaciones. La acumulación fraccionaria de periodos y duty conserva la consigna media pese a la discretización eléctrica.

## Controles locales

P&O usa h = 0.002. Si deltaP y deltaV tienen el mismo signo lógico, reduce duty; en la otra rama lo aumenta. Cuando deltaP = 0 mantiene duty. La rama deltaV = 0 respeta el `else` del pseudocódigo publicado.

INC usa I + V*deltaI/deltaV y un paso de 0.002. Las tolerancias son 0.0001 V para deltaV, 0.002 A para la condición de conductancia y 0.00001 A para deltaI cuando deltaV es despreciable. No se optimizan esos umbrales por perfil.

`Meng_fijo` aplica la dirección de P&O únicamente cuando deltaP previo > 0 y deltaP actual no es cero. `Meng_VI` conserva esa regla y usa h = clamp(0.002*V/I, 0.002, 0.05). La correspondencia y las convenciones no especificadas en el artículo se explican en `CORRESPONDENCIA_ARTICULO.md`.

## Supervisor común a sondeo e integración

1. **Adquisición y refinamiento.** El núcleo local llena una ventana de 32 pares (64 ms). Se comparan las medias de las dos mitades y se comprueba el rango de tensión y duty. La retención sólo puede comenzar tras 120 ms en este estado. Los umbrales de quietud son: diferencia de potencia <= max(0.09 W, 1.1% de P), diferencia de tensión <= max(0.07 V, 1.1% de V), rango de duty <= 0.016 y rango de tensión <= 0.80 V.
2. **Retención.** El servo conserva una referencia de tensión usando ganancia 0.0016, cambio máximo de duty 0.0035 por tick y banda muerta max(0.035 V, 0.25% de Vref). La tensión filtrada usa coeficiente 0.30. Los canales rápidos P/I usan 0.20 y sus anclas lentas 0.035. El detector compara cambios de tensión, potencia y corriente; exige cuatro confirmaciones antes de salir de retención. El reloj y las medidas locales determinan la decisión; no se identifica directamente la causa física del evento.
3. **Recuperación local.** La recuperación acotada usa adelanto de tensión y dura como máximo 82 ms, tras lo cual vuelve a refinamiento. Una variación importante de la referencia puede solicitar una auditoría global; la solicitud caduca si deja de ser relevante.
4. **Exploración.** Se habilita cuando la referencia está estable y la región admite un recorrido útil. La auditoría completa vence cada 4 s; puede adelantarse tras ciertos eventos con separación mínima de 1.20 s. El sondeo vence cada 1 s y visita un lado de tensión. En la región de baja tensión se alternan una visita corta y otra profunda; fuera de ella se alternan direcciones. Estas condiciones pueden retrasar una visita: 1 s no es una garantía de recuperación.
5. **Selección y retorno.** El recorrido cambia duty como máximo 0.018 por tick y utiliza el menor valor de dos potencias consecutivas como puntuación. Una mejora debe superar max(0.08 W, 1.2% de la potencia retenida). Se retorna a la región candidata y se confirma con ocho muestras asentadas. Si no se confirma, se recupera la referencia anterior o se refina localmente. El registro de energía incluye recorrido, retorno y confirmación.

En `Sondeo_base`, el núcleo de adquisición/refinamiento es P&O de paso fijo. En `Integrado`, ese núcleo utiliza memoria de potencia con pausa máxima de un tick y h = clamp(0.002*(V/I)/(18.25/2.74), 0.002, 0.006). El servo de retención y los estados de exploración permanecen iguales.

## Ablación

| Variante | Cambio respecto a `Integrado` |
| --- | --- |
| `Sin_dos_pasos` | Desactiva únicamente la pausa por memoria de potencia. |
| `Sin_adaptativo` | Fija el paso local en 0.002. |
| `Sin_sondeo` | Desactiva sólo las visitas periódicas de un lado; conserva las auditorías completas y la recuperación. |
| `Sondeo_base` | Desactiva memoria y adaptación conjuntamente; equivale al supervisor previo. |

Las ablaciones individuales se ejecutan en U2, X1, X3 y X5. No representan contribuciones aditivas: al cambiar el tiempo de refinamiento también puede cambiar el instante en que el supervisor habilita una exploración.

## Evaluación

La potencia física es VI antes de la adquisición. Se registra su promedio por bloques de 1 ms cada 0.1 ms, sin filtrar adicionalmente las curvas de las figuras. La integral utiliza ese registro retenido y la misma referencia externa retenida para todos los controles. El denominador procede del máximo estático de cada patrón de irradiancia, no del valor nominal de placa.

La eficiencia energética integra desde t = 0 hasta el fin del perfil. La recuperación es el primer intervalo que supera el 95% del GMPP durante 50 ms consecutivos, después de excluir el primer milisegundo de cada evento; si no ocurre antes del siguiente evento se informa como censurada. La ventana final es [tf - 0.18, tf - 0.01] s. El rango pico a pico del error usa VI sin promediar y la referencia externa en esa ventana; durante una rampa incluye tanto oscilación como deriva del seguimiento. El recuento de exploraciones incluye inicios en [0, tf), excluyendo un disparo exactamente en tf porque su excursión no se observa; el registro de eventos conserva también ese disparo de frontera.

Las pruebas son deterministas y no generan estimaciones de dispersión entre ensayos. Las dos repeticiones de paso eléctrico conservan las ventanas de promedio y adquisición, y el registro sin promediar cada 2 microsegundos; comprueban sensibilidad numérica en dos perfiles, sin demostrar convergencia general.
