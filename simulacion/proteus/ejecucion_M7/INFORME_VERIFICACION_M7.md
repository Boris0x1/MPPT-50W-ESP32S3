# Verificación consolidada M7.a-M7.c

**428/428 comprobaciones conciliadas**: 345 históricas y 83 de la ampliación.

## Portado y equivalencia de software

P&O, Adaptive Meng local y Adaptive Meng with probing completo producen 0/20008 discrepancias cada uno contra el C congelado en PC, con nueve salidas y 158 campos de memoria. El archivo puro es compatible con MicroPython; el cotejo CPython no certifica identidad bit a bit de la aritmética del intérprete ESP32.

## Ejecuciones reales de Proteus

| Prueba | Tramas | Estados | Periodos (us) | Potencia media final (W) |
|---|---:|---|---|---:|
| P1 | 15 | 4 | [19999, 20001] | 49.957287545650004 |
| P2 | 14 | 4 | [19999, 20001] | 49.99037872882839 |
| P3 | 15 | 0,4,3 | [1475, 3138] | 50.00831209616288 |
| P4 | 71 | 0,4,3,5 | [1111, 2890] | 50.001674890050005 |
| P5 | 18 | 0,4,3 | [1998, 2002] | 50.004045073200004 |
| P6 | 68 | 0,4,3,1,2 | [1115, 2886] | 14.84735189045 |

Las métricas completas, ventanas, intentos y SHA-256 están en `cierre_completo_M7/resultados_pruebas_Proteus.json` y `auditoria_nuevas_pruebas.json`. P5 final usa ICOUNT1 y GC explícito. No mide WCET ni velocidad física.

## Preservación y alcance

M7.a: fabricación y redes físicas; M7.b: lazo electrónico equivalente, tres controladores, carga en ambas direcciones y sombreado en el modelo auxiliar; M7.c: proyectos ejecutables, fuentes, imágenes, UART crudo, CSV, capturas, parámetros y huellas. La aceptación del alcance corresponde al evaluador.

La auditoría anterior y la discrepancia histórica del P&O no se eliminan: `cierre_completo_M7/auditoria_previa/`. Los registros históricos de `ir2101_corregido/` y `pruebas_focalizadas_M7b/` se preservan.

## Limitaciones

- Auditoría de archivos y reproducción host: no nueva ejecución de Proteus, nuevos experimentos ni nuevas medidas de osciloscopio físico.
- Frecuencia 74906 Hz informada por motor; 12,13V y 31,13V son lecturas puntuales de capturas virtuales existentes, no muestreo analógico crudo ni medidas físicas.
- I2C activo sustentado por fuente exacta en binario, readback previo a UART, netlist y telemetría coherente; sin traza de analizador lógico físico.
- F20 conserva 434098 comparaciones lógicas y 21007 pasos adicionales de integración de límites PWM; el oráculo binario de 434098 filas no está archivado aquí y no se reejecuta entero en esta auditoría.
- Histórico previo: P&O auxiliar comparte parámetros y propósito con C, pero su decisión por perturbación y tratamiento de límites difieren; no identidad bit a bit MicroPython/C/MATLAB.
- Histórico previo: Adaptive Meng cotejado es únicamente la regla local con calendario/estado alineados; no el supervisor completo con probing ni sombreado parcial.
- BOM D1: Name=FMW-2206 y Manufacturer Part=FMW-2106; se verifica el nombre del esquema/netlist sin certificar la referencia exacta del componente montado.
- No se certifican WCET, flancos GPIO4, niveles SDA/SCL/ALERT o Vgs físico. Temperatura y precisión metrológica permanecen en el alcance de S3 y de la campaña.
- F21 conserva valores NaN en tres canales diagnósticos entre actualizaciones. Los 401 puntos de las seis salidas eléctricas que verifica su script original son finitos; no se rellenan ni corrigen esos diagnósticos.
- El código 0 significa conciliación de las comprobaciones bajo el alcance explícito, sin una garantía universal de ausencia de sobreafirmaciones.
- Modo del cotejo en esta auditoría: REVALIDACION_CRIPTOGRAFICA_DE_COTEJO_EJECUTADO. El cotejo archivado fue ejecutado; la revalidación criptográfica no se presenta como nueva ejecución C.
- P1/P2 comparan dos corridas a 20 ms; P3-P6 son ensayos funcionales individuales y no una evaluación estadística de siete algoritmos ni cinco perfiles.
- Los periodos originales con ICOUNT2 y los intentos P5 se conservan. El ajuste de ICOUNT1 solo acredita el calendario del emulador.
- La planta P6 es un modelo SPICE de tres grupos con bypass suave; no constituye una medición nueva de laboratorio ni rellena curvas I-V experimentales.
- Las pequeñas potencias UART superiores al máximo nominal de la planta no se recortan; son valores discretizados del sensor emulado y no eficiencias físicas certificadas.

## Reproducción

Desde la raíz del repositorio:

```text
python simulacion/proteus/ejecucion_M7/verificar_cumplimiento_M7.py
```

El verificador intenta recompilar C, relee registros existentes y regenera derivados. Si Windows bloquea código nativo (4551), valida por SHA-256 el cotejo ya ejecutado y declara ese modo, sin atribuirle una ejecución nueva. No vuelve a ejecutar Proteus ni crea señales de una planta.

Modo de esta auditoría: REVALIDACION_CRIPTOGRAFICA_DE_COTEJO_EJECUTADO
