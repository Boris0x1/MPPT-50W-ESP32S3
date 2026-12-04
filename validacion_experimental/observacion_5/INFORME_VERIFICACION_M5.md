# Verificación reproducible M5 / A8.4

Resultado: **CONCILIADO**. Se reejecutan los cálculos, sin cambiar registros históricos. Código 0 significa conciliación; no convierte una diferencia débil en evidencia concluyente.

- 462/462 comprobaciones; 35 grupos, 175 corridas, 20 contrastes.
- Error máximo de estadísticas: 1.48152064794e-06 pp; escala de referencia: 4.54884155121e-07 pp.
- Shapiro p mínimo 0.091696832; 17 IC de Student excluyen cero y sus 5/5 diferencias tienen el mismo signo. Inversión bilateral exacta: p=0,0625.
- Uabs(k=2): 1.171764–1.179001%; Ures condicional: 0.172901–0.185836%. Convención separada 0,30%: margen 1.614.
- Envolvente R010: 0.051%; deriva 6 s 0.01598066%, 60 s 0.04993957%; margen 6 s 3.191.
- Fluke: 4/4 dentro de suma de límites, 3/4 con En≤1 en ambas magnitudes; En,V(5,01 V)=1.193813698. Sin uso correctivo ni calibración acreditada.

## Contribuciones y covarianzas

La tabla individual incluye ganancias, offsets máximos (bus 7,5 mV), cuantización, tolerancia R010, deriva empírica, deriva de bloque, sensibilidad térmica del CI, CMRR, convención separada, contraste auxiliar y repetibilidad. La hipótesis diferencial de 2,5 mV de F28 se identifica como sensibilidad, nunca como máximo del fabricante.

Las covarianzas se reconstruyen mediante un vector por fuente: fuentes comunes comparten coordenada; el producto escalar conserva Cov(A,B). Los coeficientes de ganancias y resistencia fija se cancelan en el cociente. Los sistemáticos no disminuyen como 1/sqrt(N). La norma L1 ofrece una cota para cualquier matriz de correlaciones semidefinida positiva del conjunto de fuentes modelado.

## Estabilidad de las conclusiones

| Escenario | Separación conservada / 14 |
|---|---:|
| i_CI_y_diagonal | 4/14 |
| ii_sin_correlacion_residual | 4/14 |
| iii_rango_termico_CI | 4/14 |
| iv_referencia_extrema | 9/14 |
| v_combinacion | 4/14 |

Final/P&O en X1 y X3 conserva separación en los cinco escenarios, incluidos el intervalo térmico extremo del CI y la suma aritmética IC+cota Tipo B. Para cada contraste se indican signo, razón señal/escala, bloques sobre cota, suma cuadrática y aditiva. La conclusión conjunta respeta los costes y las diferencias no concluyentes.

Las escalas de trazas solo existen para pares con ambos canales en X1/X3, repetición 3. Su transferencia a la media de cinco bloques se declara condicional. Para los demás pares se evalúa una cota de dominio (0–36 V, 0–8,192 A, T observado), sin reconstruir señales ni afirmar covarianzas medidas. Estas cotas deliberadamente amplias pueden eliminar separación.

En el escenario iv se toma primero la escala relativa extrema 0,006 de rho_E=-1 en cada eficiencia y una combinación adversa entre controladores (0,006[eta_A+eta_B]), sin reducirla por cinco bloques. Después se aplica el estrés común ±1,5% a ambos extremos. El estrés común solo conserva signos e IC por álgebra; la combinación adversa puede eliminar separación. Ninguna de estas escalas se suma al presupuesto físico como fuente independiente.

## Limitaciones conservadas

- Cinco bloques: resolución bilateral exacta 2/32=0,0625; Shapiro tiene baja potencia y no demuestra normalidad.
- En,V=1,194 a 5,01 V se conserva; 4/4 en suma de límites y 3/4 en En para ambas magnitudes. Fluke no correctivo ni acreditado.
- Ocho trazas de repetición 3 en X1/X3; los otros 167 registros son resumidos. No se reconstruyen corrientes o tensiones ausentes.
- Temperatura de panel no es temperatura del CI o del shunt. 165 K es escenario extremo del intervalo especificado, no variación medida.
- La transferencia de la envolvente térmica y la estabilidad de ganancias/offset son hipótesis; F28 no identifica empíricamente todas las covarianzas.
- Las cotas de dominio en pares sin trazas son condicionales al rango INA226, no nuevos presupuestos medidos. Los contrastes débiles pueden quedar no concluyentes.
- IC de bloques y escalas Tipo B se combinan como pruebas de sensibilidad, no como nuevos IC95 calibrados. No se aplica corrección por multiplicidad.
- Presupuesto físico y convención 0,30% son evaluaciones separadas; el estrés común positivo conserva signos algebraicamente, no valida sesgos distintos por corrida.

## Reproducir y comprobar

Desde la raíz del repositorio:

```text
python validacion_experimental/observacion_5/verificar_cumplimiento_M5.py
```

Requiere SciPy. Solo escribe las seis salidas de esta auditoría. El JSON registra cada criterio, todas las estadísticas y los SHA-256 antes/después de originales, MAT, firmware y tablas preexistentes. No exige archivos de Descargas ni rutas externas.

## SHA-256

| Archivo | SHA-256 |
|---|---|
| verificar_cumplimiento_M5.py | d408ffcf9a908ffb4fdc0901f4e00e067b3bae690ab1d7174c46414bf761bcfd |
| tabla_contribuciones_instrumentales_M5.csv | a492b3cb878071d3800ebc56897e702ad84f75d7c4e5c903b6b9d9d11d17e90d |
| matriz_covarianzas_hipotesis_M5.csv | ac8e9956d18220d71bafd819b95a3fb75be10c83312bcb62f3800062cb799827 |
| estabilidad_escenarios_conservadores_M5.csv | e9b8725de76f553ee8a0ecb05db42b24499de6bc530a971af80a41ddc7ef21d3 |
| tabla_consolidacion_M5.tex | e8e5d9dcde04f1b0f48cda19952bb930d364b01b27525e48662da6a7846994fd |
| informe_verificacion_M5.json | b8488e29e8a3cea18d56a2a37bb1bc6c7c481aafbd1241a379991a7feed561e0 |

El informe Markdown no incluye su propia huella; se registra en los índices del repositorio. El JSON no se incluye a sí mismo ni a documentos que se recompilan después, para evitar referencias circulares.
