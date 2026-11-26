# Reproducir la investigación de MPPT de 50 W

Use MATLAB/Simulink **R2024b Update 10** con Simscape Electrical Specialized Power Systems. El estudio usa el modelo conmutado y adquisición de tensión y corriente. La ejecución no conecta instrumentos ni una placa.

## Abrir un ensayo

En MATLAB R2024b, abra esta carpeta y ejecute:

```matlab
seleccionar_ensayo('E1_escalones_articulo','Meng_VI')
```

Pulse Run en el modelo. Para revisar otros controles cambie el segundo argumento:

| Nombre | Estrategia |
| --- | --- |
| `PO` | Perturbación y observación convencional, paso 0.002. |
| `INC` | Conductancia incremental, paso 0.002. |
| `Meng_fijo` | Regla de dos incrementos de potencia del Algoritmo 2, con paso fijo. |
| `Meng_VI` | Réplica del Algoritmo 2 y del paso V/I de la sección 3.3. |
| `Sondeo_base` | Supervisor previo con P&O local, retención y sondeos. |
| `Integrado` | Memoria de potencia con pausa acotada, paso normalizado, retención y sondeos. |

Las variantes `Sin_dos_pasos`, `Sin_adaptativo` y `Sin_sondeo` corresponden a la ablación. Consulte las parejas perfil/estrategia disponibles en `manifiesto_final.json`. Al ejecutar `seleccionar_ensayo` sin argumentos se abre X1 con el control integrado. La selección modifica el ensayo en memoria; el modelo entregado conserva X1 y el integrado como configuración inicial.

## Ejecutar la comparación completa

```matlab
ejecutar_lote('manifiesto_final.json')
```

Cada simulación reinicia el estado eléctrico y el controlador. El lote reutiliza un archivo previo únicamente cuando coinciden código, configuración, duración y paso eléctrico. Los resultados están en `datos/`; `registros/estado_final.json` informa el avance. `verificacion_datos_finales.json` documenta el banco auditado.

El manifiesto contiene **72 ejecuciones principales a 2 microsegundos y 2 repeticiones a 0.5 microsegundos**. En ambos casos se conservan el promedio eléctrico de 1 ms, la adquisición de 2 ms y el registro sin promediar cada 2 microsegundos. X3 y X5 no intervienen en el ajuste de esta integración. Los pilotos y prototipos se retiraron durante la limpieza. Se conservan las 74 ejecuciones finales y sus fuentes.

## Recalcular tablas, figuras y verificaciones

Con Python, NumPy, SciPy y Matplotlib:

```text
python evaluar_estudio.py
python validar_datos_finales.py
python verificar_planta.py
python generar_tablas.py
python graficar_estudio.py
```

Las bibliotecas locales `.deps/` se retiraron para ahorrar espacio. Instale NumPy, SciPy y Matplotlib en el Python que utilice. `metricas.csv` y `metricas.json` contienen también los pilotos identificados por su etapa; las tablas y figuras del artículo seleccionan exclusivamente `final`. Cada fila conserva el hash de su archivo MAT. `elapsed_s` es tiempo de simulación en la laptop y no mide la ejecución de un firmware.

`verificar_planta.py` contrasta los once componentes físicos y la huella del SLX con la instantánea portable `revision_docente/referencia_componentes.json`, obtenida de la auditoría original. No requiere acceder al modelo histórico externo. El registro histórico de equivalencia de parámetros se conserva en `registros/lote_final_6.log`; los pilotos retirados no son requisitos de la reproducción. `revision_docente/REPRODUCIR_REVISION.md` describe el barrido adicional de P&O e INC.

## Parámetros y alcance

El panel conserva 50.005 W nominales, 33 celdas, Voc = 22.56 V, Isc = 2.79 A, Vm = 18.25 V e Im = 2.74 A. El sombreado usa tres grupos de once celdas con bypass. Se mantienen L = 2.2 mH y C1 = C2 = 2 mF. La PWM media es de 75 kHz, con cuantización de 10 bits y límite 716/1024.

El controlador recibe Vpv, Ipv, el reloj local y constantes de configuración. GMPP, irradiancia y carga sólo intervienen en la planta o en la evaluación. `fuentes/` incluye referencia estática, perfiles portables, artículo y procedencia. `CORRESPONDENCIA_ARTICULO.md` separa las reglas publicadas de las convenciones de implementación.

La réplica se traslada al panel de 50 W solicitado; no reproduce la escala de 175 W ni los porcentajes publicados por Meng et al. Los registros experimentales históricos quedan fuera de las comparaciones de esta investigación de simulación.
