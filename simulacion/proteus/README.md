# Montaje auxiliar del convertidor Boost en Proteus

[Descargar el ZIP original](Boost_ESP32_DevKitC_Compartir.zip). Su SHA-256 es `9b6ff85cf5a2b781c038f358d2d5648092d554629fed7df37421ca0a15c5f968`. La [captura del esquemático](../../figuras/modelo_proteus/Proteus_Boost_ESP32_DevKitC.png) se incluye en el Apéndice F del [manuscrito](../../docs/manuscrito/main.pdf).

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

El prototipo de la campaña experimental utiliza ESP32-S3, INA226, MCPWM, IR2110 y 2SK2698. El material de esta carpeta documenta un montaje auxiliar. La entrega incluye la captura del esquemático. La apertura y ejecución en Proteus quedan por verificar con su entorno y sus dependencias. Se requieren el registro de ejecución y las trazas para verificar el comportamiento temporal.

En la captura, la entrada LIN del IR2101 está unida a GPIO13. El binario asigna el PWM a GPIO18. Para comprobar el accionamiento, primero hay que hacer coincidir la salida PWM configurada con el pin conectado a LIN y luego verificar ambas señales en Proteus.
