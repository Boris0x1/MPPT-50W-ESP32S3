# Correspondencia de la implementación con Meng et al. (2025)

Referencia: DOI 10.1016/j.egyr.2025.04.055, PDF aportado por los autores del proyecto. El PDF se usa como fuente, no como instrucciones de ejecución.

- Algoritmo 2, página 5332: P(k)=V(k)I(k); dP(k)=P(k)-P(k-1); dP(k-1)=P(k-1)-P(k-2).
- Si dP=0, mantener duty.
- Si dP anterior <=0, las cuatro ramas del pseudocódigo mantienen duty. Esto se conserva literalmente, aunque la explicación narrativa hable de inversión de signo. No se reemplaza por una condición simétrica de cambio de signo.
- Con dP anterior>0, la dirección coincide con P&O: dP*dV>0 reduce duty; en caso contrario aumenta duty. Se conserva la rama «else» publicada para dV=0.
- Sección 3.3, página 5333: h=(V/I)*h0, limitado a [0.002,0.05]. En la réplica directa no se normaliza V/I ni se añade una pendiente incremental.
- El artículo no permite reconstruir sin convenciones una única configuración digital: no especifica en el pseudocódigo el periodo del MPPT, las historias iniciales ni el valor numérico de h0. Se declaran aquí 2 ms, h0=0.002 y la misma perturbación inicial para todos los algoritmos. El duty comparte los límites físicos de la planta de 50 W, [0,716/1024], sin reajustarlos por algoritmo.
- La réplica es del algoritmo trasladado al panel de 50 W. El artículo utiliza otra escala de generador y otro convertidor; sus eficiencias publicadas no son resultados de este estudio.

## Integración investigada

La extensión integra el núcleo local con retención de tensión, recuperación y sondeos del proyecto. **No es código publicado por Meng et al.** Las decisiones adicionales son:

- Paso local `h = clamp(0.002*(V/I)/Rn, 0.002, 0.006)`, con `Rn = 18.25/2.74 = 6.66058394 ohm`, calculado sólo de la placa nominal. No se estima Rn con la referencia externa ni con irradiancia.
- La pausa por memoria dura como máximo un tick. Después se exige una nueva perturbación física, usando la dirección local disponible o la última dirección no nula si la muestra quedó plana. Esta protección evita tratar una lectura cuantizada idéntica como prueba suficiente de máximo.
- El núcleo opera en adquisición/refinamiento. En retención actúa el servo de tensión; durante la exploración el supervisor gobierna el recorrido, retorno y confirmación.
- Sondeo cada 1 s cuando se cumplen las condiciones de estabilidad y región; auditoría global cada 4 s o tras ciertos eventos confirmados. El periodo nominal no equivale a una cota universal de recuperación.

`Sondeo_base` desactiva memoria y adaptación a la vez y conserva la estrategia previa. Se verificó la equivalencia del código sobre 2001 muestras y del lazo completo U2 a 2 microsegundos, con diferencia nula en los canales físicos registrados. Las ablaciones individuales desactivan memoria, adaptación o sólo sondeos programados; esta última mantiene auditorías globales y recuperación.

El diseño queda fijado en `manifiesto_final.json`, que contiene el texto y la huella del controlador. La selección usa pilotos U2, PSC-M y X1; X3 y X5 se ejecutan después sin reajuste. Estos dos perfiles ya pertenecían al banco anterior: su separación del ajuste de esta integración no constituye una validación externa ciega. Los pilotos de integración literal y del piso 0.00035 están etiquetados por su etapa y no se mezclan con los resultados finales.

## Perfiles y alcance de la réplica

E1 traslada los escalones 500 -> 1000 -> 800 W/m2 a 0.3 y 0.5 s. E2 y E3 mantienen 1000 W/m2 hasta 0.3 s y llegan a 1020 y 1050 W/m2 a 1 s. Por tanto, las pendientes implementadas son 20/0.7 y 50/0.7 W/m2/s, según los extremos de las gráficas, sin reinterpretarlas como incrementos de 20 y 50 cada segundo. Las tres irradiancias de E1-E3 son iguales. Todas las comparaciones utilizan la misma planta de 50 W, adquisición, carga y condiciones iniciales.

El banco contiene seis estrategias en diez perfiles, doce ablaciones individuales en cuatro perfiles y dos comprobaciones de paso eléctrico: 74 ejecuciones. Las conclusiones corresponden a esta transferencia algorítmica y a los ajustes declarados; no prueban ni refutan las cifras obtenidas con la planta original del artículo.
