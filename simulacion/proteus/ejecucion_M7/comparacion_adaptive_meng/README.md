# Comparación complementaria de M7 en Proteus

El 2 de diciembre de 2026 se ejecutó la regla local de Adaptive Meng en Proteus 8.13 SP0. La referencia P&O procede de la corrida archivada del circuito ordenado con IR2101. Los proyectos tienen la misma huella SHA-256. Ambos usan el ESP32 clásico, INA219AID, carga fija de 20 Ω e irradiancia STC. La adquisición nominal es de 2 ms y el duty se actualiza cada 20 ms sobre ventanas promediadas. El motor registró 74,906 kHz en ambas corridas.

| Controlador | Potencia media integrada, 58–398 ms | Seguimiento energético, 58–398 ms | Potencia media integrada, 218–398 ms |
| --- | ---: | ---: | ---: |
| P&O | 49,14 W | 98,27 % | 49,96 W |
| Adaptive Meng (regla local) | 49,75 W | 99,49 % | 49,96 W |

En la ventana común de 58–398 ms, Adaptive Meng obtuvo 1,22 puntos porcentuales adicionales de seguimiento respecto a P&O. Entre 218 y 398 ms, ambas corridas promediaron 49,96 W al redondear a dos decimales. Cada controlador aporta una corrida. El resultado describe el arranque y el régimen tardío en este circuito y bajo estas condiciones. El ensayo de Proteus cubre el control local con STC y carga fija. El artículo trata el sombreado y la evaluación de los controladores en los apartados de Simulink y de la campaña física.

Adaptive Meng usa la rama local `fastLocal` de `simulacion/algoritmos/adaptive_meng_mppt.m`, portada a MicroPython con el calendario de adquisición y actualización utilizado por P&O en Proteus. El MPP de referencia del modelo es 50,006676 W. El seguimiento energético se calculó integrando la potencia por trapecios y dividiendo por la energía de referencia de la misma ventana. Se comprobaron la continuidad de la telemetría, el producto V × I y el límite de duty.

## Reproducción

1. Descargue el repositorio completo y mantenga el contenido de `AdaptiveMeng/` junto. Abra `Boost_Adaptive_Meng.pdsprj` con los modelos de Electronics Tree indicados en la [guía de ejecución](../README.md). El registro conserva tramas hasta 0,876 s de simulación.
2. En el terminal virtual, compruebe el encabezado CSV y la etiqueta `AdaptiveMeng` por UART0. La columna `t_ms` es el tiempo del controlador tras la inicialización del sensado.
3. Ejecute `python simulacion/proteus/ejecucion_M7/comparacion_adaptive_meng/comparar_corridas_M7.py` desde la raíz del repositorio. El script reconstruye el CSV y el JSON usando los registros UART de ambas corridas.
4. Para reconstruir el binario, ejecute `empaquetar_firmware.py` de la carpeta superior con el binario P&O de `ir2101_corregido/` como entrada, `AdaptiveMeng/main.py` como fuente y una ruta de salida separada. Se requiere `littlefs-python==0.19.1`. La huella del binario esperado figura en el JSON.

## Archivos de consulta

- [Proyecto ejecutado](AdaptiveMeng/Boost_Adaptive_Meng.pdsprj) y [fuente MicroPython](AdaptiveMeng/main.py). El binario dentro de `AdaptiveMeng/` conserva el nombre que el esquema compartido busca de forma relativa. Su contenido y huella corresponden a Adaptive Meng.
- [Registro UART de Adaptive Meng](AdaptiveMeng/esp32model_ESP1.log), [telemetría CSV](AdaptiveMeng/telemetria_adaptive_meng.csv) y [registro del motor](AdaptiveMeng/etree-esp32_ESP1.log).
- [Resultados y huellas SHA-256](comparacion_M7.json), [script de comparación](comparar_corridas_M7.py) y [procedencia de las capturas](procedencia_captura.json).
- [Telemetría de P&O archivada](https://github.com/Boris0x1/MPPT-50W-ESP32S3/blob/001dcfbe6292c31b0e22379d32b4d0967306d68f/simulacion/proteus/ejecucion_M7/ir2101_corregido/telemetria_ordenado.csv).
