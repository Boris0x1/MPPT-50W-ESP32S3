# Verificación integral M7.a–M7.c en seis ejes

**CONCILIADO**: 345/345 comprobaciones. Se auditan evidencias archivadas; no se declara una nueva ejecución de Proteus ni medición de banco.

| Eje | Proteus / documentación y código | Estado |
|---|---|---|
| 1 — PWM: código 75011,720581 Hz; emulación 74906 Hz | Motor GPIO13=74906 Hz; capturas LIN (canal B) archivadas con SHA. MCPWM 160 MHz / 2133=75011.720581341 Hz, +0.015627442%; GPIO4; comparación máxima 1491 ticks. | VERIFICADO EN ALCANCE DECLARADO |
| 2 — Duty: carga 20->30 ohm, límites de registros y pruebas host/Simulink | Duty carga 0.3668003 -> 0.4697003; potencia 49.972032 -> 45.823700 -> 49.971121 W. F20: 434098 pasos de equivalencia; límites nativos comprobados en 21007 pasos de integración. F21: 401 puntos, máximo 0.402091862490. | VERIFICADO EN ALCANCE DECLARADO |
| 3 — I2C: firmware físico y lazo emulado INA219 con fuente/binario asociados | INA219AID 0x40, shunt 0,05 ohm; fuentes exactas en binarios; lecturas positivas y P=VI en cuatro corridas. INA226 0x40, 0x4003, 400 kHz, SDA14/SCL13/ALERT12; R010 0,01 ohm; 1,25 mV/0,25 mA; conversión nominal 280 us. | VERIFICADO EN ALCANCE DECLARADO |
| 4 — Tiempo: nominal 2 ms, reloj QEMU 1994..2003 us, rejillas F03; sin WCET físico | 210 actualizaciones informadas; periodos QEMU 1994..2003 us; no equivalen al tiempo UART/Proteus. Periodo configurado 2000 us; tareas CPU0/CPU1 y parada PWM ante incumplimiento; F03 5002 filas con rejilla 2 ms por perfil. | VERIFICADO EN ALCANCE DECLARADO |
| 5 — Compuerta y Boost: netlists/BOM y capturas virtuales, no medición de banco | IR2101 V+ y VB a +12V; GPIO13-LIN; LO-R2-gate; capturas virtuales puntuales 12,13V y 31,13V. Fabricación original: ESP32-S3, INA226, IR2110, 2SK2698, FMW-2206 nominal, L=220uH, C1=1000uF, R5=10ohm y D2=1N4148. BOM/MPN de D1 discrepan y se conservan. | VERIFICADO EN ALCANCE DECLARADO |
| 6 — Correspondencia: MATLAB/C archivada exacta; regla AM host; P&O auxiliar funcional | Seguimiento 98.274073% frente a 99.492539%, diferencia 1.218466 pp; AM2 49.891458 W en ventana amplia. F20: 434098 pasos, 7 modos, 9 salidas sin discrepancias archivadas; AM local Python/C en 20008 entradas F03; P&O no idéntico. F21 prueba de planta separada. | VERIFICADO EN ALCANCE DECLARADO |

## Correspondencia MicroPython–C–MATLAB

MicroPython invierte la perturbación real de duty al caer P; C/MATLAB usa signo dP/dV, puede detenerse si dP=0 y satura sin la misma reflexión en límites. Equivalencia funcional de seguimiento local, no identidad numérica.

La regla local coincide bajo entradas, estado inicial y tiempos habilitados iguales. La cadencia, el sensor, el PWM y la cuantización del banco Proteus difieren del firmware físico. No cubre el supervisor completo con probing.

Python no aplica la espera inicial C de 20 ms de la misma forma; el cotejo host comienza explícitamente en t_C=20 ms. No es WCET ni prueba de una planta nueva.

Se extrajo `main.py` directamente de la partición LittleFS de los cuatro binarios utilizados. Coincide byte por byte con la fuente archivada. Los logs UART se vuelven a convertir en memoria y se cotejan con los CSV existentes sin sobrescribirlos. Las frecuencias proceden del motor; las métricas se reintegran por trapecios en las ventanas declaradas.

El C congelado se compila en una carpeta temporal y se ejecuta sobre las ocho trazas F03. La clase AdaptiveMeng se aísla mediante AST, sin importar machine ni realizar accesos a hardware. No se crean nuevas señales ni una planta simulada. La reproducción empieza en el primer instante habilitado del C (20 ms).

| Regla | Entradas existentes | Discrepancias >1e-11 | Diferencia máxima duty |
|---|---:|---:|---:|
| Adaptive Meng | 20008 | 0 | 0.0 |
| P&O | 20008 | 19501 | 0.6960000000000003 |

