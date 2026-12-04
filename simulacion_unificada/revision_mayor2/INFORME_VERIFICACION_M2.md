# Verificación automática de cumplimiento de M2

**Resultado:** 1174/1174 comprobaciones aprobadas; código de salida 0.

## Alcance comprobado

Se verifica la igualdad del ajuste escalar explícito de cuatro controladores congelados: cuatro candidatos en los mismos tres perfiles A (U2, PSC-M, X1), con peso 1/3, y un parámetro conservado en los siete perfiles E. Son 48 + 28 = 76 celdas, reconstruidas leyendo los MAT existentes. No se ejecutan simulaciones.

No demuestra igualdad del esfuerzo histórico total de desarrollo, un óptimo global del espacio de parámetros, ni validación externa ciega. Los perfiles eran conocidos. El retorno acelerado desarrollado con X5/X3 se conserva como desarrollo separado.

## Resultados recalculados

| Controlador | Selección | Media A (%) | Media E (%) | Media 10 (%) |
|---|---:|---:|---:|---:|
| P&O | 0.004 | 94.019693843 | 93.532436280 | 93.678613549 |
| INC | 0.004 | 94.021025640 | 93.529653688 | 93.677065274 |
| Adaptive Meng | 0.032 | 95.138156818 | 94.605215119 | 94.765097628 |
| Adaptive Meng with probing (conventional return) | 0.024 | 95.043895955 | 95.783382068 | 95.561536234 |

## Procedimiento y casos adversos

El script reintegra por trapecios la potencia promediada y la referencia GMPP, relee las configuraciones y el código incluido en los MAT principales, comprueba los cierres y aplica el desempate de 10^-9 pp a favor del menor parámetro. Contrasta cada media con los CSV históricos y la fuente de la Tabla 9, a 0,001 pp.

Seis MAT originales reutilizados a h=0,002 no incluyen un campo de hash del modelo. Se mantiene ese campo ausente: se verifican sus hashes archivados, código, configuración, panel y referencia temporal común. El modelo fuente se contrasta con el hash del protocolo; no se añade información a los MAT ni se atribuye a ellos un metadato inexistente.

Se mantienen X5: 98,5896018013 % del retorno convencional < 98,7951091705 % de P&O; PSC-D: INC a 0,002 obtiene 95,0541562769 %; y el caso adverso R9 del suplemento S1. La evolución de la media de diez perfiles del retorno convencional al acelerado es 95,5615362339 % → 95,5810127278 % y no se atribuye al presupuesto escalar común.

## Reproducción

Requisitos: Python >= 3.10, NumPy y SciPy (python -m pip install numpy scipy).

Desde la raíz del repositorio:

```text
python simulacion_unificada/revision_mayor2/verificar_cumplimiento_M2.py
```

Solo se regeneran este informe, tabla_verificacion_M2.csv e informe_verificacion_M2.json. El JSON contiene cada comprobación, las 76 celdas, las puntuaciones de los 16 candidatos, las integrales recalculadas y los SHA-256 antes/después de todas las entradas.

## Errores o discrepancias

Ninguna.
