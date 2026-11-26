# Antecedente experimental de P&O y Meng with probing

Esta carpeta conserva el antecedente `Validacion_Experimental_Final_X1_X3_Corregida-v2.csv` de P&O y Meng with probing. La campaña ampliada de 175 corridas se encuentra en `campana_175_revision/` y utiliza sus propios CSV, figuras y tablas. La copia local conserva los bytes del archivo recibido; su SHA-256 es `d694ff317928792f0cdff375f37cae2c439f291ed1862d1c4f2172df217f98a5`.

## Procedimiento comunicado por los autores

El banco utiliza un panel de 50 W, un convertidor boost conmutado y adquisición INA226 cada 2 ms. P&O y Meng with probing se registraron en ejecuciones independientes y sucesivas. Cada corrida reinició estados eléctricos y duty inicial D = 0,4 bajo la misma secuencia temporizada de eventos. Los historiales se alinearon después del ensayo por `t_rel_s`.

La descripción vigente del montaje corresponde a ESP32-S3, adquisición INA226 y control MCPWM mediante IR2110. El esquemático y las vistas de la PCB se presentan en los anexos del artículo. La consigna de 10 bits pertenece al modelo de simulación. La frecuencia y resolución físicas se documentan según la configuración del periférico y las mediciones del montaje.

`GMPP_W` es una referencia externa de evaluación reconstruida a partir de barridos eléctricos físicos I-V previos para cada escalón estacionario de sombreado. Los autores indican que esos barridos se contrastaron con el modelo de tres grupos sobre 30001 puntos, con discrepancias inferiores al 0,027 %. La referencia no es una medida simultánea ni una entrada del controlador. Los barridos originales no forman parte del CSV consolidado recibido.

## Datos e integración

| Campo | Significado | Unidad |
| --- | --- | --- |
| Perfil | X1 o X3 | Identificador |
| t_rel_s | Tiempo relativo de alineación | s |
| GMPP_W | Referencia externa reconstruida | W |
| P_PO_W | Potencia de P&O | W |
| V_PO_V | Tensión de P&O | V |
| P_Comb_W | Potencia de la Meng with probing | W |
| V_Comb_V | Tensión de la Meng with probing | V |

X1 contiene 2001 muestras de 0 a 4 s; X3 contiene 3001 de 0 a 6 s, ambas con separación de 2 ms. Las gráficas conservan todas las muestras. Se integra por trapecios sobre el horizonte completo de cada perfil, incluyendo ambos extremos y sin excluir transitorios. El cociente entre energía adquirida y energía de referencia define el índice eta_E. Las integrales numéricas se contrastan con un cálculo independiente de aritmética decimal.

## Regeneración

Con Python, NumPy y Matplotlib disponibles, desde la raíz del proyecto:

```text
python validacion_experimental/generar_figuras.py
```

Se actualizan `metricas.json`, `tabla_energia.tex` y las versiones PDF/PNG de `figuras/validacion_experimental_X1_X3`. La sección experimental vigente es `secciones/04l_validacion_experimental.tex`. La regeneración de este antecedente actualiza únicamente sus figuras y su tabla histórica. La imagen `figuras/3D_Placa.jpg` es el diseño tridimensional de la placa aportado por los autores; su copia `.jpeg` es idéntica.
