# Firmware MPPT para ESP32-S3

Este proyecto contiene las siete estrategias de la campaña experimental actual. Los nombres públicos coinciden con las funciones MATLAB de referencia. Los identificadores del protocolo serie se conservan:

| Modo serie | Estrategia | Entrada C de actualización |
| --- | --- | --- |
| 2 | P&O | `po_mppt_update` |
| 3 | Adaptive Meng | `adaptive_meng_mppt_update` |
| 4 | Adaptive Meng with probing | `adaptive_meng_with_probing_mppt_update` |
| 5 | INC | `inc_mppt_update` |
| 6 | Meng V/I | `meng_vi_mppt_update` |
| 7 | P&O with probing | `po_with_probing_mppt_update` |
| 8 | Adaptive Meng without periodic probing | `adaptive_meng_without_probing_mppt_update` |

El modo 0 detiene el control y el PWM; no es otro algoritmo. El identificador 1 está retirado. Los índices internos de la biblioteca van de 0 a 6 y son distintos de los modos serie.

## Entorno y dependencias registrados

El `sdkconfig` y `dependencies.lock` suministrados registran ESP-IDF **6.1.0**, objetivo `esp32s3` y CPU de 240 MHz. Las dependencias bloqueadas son:

- `espressif/cjson`: `1.7.19~2`.
- `espressif/ds18b20`: `0.3.1`.
- `espressif/onewire_bus`: `1.1.0`.

`main/idf_component.yml` declara las restricciones de versión y `dependencies.lock` identifica las versiones resueltas. No se presupone que otras versiones de ESP-IDF generen un binario idéntico.

## Compilar

Abra una terminal con el entorno de ESP-IDF 6.1.0 activado. Desde la raíz del repositorio:

```text
cd firmware/MPPT_ESP32-S3_7_algoritmos
idf.py --version
idf.py set-target esp32s3
idf.py build
```

La selección del objetivo puede regenerar `sdkconfig`; trabaje en una copia de compilación y conserve el archivo publicado para las comprobaciones de integridad. La resolución de componentes requiere acceso al registro de componentes cuando no exista una copia local de las dependencias.

La sintaxis de construcción se documenta en la [guía oficial de ESP-IDF para ESP32-S3](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/get-started/start-project.html). Los comandos anteriores son instrucciones de reproducción; esta actualización documental no implica que se haya ejecutado una compilación ESP-IDF completa ni una nueva prueba física.

## Adquisición y control

`main/mppt_config.h` conserva la configuración del montaje: INA226 a dirección `0x40`, SDA GPIO14, SCL GPIO13, ALERT GPIO12 y shunt nominal de 0,01 Ω. La salida PWM se asigna a GPIO4. Los esquemáticos y la configuración física deben consultarse juntos; las constantes del firmware no sustituyen la documentación de conexión.

El periodo de los siete controladores es de 2000 µs. La adquisición INA226 se ejecuta en una tarea fijada al núcleo 0 y el lazo de control en el núcleo 1. Las decisiones MPPT utilizan Vpv, Ipv y tiempo local. Los sensores ambientales se registran aparte.

El proyecto utiliza MCPWM mediante `main/mosfet_pwm.c`. La configuración solicita 75 kHz con un reloj de 160 MHz y un periodo de 2133 ticks. La frecuencia derivada de esas constantes es aproximadamente 75011,721 Hz; no se presenta como una medición física. La etapa común `model_output_update` se aplica antes del mapeo del duty a ticks nativos.

La versión final conserva el retorno direccional acelerado. La variante sin sondeo periódico mantiene el mismo núcleo, ganancia, retorno, recuperación y auditorías completas. La correspondencia entre modos, fases y fuentes se encuentra en `../../docs/diagramas/Correspondencia_estados_firmware.csv`.

## Comprobaciones con MATLAB

Desde la raíz del repositorio, siga la guía completa de `../../reproducibilidad/` para ejecutar primero el oráculo MATLAB y después la comparación C en el ordenador:

```text
python reproducibilidad/pruebas/comprobar_integridad.py
python reproducibilidad/pruebas/verificar_firmware.py
```

El segundo comando requiere que la prueba MATLAB haya generado `oraculo.bin` y `casos.json`, además de GCC en PATH. La prueba compila las partes portables del control, no los periféricos ESP-IDF. La reproducción de las mismas entradas V/I verifica la lógica ensayada; no reemplaza la validación de lazo cerrado, los plazos reales ni la instrumentación física.

El firmware no incluye implementaciones físicas adicionales de Fixed-step Meng o de la integración base Meng with probing. Esas variantes se documentan en las fuentes de simulación y en su antecedente experimental separado.
