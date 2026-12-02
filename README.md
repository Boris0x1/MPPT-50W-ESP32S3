# MPPT de 50 W con ESP32-S3

Materiales del artículo **Diseño, implementación y evaluación experimental de algoritmos MPPT adaptativos basados en Meng mediante ESP32-S3 para sistemas fotovoltaicos de 50 W**.

## Para revisar los resultados

1. Abra el [manuscrito](docs/manuscrito/main.pdf), las [respuestas al evaluador](docs/respuestas/Respuestas_observaciones.pdf) y el [Suplemento S3](docs/suplementos/Suplemento_Incertidumbre.pdf). Estas rutas corresponden a los PDF vigentes.
2. Busque la observación en [la guía de consulta](reproducibilidad/indices/GUIA_DE_CONSULTA_POR_OBSERVACION.txt). Cada entrada identifica el archivo y lo que permite comprobar.
3. Consulte [el índice de evidencias](reproducibilidad/indices/INDICE_ARCHIVOS_JUSTIFICACION.csv), [la matriz de requisitos](reproducibilidad/indices/MATRIZ_REQUISITOS_Y_EVIDENCIAS.csv) o [los CSV de verificación](reproducibilidad/indices/INDICE_CSV_VALIDACION.csv).
4. Para repetir los cálculos, descargue **Code > Download ZIP**, descomprima el conjunto y siga [LEEME.txt](docs/LEEME.txt). Descargar un archivo aislado puede omitir dependencias.

**Revisión de M5 y M6.** El [registro F28](validacion_experimental/observacion_5/validacion_hipotesis_M5_M6.json) identifica las cinco tablas nuevas, las hipótesis y las huellas SHA-256. El [script de validación](validacion_experimental/observacion_5/validar_hipotesis_M5_M6.py) reproduce los cálculos con Python y SciPy desde la raíz del repositorio. El [informe de verificación de M5](validacion_experimental/observacion_5/Informe_verificacion_F28_M5.md) documenta la reejecución y el cotejo con los PDF. La [verificación físico-analítica de M6](validacion_experimental/observacion_6/verificacion_suficiencia_escalado_M6.json) documenta el escalado con el modelo de un diodo, sus resultados y huellas.

| Carpeta | Contenido |
|---|---|
| `datos/` | Registros experimentales originales y bitácora de las 175 corridas. |
| `validacion_experimental/` | Scripts, tablas derivadas, incertidumbre, referencia GMPP y verificaciones de la campaña. |
| `simulacion/` | Modelos Simulink, controladores MATLAB y [montaje auxiliar del Boost en Proteus](simulacion/proteus/README.md). |
| `simulacion_unificada/` | Configuración del estudio numérico, MAT originales, resultados y figuras. |
| `firmware/MPPT_ESP32-S3_7_algoritmos/` | Firmware de los siete modos de control físicos. |
| `docs/manuscrito/`, `docs/respuestas/` | Artículo y respuestas al evaluador. |
| `docs/suplementos/`, `docs/verificacion/` | Suplementos S1–S4 e informe de verificación de campaña. |
| `docs/fuentes_latex/` | Fuentes editables y bibliografía de todos los documentos. |
| `docs/diagramas/` | Diagramas de flujo y correspondencias con código y estados. |
| `hardware/` | Esquemático y vistas de las PCB. |
| `hardware_recibido/` | BOM, Gerber con taladros, diseños editables y netlists de las dos PCB. |
| `reproducibilidad/` | Pruebas, configuración e índices de consulta. |
| `revision_trazabilidad_20261119/` | Reintegración de MAT, conciliación de cifras y comprobaciones documentales. |
| `secciones/`, `figuras/`, `revision_editorial/` | Fuentes y recursos de los documentos LaTeX. |

Los cuatro CSV de campaña se conservan íntegros en su versión corregida de metadatos ESP32-S3. La bitácora contiene 175 vínculos documentales; las trazas temporales completas disponibles representan ocho corridas de X1/X3. Las estadísticas de repetición, el presupuesto físico y la referencia metodológica del 0,3 % se distinguen en los suplementos. La simulación MATLAB/Simulink se diferencia de la emulación de periféricos y de la validación física.

La revisión `79ff909b13bace7604f7733f8a02c012274df6e1` identifica el depósito histórico del firmware. Los resultados y verificaciones archivados mantienen su fecha y alcance; su inclusión no supone una nueva ejecución completa de la campaña ni una compilación ESP-IDF verificada.

**Comprobación C5.** El [registro F25](validacion_experimental/observacion_4/c5/verificacion_tabla_C5.json) documenta el recálculo de la campaña y del presupuesto de S3 sin utilizar el CSV del Fluke para ajustar mediciones.

## Compilación de los documentos

Desde la raíz del repositorio, ejecute `./reproducibilidad/compilar.ps1`. El script utiliza las fuentes de `docs/fuentes_latex/`, actualiza las referencias y guarda cada PDF en su carpeta de documentación. Requiere MiKTeX y Python con `pypdf`.

## Integridad

`reproducibilidad/indices/Inventario_SHA256.csv` contiene rutas, tamaños y SHA-256. Ejecute `python reproducibilidad/indices/verificar_integridad.py` para comprobar la descarga. El inventario excluye su propio archivo y los metadatos de Git.

La comprobación de publicación del 26 de noviembre de 2026 está documentada en [VERIFICACION_PUBLICACION_GITHUB.json](reproducibilidad/indices/VERIFICACION_PUBLICACION_GITHUB.json): identifica la revisión comprobada, las rutas localizadas y las descargas públicas contrastadas.
