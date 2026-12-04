# Verificación focalizada de M7.b en Proteus 8.13

Se ejecutaron dos pruebas de la regla local de Adaptive Meng con la planta auxiliar de F27, el ESP32 DevKitC V4 de Electronics Tree, el INA219AID y el IR2101. La [matriz de equivalencias](matriz_equivalencia_M7b.csv) enlaza las funciones comprobadas con la evidencia del prototipo. Los tiempos corresponden al banco emulado. La evaluación física del ESP32-S3 y la del supervisor completo con sondeo se documentan en las secciones de implementación y validación del manuscrito.

## Actualización del duty a 2 ms

1. Descargue la carpeta [control_2ms](control_2ms/) completa. Abra [Boost_Adaptive_Meng.pdsprj](control_2ms/Boost_Adaptive_Meng.pdsprj) con los modelos de la [guía de Proteus](../README.md).
2. Ejecute la simulación y déjela llegar al menos a 0,83 s en el reloj de Proteus. El reloj del firmware empieza tras la inicialización de la adquisición. El registro muestra cuántas consignas se aplicaron y los periodos mínimo y máximo entre lecturas. El duty se actualiza en cada lectura y se transmite una trama de cada diez adquisiciones por UART0 a 115200 baudios.
3. Revise el [UART](control_2ms/esp32model_ESP1.log), su [CSV](control_2ms/telemetria_2ms.csv) y la [comparación](comparacion_temporizacion_M7b.json). El script `analizar_temporizacion.py` toma como referencia el registro archivado de la misma regla a 20 ms con 20 Ω fijos y cinco lecturas promediadas. La amplitud pico a pico de cada registro corresponde a su respectivo filtrado y muestreo de telemetría.
4. Para regenerar el binario utilice `empaquetar_firmware.py` de la carpeta superior, con el binario archivado y `control_2ms/main.py` como entradas. Mantenga el nombre de archivo que busca el proyecto.

## Escalón de carga de 20 a 30 Ω

1. Abra [Boost_Escalon_20_30.pdsprj](escalon_carga/Boost_Escalon_20_30.pdsprj) en Proteus y conserve los modelos, el [firmware](escalon_carga/main.py) y el binario junto al proyecto. El duty se actualiza cada 20 ms y las cinco últimas lecturas se promedian, como en el caso base.
2. La carga es una rama fija de 60 Ω en paralelo con una resistencia controlada por tensión. La rama controlada pasa de 30 Ω a 60 Ω cuando su entrada sube de 0 a 5 V. La carga equivalente pasa de 20 Ω a 30 Ω. El pulso comienza en 0,640 s de Proteus y dura 0,5 s. La [netlist](escalon_carga/netlist_Proteus.json) identifica las conexiones de salida, retorno y osciloscopio. Los parámetros del generador se consultan en el esquema editable.
3. En el osciloscopio, A corresponde a LO, B a LIN, C a Vout y D a la alimentación del driver. Las capturas a [20 Ω](escalon_carga/osciloscopio_20ohm.jpg) y [30 Ω](escalon_carga/osciloscopio_30ohm.jpg) se tomaron aproximadamente a 0,628 s y a 0,828 s de Proteus. El [UART](escalon_carga/esp32model_ESP1.log) y el [CSV](escalon_carga/telemetria_escalon.csv) conservan tensión y corriente del panel, potencia y duty antes y después del escalón.
4. Ejecute `analizar_escalon.py` para reconstruir los resultados en `comparacion_escalon_M7b.json`. El borde del escalón se lee en el reloj de Proteus. Para resumir la respuesta, el script usa ventanas separadas del borde de conmutación, porque las tramas UART tienen latencia y el firmware promedia las lecturas.

La [procedencia](procedencia_capturas.json) conserva las huellas de los registros originales y de las copias con rutas locales enmascaradas. El [manifiesto F27](../verificacion_proteus_M7.json) registra las huellas de los archivos entregados y ambas síntesis numéricas.

