# Documentos del artículo

| Carpeta | Qué consultar |
|---|---|
| [manuscrito](manuscrito/main.pdf) | Artículo científico completo, incluidos los anexos. |
| [respuestas](respuestas/Respuestas_observaciones.pdf) | Respuestas al evaluador y guías para localizar cada evidencia. |
| [suplementos](suplementos/) | Detalles técnicos que respaldan los resultados del artículo. |
| [verificacion](verificacion/Informe_Verificacion_Campana_175.pdf) | Informe de comprobación de la campaña experimental. |
| [fuentes_latex](fuentes_latex/) | Archivos editables `.tex`, bibliografía y estilos para regenerar los PDF. |
| [diagramas](diagramas/) | Diagramas de flujo y correspondencias con el código. |

Los cuatro suplementos amplían aspectos concretos del mismo artículo:

| Identificador | Documento | Contenido |
|---|---|---|
| S1 | [Comprobación R9](suplementos/Suplemento_R9.pdf) | Evaluación numérica adicional y sus condiciones. |
| S2 | [Campaña de 175 corridas](suplementos/Suplemento_Campana_175.pdf) | Estadísticas, trazas disponibles y verificaciones experimentales. |
| S3 | [Incertidumbre](suplementos/Suplemento_Incertidumbre.pdf) | Estadística, presupuesto de incertidumbre y propagación. |
| S4 | [Presupuesto conservador](suplementos/Suplemento_Presupuesto_Conservador.pdf) | Escenarios y envolventes condicionales de incertidumbre. |

Para localizar los archivos que justifican una observación, siga su guía en el PDF de respuestas o consulte [el mapa por observación](../reproducibilidad/indices/MAPA_CONSULTA_RESPUESTAS.csv). Las rutas parten de la raíz del repositorio. [LEEME.txt](LEEME.txt) explica las dependencias y los procedimientos de reproducción.

Para compilar, ejecute desde la raíz `./reproducibilidad/compilar.ps1`; las fuentes se conservan en `docs/fuentes_latex/` y cada PDF se genera en su carpeta correspondiente.
