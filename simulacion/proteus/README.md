# Montaje auxiliar del convertidor Boost en Proteus

La [ejecución documentada de M7](ejecucion_M7/) reúne los proyectos corregidos de Proteus 8.13, fuentes, binarios, registros UART, capturas y huellas. El ZIP de esta página corresponde al montaje recibido antes de esas correcciones.

La [ampliación vigente](ejecucion_M7/cierre_completo_M7/README.md) incorpora tres controladores cotejados con el C congelado, seis ejecuciones reales, supervisor completo, carga 20-30-20 ohm, calendario emulado de 2 ms y una planta multipico auxiliar. Las instrucciones siguientes describen el ZIP histórico, no la configuración de esas pruebas nuevas.

[Descargar el ZIP original](Boost_ESP32_DevKitC_Compartir.zip). Su SHA-256 es `9b6ff85cf5a2b781c038f358d2d5648092d554629fed7df37421ca0a15c5f968`. La [captura de partida](../../figuras/modelo_proteus/Proteus_Boost_ESP32_DevKitC.png) conserva ese diseño. El Apéndice F del [manuscrito](../../docs/manuscrito/main.pdf) muestra el esquema ordenado con IR2101 y los resultados en lazo cerrado. La [comparación complementaria](ejecucion_M7/comparacion_adaptive_meng/) añade la regla local de Adaptive Meng al mismo circuito.

| Archivo del ZIP | Función |
| --- | --- |
| `Boost_ESP32_DevKitC.pdsprj` | Proyecto editable de Proteus 8.13, versión indicada en el archivo del proyecto y en `LEEME.txt`. |
| `ESP32_prueba.merged.bin` | Imagen de prueba de MicroPython v1.26.1 para ESP32 clásico enlazada al proyecto. |
| `ZY50M2C-36.lib` | Modelo SPICE del panel a irradiancia fija. |
| `PANEL_ZY50M2C.LIB` | Biblioteca de Proteus del componente fotovoltaico. |
| `LEEME.txt` | Instrucciones suministradas con el proyecto. |

## Configuración para reproducir el montaje

1. Extraiga todo el ZIP en una sola carpeta. Mantenga el binario y el archivo SPICE junto al proyecto.
2. Instale el modelo ESP32 DevKitC V4 y el motor `etree-esp32` siguiendo la guía del proveedor. Ambos son dependencias externas. El ZIP carece de registro de la versión exacta del motor que se usó. [Biblioteca para Proteus](https://electronicstree.com/esp32-library-for-proteus/) · [Motor de emulación](https://github.com/electronicstree/etree-esp32)
3. Abra el proyecto y compruebe que la propiedad **Firmware file** del ESP32 apunta al `ESP32_prueba.merged.bin` de la misma carpeta y que el panel localiza `ZY50M2C-36.lib`.
4. Inicie la simulación en Proteus. Para documentar una ejecución, guarde el registro y las señales que permitan contrastar el PWM de entrada del driver, el pulso en la compuerta y la tensión de salida del Boost. [Documentación de Labcenter](https://www.labcenter.com/documentation/mergedProjects/VSM%20Simulation%20Manual/GRAPH_BASED_SIMULATION/The_Simulation_Process.htm)

## Alcance comprobado

La inspección del proyecto identifica INA219AID, IR2101, IRF540N, 6TQ045, un inductor de 220 µH y una carga de 20 Ω. El programa guardado en la imagen configura el PWM de GPIO18 a 75 kHz con `duty_u16=32768` y registra los ADC GPIO34 y GPIO35. Es una consigna fija. El programa archivado carece de transacciones I²C con el sensor y de control MPPT en lazo cerrado.

El prototipo de la campaña experimental utiliza ESP32-S3, INA226, MCPWM, IR2110 y 2SK2698. El ZIP recibido documenta el montaje auxiliar previo al alineamiento de pines y a la incorporación del lazo P&O. Los resultados de las correcciones y su alcance se documentan en la [carpeta de ejecución](ejecucion_M7/).

En la captura, la entrada LIN del IR2101 está unida a GPIO13. El binario asigna el PWM a GPIO18. Para comprobar el accionamiento, primero hay que hacer coincidir la salida PWM configurada con el pin conectado a LIN y luego verificar ambas señales en Proteus.