La falta de identidad numérica del P&O auxiliar se mantiene explícita. La evidencia F20 de 434098 comparaciones corresponde a C frente a MATLAB, no a MicroPython. El presupuesto de temporización de QEMU y las tareas declaradas en código no constituyen un WCET físico.

## Alcance de cumplimiento

M7.a: BOM, diseños editables y netlists físicas originales, con verificación de componentes/redes y sus huellas. M7.b: equivalencia funcional auxiliar documentada entre interfaces, con lazo I2C–MPPT–PWM–driver–Boost, dos calendarios y escalón de carga. M7.c: proyectos, binarios, fuentes exactas, configuración, logs y capturas virtuales auditables. El cierre se presenta en este alcance y se solicita su aceptación al evaluador; no certifica identidad de plataformas, metrología absoluta o instrumentación de banco no archivada.

## Instrumentación física adicional no archivada

- Eje 1: Forma de onda física GPIO4, frecuencia/jitter por osciloscopio o analizador lógico.
- Eje 2: Duty real y respuesta física al escalón con adquisición de banco sincronizada.
- Eje 3: Decodificación física SDA14/SCL13/ALERT12, tiempos y niveles eléctricos; precisión INA226 en alcance de S3.
- Eje 4: WCET y jitter físico medidos externamente; la rejilla del CSV no los certifica.
- Eje 5: Vgs, retardo, flancos, sobreimpulso y pérdidas físicos del IR2110/2SK2698.
- Eje 6: Ejecución física y supervisión completa con probing no se infieren del banco auxiliar; no identidad integral de plataformas.

## Salvedades y procedencia

- Auditoría de archivos y reproducción host: no nueva ejecución de Proteus, nuevos experimentos ni nuevas medidas de osciloscopio físico.
- Frecuencia 74906 Hz informada por motor; 12,13V y 31,13V son lecturas puntuales de capturas virtuales existentes, no muestreo analógico crudo ni medidas físicas.
- I2C activo sustentado por fuente exacta en binario, readback previo a UART, netlist y telemetría coherente; sin traza de analizador lógico físico.
- F20 conserva 434098 comparaciones lógicas y 21007 pasos adicionales de integración de límites PWM; el oráculo binario de 434098 filas no está archivado aquí y no se reejecuta entero en esta auditoría.
- P&O auxiliar comparte parámetros y propósito con C, pero su decisión por perturbación y tratamiento de límites difieren; no identidad bit a bit MicroPython/C/MATLAB.
- Adaptive Meng cotejado es únicamente la regla local con calendario/estado alineados; no el supervisor completo con probing ni sombreado parcial.
- BOM D1: Name=FMW-2206 y Manufacturer Part=FMW-2106; se verifica el nombre del esquema/netlist sin certificar la referencia exacta del componente montado.
- No se certifican WCET, flancos GPIO4, niveles SDA/SCL/ALERT o Vgs físico. Temperatura y precisión metrológica permanecen en el alcance de S3 y de la campaña.
- F21 conserva valores NaN en tres canales diagnósticos entre actualizaciones. Los 401 puntos de las seis salidas eléctricas que verifica su script original son finitos; no se rellenan ni corrigen esos diagnósticos.
- El código 0 significa conciliación de las comprobaciones bajo el alcance explícito, sin una garantía universal de ausencia de sobreafirmaciones.

## Reproducción

Requiere Python 3 con NumPy, SciPy y `littlefs-python==0.19.1`, más GCC disponible en PATH. Desde la raíz:

```text
python simulacion/proteus/ejecucion_M7/verificar_cumplimiento_M7.py
```

Solo se regeneran los tres archivos de esta auditoría. La compilación host es temporal. El JSON registra criterios individuales, diferencias algorítmicas, métricas, SHA-256 de entradas y comparación antes/después de los originales. No exige archivos externos de Descargas.

## SHA-256 de las salidas

| Archivo | SHA-256 |
|---|---|
| verificar_cumplimiento_M7.py | fc35d90e7cf6d7d70298f683e9e4cb9d2e393749e32d89ce270c5c249c1d422e |
| matriz_verificacion_M7_6_ejes.csv | cf7e10cdbcf994b01226d4999bde0890cab7e42525c9f4485105d263ebb3c558 |
| informe_verificacion_M7.json | 4a0dfdc8eae65eedf692296efe17077df397c556ca6bd9032ae396d93805e0f7 |

La huella del Markdown está en los índices; el JSON no se incluye a sí mismo ni a PDF que se compilan después, evitando referencias circulares.
