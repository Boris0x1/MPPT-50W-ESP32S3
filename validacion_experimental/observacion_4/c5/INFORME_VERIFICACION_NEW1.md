# Verificación instrumental complementaria de C5 / NEW-1

**Resultado: 1058/1058 comprobaciones aprobadas.** 0 discrepancias; 0 originales alterados.

Registros complementarios posteriores del 4 de diciembre de 2026. El Fluke 87V carece de certificado acreditado y número de serie archivados. Las condiciones y la fecha constan en los registros aportados; no se atribuye una calibración histórica contemporánea.

| Canal | n | Ganancia a ± SE | Offset b ± SE | R² | s_yx | Máximo residuo OLS |
|---|---:|---:|---:|---:|---:|---:|
| Tensión | 45 | 1.0001659053 ± 0.00003931 | -2.041365 ± 0.617487 mV | 0.9999999336 | 2.269374 mV | 6.289821 mV |
| Corriente | 45 | 1.0012229789 ± 0.00006211 | -0.452025 ± 0.095743 mA | 0.9999998345 | 0.414141 mA | 1.004844 mA |

OLS trata la referencia x como fija. Sus errores estándar son condicionales; las incertidumbres persistentes del multímetro no se reducen dividiendo por la raíz del número de lecturas. Se conserva cov(a,b) en la inversión. La ganancia de corriente (0,1223 %) se compara con el conjunto INA226–R010 ±1 %, no con la ganancia de 0,1 % del CI aislado.

Los 18 puntos cumplen En nominal <=1; máximo 0.209728. Se usan límites de especificación rectangulares, k=2, no incertidumbres acreditadas. Fluke: ±(0,05 % lectura+0,010 V) y ±(0,2 % lectura+0,020 A); Hi-Res no elimina el término de dígitos. La cuantización y las diferencias firmadas se verifican lectura por lectura; los relativos a referencia cero permanecen indefinidos.

CSV 5 conserva 4/4 pares dentro de la suma de límites y 3/4 con En<=1 simultáneo; En,V=1,194 a 5,01 V permanece sin suavizar. La condición de tensión a corriente nula fue declarada para el nuevo ensayo; CSV 17 no mide simultáneamente el otro canal y no demuestra la causa de la discrepancia histórica.

## Presupuestos separados

El presupuesto primario INA226–R010 no usa el Fluke ni el ajuste posterior. La tabla conserva las contribuciones primitivas, la repetibilidad por punto, el modelo alternativo OLS con su covarianza y la convención GMPP en grupos separados. No se suman tolerancias de ganancia ya absorbidas por el ajuste, ni se añade de nuevo cuantización/Tipo A a s_yx. La propagación alternativa de potencia presenta rho=0 y la cota rho=1 entre canales.

Ejemplo nominal 18,25 V / 2,74 A: U_abs primario(k=2)=1.169493 %. El escenario alternativo OLS es condicional, no sustituye ni reduce retrospectivamente la incertidumbre histórica.

## Robustez que permiten los archivos

Las 175 eficiencias, 35 medias, 20 contrastes emparejados y 20 razones de energía son invariantes a <1e-12 para 441 pares de ganancias comunes en [0,95;1,05]. El signo y la clasificación de los IC95 se conservan en 20/20 contrastes. Esto exige el mismo factor estable en ambos términos del cociente y no implica cancelación de offsets.

Para la transformación afín posterior solo son identificables ocho trazas completas y sus quince curvas de referencia originales: cambio máximo en eta_E=0.005040569 pp y en las cuatro diferencias de repetición 3=0.003282868 pp. Los cuatro signos se conservan. No se calcula significancia afín con n=5 a partir de un solo par por contraste.

Los otros 167 registros contienen energías resumidas; sin las integrales de V(t) e I(t) no puede identificarse el efecto de los offsets. No se afirma una corrección afín completa ni invariancia de los 20 IC95 tras dicha corrección. El usuario autorizó expresamente trabajar con estos registros y declarar este límite.

E_corr = [E - b_I ∫V dt - b_V ∫I dt + b_V b_I T] / (a_V a_I).

## Reproducción

Desde la raíz del repositorio, con numpy, scipy y matplotlib disponibles:

~~~text
python validacion_experimental/observacion_4/c5/analizar_caracterizacion_NEW1.py
python validacion_experimental/observacion_4/c5/generar_tabla_c5.py
python validacion_experimental/observacion_4/c5/verificar_cumplimiento_NEW1.py
~~~

El JSON contiene comprobaciones individuales y SHA-256. La matriz identifica el alcance. Los CSV originales, las simulaciones y el firmware físico permanecen intactos.

## SHA-256 de los artefactos

| Archivo | SHA-256 |
|---|---|
| 17_Caracterizacion_Instrumental_NEW1.csv | 02bfb5fd4d2306b326b103afc966be0cd933b8284fb96111f8cc24cd1ff81a32 |
| procedencia_NEW1.json | 9353b661c001d7b2a2ef2112cc595efca3399c457abdf5651954d72b3dcfaf8d |
| integridad_fuentes_NEW1.json | 4e0247c2b48dc3c20f1dcf75288476e8584c525a117dca337eace1b425bc2563 |
| analizar_caracterizacion_NEW1.py | 2493f543a3d2730bf85203881a3baa9dbb18558f598cab6eed5eb1135d9b8fbe |
| verificar_cumplimiento_NEW1.py | 02c3793c11250e4a94e3863b1a5b10980d696a51280025860b4d3044f90ebe4c |
| ajustes_lineales_NEW1.csv | b400b6c379f96aebcf007dbd7005a2a7fde11f23abdd37446373fb35c229fe9b |
| repetibilidad_18_puntos_NEW1.csv | 5446fb2f3f8c038d767ccf35e73122c853f56a9177e247d8882c4fcdbfd6729e |
| compatibilidad_4_puntos_historicos_NEW1.csv | 4f5ccd7ec47633c17e85c1233430bc98c68e5035c35225cceaf2d3d37a0afc6f |
| presupuesto_incertidumbre_NEW1.csv | 80fd4df24feabcd9ffdfc0838ab64f159e60637d1f200715aac98c6c8929dfa4 |
| sensibilidad_ganancias_20_contrastes_NEW1.csv | d89bc12b1d860729c4f8aff898d856511da117b232cc2db81fdf9982d1c5d86f |
| sensibilidad_afin_8_trazas_NEW1.csv | e82e9af4eb25217d4305e650a60f80380efc4bb862c1d74e7c1217c9c6fcce04 |
| sensibilidad_afin_4_pares_rep3_NEW1.csv | 1f70718b17fa1df19e0ed2bc36dc72fe2af3843ec5f3b9d526f455a369055413 |
| sensibilidad_afin_15_picos_NEW1.csv | 8c459364117069e2bdb597bed5aa8e99dbedad1bde30d0c7810f7d7a4789d972 |
| resultados_caracterizacion_NEW1.json | 956840194d807819094d93f734d0cb5ff77750882898f034421c0b21f30e59c5 |
| fig_caracterizacion_NEW1.pdf | da4405d7083da203fdab33aed29aa66892ca5f302ba60a130022296fe7f4bd7b |
| fig_caracterizacion_NEW1.png | 7e11ae33b35afbd9888d778354d5eb867a422f068ab79c5c6612bfb9de8224ba |
| tabla_ajustes_NEW1.tex | 127e87b3c7f0ad5cddd4000d438da40cd018dfb60700c1f466795d268cc239b9 |
| tabla_presupuesto_NEW1.tex | c59cec57ec73a77291f86f31913b309a5bb96bda28df722973e6aa7349ec13d5 |
| caracterizacion_NEW1_suplemento.tex | 3362967eb1fdfffa2632fdce37fcd47d57e4387819690456cdd3d045a630d578 |
| respuesta_NEW1.tex | 47a0ce845ae28894e4f0885b63c81a857286ea70e7e36a91ca2234c0324aa5d9 |
| generar_tabla_c5.py | 726780f50f6e7566120486c4b0621ac582f1d7626c25fefeead5b14231739b8b |
| tabla_C5.tex | 40003b0de6cfbe7fcfe89018ae3258e48811761407200fd5e3a290fd5ae49b0c |
| tabla_C5_configuracion_contrastacion.csv | 5ea2ba9335cf9fdccb0d45b880aea95e0ea7448e6159f8d1545d5542f5f70160 |
| verificacion_tabla_C5.json | 83a7e86535302bc7fb7e85b5f2bf3a184a81fbcc2d469b738205df0f5e6cc0f4 |
