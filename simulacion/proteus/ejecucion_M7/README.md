# Evidencia vigente M7

La ampliación de 4 de diciembre de 2026 está en [cierre_completo_M7](cierre_completo_M7/README.md): tres controladores C-equivalentes, cotejo en PC sin discrepancias, seis pruebas reales Proteus, supervisor completo, ciclo 20–30–20 ohm, calendario emulado de 2 ms y una planta multipico auxiliar. Consulte la [matriz vigente](matriz_equivalencia_M7b.csv), [informe](INFORME_VERIFICACION_M7.md) y [auditoría JSON](informe_verificacion_M7.json). Las mediciones físicas adicionales permanecen fuera de alcance.

## Documentación histórica conservada

Lo que sigue describe etapas anteriores, preservadas para trazabilidad. Sus comparaciones y diferencias de software no describen el núcleo corregido de la ampliación.

# Ejecuciones auxiliares de M7 en Proteus

Los proyectos de esta carpeta se ejecutaron en **Proteus 8.13 SP0, Build 31525**, con el modelo **ESP32 DevKitC V4 1.1.2** de Electronics Tree y el motor `etree-esp32` **1.1.0**. Se conservan el diseño editable, el firmware exacto, el modelo SPICE del panel y los registros de la corrida. El [ZIP recibido](../Boost_ESP32_DevKitC_Compartir.zip) conserva el punto de partida.

| Carpeta | Configuración y hallazgo |
|---|---|
| [`ir2101_corregido/`](ir2101_corregido/) | Lazo cerrado con IR2101 alimentado. LO llega a 12,13 V en una captura. Entre 57,998 y 417,998 ms se obtienen 49,12 W de media y 98,36 % de seguimiento energético respecto al MPP del modelo. Entre 217,997 y 417,998 ms, la potencia media es 49,96 W con duty de 0,360 a 0,372. |
| [`ir2101/`](ir2101/) | Diagnóstico inicial con consigna cada 2 ms. LIN recibe el PWM y LO permanece plana. V+ y VB estaban en una red separada de la fuente de 12 V. |
| [`driver_ideal/`](driver_ideal/) | Mismo P&O y planta con una fuente controlada E1 de ganancia 12/3,3 en la ruta de compuerta. Se observa conmutación y un máximo transitorio de 49,52 W. La corrida se aleja después del MPP. |
| [`driver_ideal_promediado/`](driver_ideal_promediado/) | E1 y P&O con un intervalo de 20 ms por perturbación. El INA219AID se consulta cada 2 ms y se promedian las últimas cinco lecturas de cada intervalo. El osciloscopio registra 31,38 V en C en una captura puntual. El promedio de las muestras de potencia entre 57,998 y 497,997 ms es de 49,86 W. El cociente energético de esa ventana es 99,73 %. |

## Comparación adicional a STC

La [comparación con Adaptive Meng](comparacion_adaptive_meng/) ejecuta su regla local en el mismo circuito ordenado de P&O. En 58–398 ms, el seguimiento energético fue de 98,27 % con P&O y 99,49 % con Adaptive Meng. Ambas corridas promediaron 49,96 W en 218–398 ms. La carpeta contiene el proyecto ejecutado, el firmware, los registros de UART y la reproducción del cálculo.

## Pruebas focalizadas y equivalencia funcional

La [carpeta de M7.b](pruebas_focalizadas_M7b/) reúne la matriz auditable, la prueba de actualización del duty a 2 ms y el ensayo con carga variable. Cada prueba tiene su propio proyecto, firmware y registros. La prueba de carga incluye capturas de osciloscopio.

## Repetir la ejecución de P&O

