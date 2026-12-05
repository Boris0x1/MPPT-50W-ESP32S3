# Ampliación ejecutada de M7 — 4 de diciembre de 2026

Este paquete conserva seis pruebas reales de Proteus 8.13 SP0 Build 31525. No sustituye ni sobrescribe las ejecuciones anteriores. La evidencia es electrónica funcional con componentes equivalentes; no aporta nuevas mediciones físicas de laboratorio.

## Cotejo de la lógica

`cotejar_micropython_vs_c.py` recompila temporalmente el C congelado y compara el módulo puro compatible con MicroPython bajo CPython: **0/20 008 discrepancias en cada uno de tres controladores**, nueve salidas y 158 campos de memoria. Tolerancias absoluta 1e-11 y relativa 1e-12; error observado cero. No significa identidad bit a bit del intérprete MicroPython del ESP32. `firmware_micropython/version_1/` conserva la primera versión cotejada; la segunda optimiza índices del anillo/emisor nativo, con nuevo cotejo sin diferencias.

## Proyectos ejecutados

| Carpeta | Proyecto/selección | Evidencia |
|---|---|---|
| P1_po_corregido_STC | Boost_P1_po_corregido_STC.pdsprj | P&O exacto, lecturas 2 ms, perturbación 20 ms |
| P2_adaptive_meng_local_STC | Boost_P2_adaptive_meng_local_STC.pdsprj | AM local con idéntico circuito, filtrado y ventana |
| P3_adaptive_meng_probing_completo_STC | Boost_M7_P3.pdsprj | Supervisor completo, S0/S4/S3; limitación temporal de la versión inicial conservada |
| P4_escalon_carga_20_30_20 | Boost_P4_escalon_carga_20_30_20.pdsprj | Dos transiciones, recuperación S5 y retorno a retención |
| P5_actualizacion_2ms/temporizacion_final | Boost_P5_Final.pdsprj | 180 actualizaciones, 1998–2002 us; los tres intentos previos se conservan |
| P6_sombreado_parcial_PSC | Boost_P6_sombreado_parcial_PSC.pdsprj | Tres grupos/bypass, 1000/350/100 W/m²; exploración S1, retorno S2 y retención S3 remota |

Descargue el repositorio completo y conserve el árbol. Abra el proyecto de cada carpeta con sus bibliotecas y `ESP32_mppt_po_promediado.merged.bin` (nombre histórico del contenedor, cuyo contenido varía por prueba). Si la ruta de programa conservada es absoluta, seleccione en la propiedad de programa del ESP32 el binario de esa misma carpeta. El motor Electronics Tree/QEMU debe estar instalado: biblioteca 1.1.2, motor 1.1.0. No mezcle fuentes ni imágenes entre pruebas. `netlist_MCP.json` e `inicio_MCP.json` conservan la configuración compilada/arranque. Los componentes ESP4/ESP6/ESP8 distinguen sesiones nuevas; no cambian los GPIO.

Los logs `esp32model_ESP*.log` son UART crudo real, con marca de recepción Proteus; `etree-esp32_ESP*.log` conserva el motor. `telemetria.csv` se deriva de esos registros, no de una planta reconstruida. `main.py` y el núcleo coinciden byte por byte con LittleFS. `manifest_ejecuciones.json` congela los artefactos originales al terminar las ejecuciones; el auditor verifica sus huellas antes de aceptar derivados.

## Reproducción del análisis

Desde la raíz, Python con NumPy, SciPy, Matplotlib, littlefs-python 0.19.1 y GCC en PATH:

```text
python simulacion/proteus/ejecucion_M7/verificar_cumplimiento_M7.py
```

El verificador no vuelve a ejecutar Proteus: audita registros existentes, intenta recompilar C temporalmente, extrae fuentes de las imágenes y regenera tablas/figuras. En la revisión final Windows Smart App Control bloqueó otra carga nativa (error 4551); se revalidaron el informe del cotejo ya ejecutado, el módulo, el script y todas sus entradas mediante SHA-256. `diagnostico_revalidacion_C.json` declara ese modo y el error real, sin atribuirle una ejecución C nueva. La revalidación independiente se reproduce con `verificar_cotejo_archivado.py`. `resultados_pruebas_Proteus.json` contiene ventanas y métricas; `auditoria_nuevas_pruebas.json` reúne criterios y huellas; las matrices/informe consolidados están en la carpeta superior. Los generadores de preparación documentan cómo se construyeron imágenes y proyectos, pero no se deben ejecutar sobre las corridas archivadas para conservarlas intactas.

## Alcance y resultados

P1/P2: aproximadamente 58–278 ms, 49,032911/49,570792 W y 98,052729/99,128347 % respecto de 50,006676 W. Es una corrida por controlador y extremos de ventana distintos en 1 us; no prueba estadística de superioridad. P3–P6 usan una consigna por lectura y no son comparaciones con el calendario de P1/P2.

P4: ventanas alejadas de los bordes a 1,2/1,7 s de Proteus. Medias de régimen 49,945523/50,005793/50,000999 W y duty 0,362026/0,467908/0,365125. La figura usa recepción UART, no un instante de adquisición equivalente. P5 final: 1998–2002 us y cálculo máximo emulado de 321 us, con recolección explícita, primer vencimiento t0+2000 us e ICOUNT1. ICOUNT altera instrucciones por tiempo emulado: no certifica velocidad de CPU, WCET ni jitter físicos. Se preservan todos los intentos temporales y las variaciones de P3/P4/P6.

P6: subcircuito SPICE analítico de tres grupos de once celdas, parámetros publicados y bypass suave aproximado (fuente de 0,3 V + diodo de N=0,01, Is=1 mA, Rs=1 mOhm). No es una medición nueva ni una reposición de curvas experimentales. El motor convergió; el supervisor pasó del máximo local de unos 12,463 W a retención remota de 14,847352 W, 5,523073 V, 2,688133 A, duty 0,628346. No se usa el denominador STC de 50 W. Una planta/patrón auxiliares no sustituyen los cinco perfiles de campaña. Las auditorías de seis segundos se comprueban en código/cotejo, no por una corrida electrónica de seis segundos. Las pequeñas potencias discretizadas superiores al máximo nominal no se recortan ni certifican eficiencias físicas.

No hay nuevos CSV experimentales, capturas físicas de osciloscopio/analizador lógico ni WCET físico. La equivalencia de interfaces conserva ESP32-S3/ESP32, INA226/INA219, MCPWM/LEDC e IR2110/IR2101. Los CSV 1–8, MAT, firmware físico, hardware y ejecuciones históricas quedan intactos. `auditoria_previa/` conserva los informes sustituidos, incluida la discrepancia histórica del P&O.
