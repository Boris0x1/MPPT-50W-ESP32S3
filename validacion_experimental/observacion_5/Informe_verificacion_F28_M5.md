# Verificación de F28 para la observación M5

**1 de diciembre de 2026.** Dictamen de auditoría computacional. F28 se reprodujo y el recálculo independiente respaldó las cifras de M5 dentro del alcance experimental declarado. Se cotejaron el [manuscrito, §5.6, p. 18](https://github.com/Boris0x1/MPPT-50W-ESP32S3/blob/4b3a4c42b7990214575f458f33f27716305681c4/docs/manuscrito/main.pdf), las [respuestas, M5, pp. 13–14](https://github.com/Boris0x1/MPPT-50W-ESP32S3/blob/4b3a4c42b7990214575f458f33f27716305681c4/docs/respuestas/Respuestas_observaciones.pdf) y el [Suplemento S3, §9, pp. 17–18](https://github.com/Boris0x1/MPPT-50W-ESP32S3/blob/4b3a4c42b7990214575f458f33f27716305681c4/docs/suplementos/Suplemento_Incertidumbre.pdf). La Tabla D.1 del manuscrito identifica F28 en la p. 38.

## Reproducción del material publicado

Se confirmó la revisión en la rama principal de GitHub y se cotejó su árbol con el de una copia obtenida del servidor. Se extrajeron a una carpeta nueva el script F28 y los CSV 1, 3, 4, 5, 6 y 7 de esa revisión. Se ejecutó el script con Python 3.12.16, NumPy 2.5.5 y SciPy 1.18.1. Los cinco CSV derivados y el JSON regenerado coincidieron byte por byte con los publicados. Los seis CSV de entrada conservaron sus SHA-256. El recálculo independiente partió de esas mismas mediciones y cotejó 80 presupuestos por traza, 200 escenarios de covarianza y 20 contrastes. [Revisión auditada](https://github.com/Boris0x1/MPPT-50W-ESP32S3/commit/4b3a4c42b7990214575f458f33f27716305681c4) · [Registro F28](https://github.com/Boris0x1/MPPT-50W-ESP32S3/blob/4b3a4c42b7990214575f458f33f27716305681c4/validacion_experimental/observacion_5/validacion_hipotesis_M5_M6.json)

Para repetir la ejecución, use la revisión auditada, instale las versiones indicadas de NumPy y SciPy y ejecute desde la raíz **python validacion_experimental/observacion_5/validar_hipotesis_M5_M6.py**. El registro F28 enumera las rutas y las huellas de cada entrada y salida. [Script de F28](https://github.com/Boris0x1/MPPT-50W-ESP32S3/blob/4b3a4c42b7990214575f458f33f27716305681c4/validacion_experimental/observacion_5/validar_hipotesis_M5_M6.py)

El JSON regenerado y el publicado comparten el SHA-256 `68c408f17e07ae132189e21d6ffa45c8ddb5375be3d2a09bbd1ba8893973f3bf`. El registro F28 identifica también las cinco huellas de los CSV derivados.

## Coincidencias y discrepancias

| Comprobación | Recálculo independiente | Cifra publicada |
|---|---:|---:|
| Incertidumbre expandida nominal de potencia, k=2 | 1,171764–1,179001 % | 1,172–1,179 % |
| Incertidumbre expandida residual en el cociente, k=2 | 0,172901–0,185836 % | 0,173–0,186 % |
| Cota conservadora para X1, CI estable | 0,570244 pp | 0,570 pp |
| Cota conservadora para X3, CI estable | 0,606362 pp | 0,606 pp |
| Envolvente térmica del shunt | 0,051 % | 0,051 % |
| Pares Fluke dentro de límites aditivos, para los rangos supuestos | 4/4 | 4/4 |
| Pares Fluke con Eₙ ≤ 1 en tensión y corriente | 3/4 | 3/4 |
| Contrastes emparejados | 20 | 20 |

Las cifras cotejadas coinciden al nivel de redondeo publicado. Las cotas de X1 y X3 se reconstruyeron desde las trazas, los máximos de los barridos y la deriva de cada perfil con el modelo de S3, incluidos los desajustes específicos por corrida. En F28, estas cotas aparecen como umbrales de comparación. La diferencia mínima entre Adaptive Meng with probing y P&O en cinco bloques fue de 6,385985 pp en X1 y 7,776832 pp en X3. Como prueba de sensibilidad, se reprodujeron también las cotas de 4,264935 y 4,415790 pp del escenario extremo de temperatura del CI. Los mínimos de campaña superan esas magnitudes. [Tabla de cotas de S3](https://github.com/Boris0x1/MPPT-50W-ESP32S3/blob/4b3a4c42b7990214575f458f33f27716305681c4/validacion_experimental/observacion_5/presupuesto_actualizado_diferencias.csv) · [Recálculo independiente](cotejar_M5_independiente.py)

Los 17 intervalos de Student que excluyen cero corresponden a contrastes con el mismo signo en los cinco bloques. Su prueba exacta bilateral de inversión de signos da p = 0,0625. El menor p de Shapiro–Wilk es 0,091697. Con cinco bloques, estos resultados sustentan la interpretación exploratoria y dejan limitada la capacidad de detectar desviaciones de normalidad.


### Archivos para comprobar cada resultado

- Presupuestos absoluto y residual y sensibilidad a la correlación. Consulte [descomposicion_cancelacion_vs_03pct_M5_M6.csv](descomposicion_cancelacion_vs_03pct_M5_M6.csv); para los límites de X1 y X3 use [presupuesto_actualizado_diferencias.csv](presupuesto_actualizado_diferencias.csv), filas de CI estable y columna de correlación residual arbitraria.
- Contraste con Fluke y caracterización térmica. Revise [validacion_compatibilidad_fluke_y_termica_M5.csv](validacion_compatibilidad_fluke_y_termica_M5.csv) y los CSV originales [5](../../datos/5_Registros_Contrastacion_Fluke87V_vs_INA226.csv) y [6](../../datos/6_Caracterizacion_Termica_Shunt_R010.csv).
- Contrastes emparejados e IC por bloque. Revise [validacion_normalidad_noparametrica_20_contrastes.csv](validacion_normalidad_noparametrica_20_contrastes.csv) y el [CSV de la campaña](../../datos/1_Campana_175_Corridas.csv).

El [cotejo independiente](cotejar_M5_independiente.py) puede ejecutarse con NumPy, SciPy y pypdf. Desde la raíz, ejecute **python validacion_experimental/observacion_5/cotejar_M5_independiente.py**. Para cotejar exactamente los PDF de la revisión auditada, pase como argumento la raíz de una copia de esa revisión. El script imprime el resultado en JSON.

## Alcance de las hipótesis

- **Propagación.** Las sensibilidades del cociente son 100/B y −100A/B², donde A y B son las energías capturada y de referencia. Su producto produce el término cruzado negativo del presupuesto de eficiencia. La cota conservadora de S3 se obtiene como dos veces la suma de las magnitudes de las contribuciones estandarizadas, sin fijar sus correlaciones residuales. [JCGM 100:2008, §5.2](https://www.bipm.org/en/doi/10.59161/jcgm100-2008e)
- **Cancelación.** Un factor multiplicativo estable aplicado a ambas energías se cancela algebraicamente en su cociente. El registro por bloques identifica la misma cadena INA226–R010. El cálculo usa correlación unitaria para los factores multiplicativos compartidos en el escenario nominal y explora otras correlaciones. Subsisten las derivas, la cuantización y las distintas sensibilidades a offsets. Los cambios intrabloque de 2,5 mV y 1 mA son hipótesis de sensibilidad. La escala residual de 0,173–0,186 % está condicionada a ese modelo. [Ficha técnica del INA226, §5.5](https://www.ti.com/lit/ds/symlink/ina226.pdf)
- **Shunt.** Los máximos medidos fueron de 0,015981 % a 6 s y 0,049940 % a 60 s. La cota sube a 0,050939 % al incluir el redondeo de ambos extremos registrados. Su redondeo por exceso da 0,051 %. La transferencia a toda la campaña es una hipótesis basada en el dominio ensayado.
- **Fluke.** A 5,01 V, la diferencia de 25 mV queda dentro del límite aditivo de 25,64 mV, y Eₙ,V = 1,194 supera la unidad bajo el escenario rectangular independiente. El criterio aditivo es sensible al rango supuesto. Si se ensaya como alternativa el rango de 6 V para ese punto, el límite baja a 16,64 mV y Eₙ,V sube a 1,593. Ese rango alternativo es un escenario de sensibilidad. El contraste tiene alcance funcional y carece de trazabilidad acreditada. [Manual Fluke 87V, tablas 11 y 13](https://media.fluke.com/72b063d9-22bd-44a7-a91b-b2c100f399c5_original%20file.pdf)

**Conclusión.** La comprobación de F28 queda completa. La concordancia numérica y el análisis de sensibilidad sustentan el cierre técnico de M5 en el alcance documentado. La calibración acreditada y la cobertura metrológica de toda la campaña quedan fuera de la verificación.