1. Descargue el repositorio completo y conserve las carpetas. Instale la biblioteca de Electronics Tree y su motor para Windows x64 según el proveedor. Las distribuciones externas se obtienen del autor. [Modelo ESP32](https://electronicstree.com/esp32-library-for-proteus/) · [Motor 1.1.0](https://github.com/electronicstree/etree-esp32/releases/tag/v1.1.0)
2. Abra `ir2101_corregido/Boost_ESP32_DevKitC.pdsprj`. Mantenga el binario y los dos archivos del panel en la misma carpeta. En ESP1 revise **Firmware file** y seleccione `ESP32_mppt_po_promediado.merged.bin` si Proteus pide localizarlo. El archivo con sufijo `_corrida.pdsprj` conserva la disposición previa a ordenar los cables. `netlist_verificada.json` identifica las redes de ambas disposiciones y la corrección respecto al diagnóstico inicial.
3. Pulse **Run** y deje transcurrir al menos 0,83 s de tiempo simulado para cubrir la primera ventana archivada con IR2101. El terminal virtual recibe UART0 a 115200 baudios, 8N1. Si no se abre el instrumento, selecciónelo desde **Debug**. Proteus puede tardar más que el tiempo simulado por la sincronización de ProSPICE y QEMU.
4. En el circuito corregido, el osciloscopio mide LO antes de R2 en A, LIN en B, la tensión de carga en C y +12 V en D. Use 5 V/div, 2 µs/div y disparo por B. Consulte `osciloscopio_LO.jpg`. La repetición con el cableado ordenado se conserva en `telemetria_ordenado.csv` y su lectura puntual de 31,13 V en `osciloscopio_Vout.jpg`. [Manual del osciloscopio de Proteus](https://www.labcenter.com/documentation/mergedProjects/Instruments/Oscilloscope/Oscilloscope.htm)
5. Al detener, conserve `esp32model_ESP1.log` y `etree-esp32_ESP1.log` desde el directorio de archivos temporales de Windows. Para extraer y comprobar la telemetría, ejecute `python procesar_uart.py <registro.log> <salida.csv> --start-ms 40 --reference-w 50.00667625147193`. El CSV reproduce las tramas de UART0 y añade la marca de tiempo de Proteus. Los registros publicados enmascaran las rutas absolutas de la instalación y normalizan los finales de línea. El manifiesto identifica también los SHA-256 de los registros capturados antes de esos ajustes. [Configuración y huellas](verificacion_proteus_M7.json)

## Configuración y cálculo

- El PWM de LEDC sale por GPIO13. Se configura a 75 kHz y el motor informa 74,906 kHz. I²C del INA219AID usa GPIO27/SCL, GPIO26/SDA y la dirección 0x40. El diseño incluye dos pull-ups de 4,7 kΩ a 3,3 V y un shunt de 0,05 Ω. El firmware suma la caída del shunt a la tensión de bus para obtener la tensión del panel.
- En el circuito corregido, U1 tiene V+ y VB a 12 V y COM, HIN y VS a masa. LO llega a la compuerta del IRF540N a través de 10 Ω. La carga es de 20 Ω, L es de 220 µH y los capacitores son de 1000 µF y 110 µF. Las variantes con E1 se conservan como diagnósticos anteriores.
- El máximo de referencia es 50,0067 W. Se obtiene maximizando (V \cdot I) de la ecuación de diodo único y sus resistencias en `ZY50M2C-36.lib` a la temperatura de simulación de 27 °C indicada por la biblioteca para la curva STC. Para el cociente de seguimiento se integra la potencia de las tramas por trapecios desde la primera trama con `t_ms >= 40` hasta la última y se divide por 50,0067 W multiplicados por la duración de la misma ventana.
- Para regenerar el binario, extraiga `ESP32_prueba.merged.bin` del ZIP recibido, instale `littlefs-python==0.19.1` y ejecute `python empaquetar_firmware.py ESP32_prueba.merged.bin main.py ESP32_mppt_po.merged.bin`. Para la variante promediada, use `main_promediado.py` como entrada y `ESP32_mppt_po_promediado.merged.bin` como salida. El script preserva el resto de la imagen MicroPython y comprueba la copia del programa que la imagen ejecutará como `main.py`.
- La prueba utiliza un ESP32 clásico con LEDC, INA219AID e IR2101 y cubre P&O y la regla local de Adaptive Meng con irradiancia y carga fijas. El prototipo experimental emplea ESP32-S3, INA226, MCPWM e IR2110.
