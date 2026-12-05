# Campaña complementaria de validación M6 (F29)

El autor declara una nueva campaña de laboratorio. El CSV fecha 60 barridos de cien puntos en 4 de diciembre de 2026, 15:12:28–15:40:09 UTC-5: cuatro bloques VAL-B1..VAL-B4, quince ventanas. E1/U2/X1/X3/X5 contienen 12/16/12/8/12 barridos. Los 6000 registros ADC coinciden entre crudo y consolidado. No son las 60 curvas históricas ausentes ni nuevas repeticiones de las 175 corridas. Las fuentes y hashes de descarga se conservan en procedencia_registros_M6.json.

## Ajuste y predicción

El autor aclara que factor_escala_bloque es la media empírica de las quince razones Pmax_medido/Pmax_Rep3 de cada bloque: error ajustado máximo 0,178179%. La copia operativa del validador se amplió, conservando intacto el recibido en validador_recibido/:

- LOO: cada ventana se predice con la media de las otras catorce, 60 evaluaciones; máximo 0,190934%.
- Anclaje uniforme: solo E1 (0.30 - 0.50 s) estima el factor; se predicen las otras catorce ventanas de cada bloque, 56 evaluaciones; máximo 0,183291%. Las cuatro anclas se excluyen de su propia evaluación.

La separación fuera de muestra es respecto del ajuste dentro del bloque, no una validación externa de la metrología. El umbral 0,30% sigue siendo una convención adoptada: estos errores no certifican cobertura k=2, exactitud absoluta, irradiancia calibrada ni el máximo continuo. El máximo residuo puntual alcanza 0,821131% del máximo escalado, por lo que no se atribuye 0,30% a todos los puntos de curva. La regresión Voc/temperatura y la envolvente empírica k2 del recibido son descriptivas, no calibración ni cobertura certificada.

## Impacto en comparaciones

El v2 recibido suma potencias de ventanas de distinta duración: conserva un escenario con cambio máximo de contraste 0,0047 pp. La auditoría independiente pondera Pmax por la duración de cada ventana y recalcula eta desde energías originales. La misma asignación da 0,004245 pp. Ningún bloque complementario tiene un enlace medido con las repeticiones históricas; se evalúan las 24 asignaciones posibles a R1/R2/R4/R5, manteniendo R3. En 480/480 evaluaciones los veinte contrastes conservan signo y clasificación IC95. El cambio máximo es 0,004291 pp; una eficiencia individual cambia hasta 0,123880 pp. Son escenarios de sensibilidad, no correcciones aplicadas a CSV1.

## Reproducir desde la raíz

Python con NumPy, pandas, SciPy y Matplotlib:

```text
python validacion_experimental/observacion_6/campana_iv_complementaria/validar_campana_iv_M6_v2.py --repo .
python validacion_experimental/observacion_6/campana_iv_complementaria/auditar_validacion_complementaria_M6.py --repo .
python validacion_experimental/observacion_6/campana_iv_complementaria/generar_figura_validacion_M6.py
```

El primer JSON identifica ajuste y validación fuera de muestra; el segundo concilia 139/139 criterios de estructura, reconstrucción, redondeo, pruebas fuera de muestra e integridad. Los CSV de 60 barridos/15 ventanas/LOO-anclaje y las tablas de 20 contrastes/24 asignaciones son derivados. La figura usa las mediciones archivadas, normaliza por el factor ajustado solo en el ejemplo P–V y muestra errores por ventana; PNG exportado a 300 dpi y PDF vectorial. No se generan curvas sintéticas ni se alteran CSV1–8, MAT, firmware o registros Proteus.
