# Procedimiento del banco experimental

Descripción incorporada el 18 de noviembre de 2026 durante la revisión de C5.
Esta ficha documenta el procedimiento comunicado por los autores; no sustituye
una bitácora contemporánea, registros de actuación ni certificados de calibración.
No se han generado ensayos nuevos para redactarla.

## Iluminación y sombreado

El banco utiliza iluminación LED dividida en tres zonas independientes, una
por cada grupo de 11 celdas del módulo de 50 W. Los drivers atenuables se
programaron con los tiempos de los perfiles: escalones comunes para E1,
rampas lineales para U2 y niveles distintos entre zonas para X1, X3 y X5.

Los niveles luminosos no se calibraron en W/m² ni se establecieron mediante
una medición radiométrica trazable. Cada condición se caracterizó eléctricamente
mediante los barridos I–V previos al bloque y su comprobación posterior.
Las irradiancias de los perfiles de simulación no se presentan como medidas
radiométricas del banco LED. No se atribuye al banco una clasificación como
simulador solar calibrado.

Los archivos aportados no contienen medidas independientes del tiempo de
respuesta de los LED ni de su contribución térmica. La temperatura del panel
se describe mediante los valores conservados en la campaña, sin atribuir su
estabilidad a una ausencia de calentamiento demostrada.

## Carga de salida

En CN2, a la salida del Boost, se conectó una resistencia de potencia de 20 Ω
en serie con otra de 10 Ω, puenteada por un MOSFET. El puente cerrado mantiene
20 Ω. En los perfiles fijos se mantuvo cerrado. En X1 el temporizador abrió
el puente en 1,67 s para obtener 30 Ω y lo cerró en 3,17 s para volver a 20 Ω.
Esta descripción del circuito de ensayo se distingue de las ramas seleccionables
que también admite la configuración del firmware.

## Comprobación instrumental y trazabilidad

La contrastación estática utilizó un Fluke 87V del laboratorio y conserva los
cuatro pares de lecturas del CSV 5. No se registraron las fechas de esa
contrastación ni de la caracterización térmica del shunt. No se conservan
el número de serie ni un certificado de calibración vigente del multímetro.
Esos campos se indican como **no documentados**.

El contraste se presenta como verificación funcional de rango, sin acreditar
una calibración certificada, exactitud individual ni cobertura uniforme del
0,3 %. Las lecturas originales permanecen intactas. El tratamiento condicional
de las especificaciones y la incertidumbre se conserva en el suplemento S3.
