# Flujos de los controladores de simulación

Estos flujos documentan `../mppt_unificado_50w.m` y el selector del modelo
`../MPPT_50W_Unificado.slx`. Se representan las decisiones del controlador
original restaurado. El barrido cambia únicamente `cfg(3)` en P&O e INC.
Los umbrales completos y las convenciones del registro figuran en
`../ESPECIFICACION_CONTROL.md`. Los diagramas Mermaid pueden visualizarse
en un visor compatible, incluido un repositorio que soporte Mermaid.

## Adquisición y actuador comunes

```mermaid
flowchart TD
  PV[Panel y convertidor boost de 50 W] --> S[Integración INA226 de V e I y cuantización]
  S --> B[Búfer y entrega al siguiente instante de control de 2 ms]
  B --> C[Control seleccionado: V, I, reloj y constantes]
  C --> D[Consigna limitada a 0 ... 716/1024]
  D --> PWM[PWM media de 75 kHz con consigna de 10 bits]
  PWM --> PV
  PV --> E[Registro eléctrico y referencia GMPP externos para evaluación]
```

La irradiancia, la carga y el GMPP se aplican u observan en la planta y la
evaluación. No alimentan la decisión del controlador. La simulación carece
de ruido aleatorio y conserva la latencia y cuantización declaradas.

## P&O, INC y reproducción de Meng

```mermaid
flowchart TD
  A[Inicializar duty e historias una vez; leer V, I, t] --> P[Calcular P, delta P, delta P anterior y delta V]
  P --> V{t mayor o igual a 20 ms y lectura válida?}
  V -- No --> HIST[Actualizar historias P y V; mantener duty]
  V -- Sí --> INIT{Primera perturbación?}
  INIT -- Sí --> SEED[Dirección negativa común]
  INIT -- No --> INC{Modo INC?}
  INC -- Sí --> DV{Valor absoluto de delta V mayor que 0.0001 V?}
  DV -- Sí --> G[Evaluar I + V delta I / delta V con banda de 0.002 A]
  DV -- No --> DI[Evaluar delta I con banda de 0.00001 A]
  G --> DIRINC[Pendiente positiva: bajar duty; negativa: subir; banda: mantener]
  DI --> DIRINC
  INC -- No --> DP{Delta P distinto de cero?}
  DP -- No --> ZERO[Dirección cero]
  DP -- Sí --> SIGN[Si delta P y delta V tienen el mismo signo lógico: bajar duty; en otro caso subir]
  SIGN --> M{Meng y memoria activa y delta P anterior no positivo?}
  M -- Sí --> ZERO
  M -- No --> STEP[Paso fijo h o Meng V/I: clamp h V/I entre 0.002 y 0.05]
  SEED --> STEP
  DIRINC --> STEP
  ZERO --> STEP
  STEP --> SAT[Aplicar y saturar duty]
  SAT --> HIST
  HIST --> END[Entregar duty, paso, retención y diagnóstico]
```

En INC se reconstruye la corriente anterior como `p1 / max(v1, 0.1)`.
Las bandas y la primera dirección pertenecen a esta implementación discreta.
En Meng la memoria condiciona las ramas ordinarias de P&O; la primera
perturbación utiliza la semilla común. Las historias se actualizan también
cuando no se permite perturbar. La referencia bibliográfica y las diferencias
de escala se detallan en `../CORRESPONDENCIA_ARTICULO.md`.

## Supervisor de retención y sondeo

```mermaid
flowchart TD
  A[Inicializar estados, anclas, reloj y ventana] --> VALID{Lectura válida y algoritmo habilitado?}
  VALID -- No --> KEEP[Entregar salidas sin avanzar el estado]
  VALID -- Sí --> FILTER[Actualizar filtros V y P/I rápidos]
  FILTER --> WAIT[Estado 0: esperar hasta 20 ms]
  WAIT --> LOCAL[Estado 4: refinamiento local y ventana de 32 pares]
  LOCAL --> QUIET{Tras 120 ms, ventana quieta?}
  QUIET -- No --> LOCAL
  QUIET -- Sí --> HOLD[Estado 3: retener Vref mediante servo; actualizar detector rápido/lento]
  HOLD --> EVENT{Cuatro confirmaciones de cambio?}
  EVENT -- Sí --> OPP{Desviación de V e I con signos opuestos y magnitud suficiente?}
  OPP -- Sí --> REC[Estado 5: recuperación local con adelanto de tensión]
  REC --> REXIT{Asentamiento tras 18 ms o máximo de 82 ms?}
  REXIT -- No --> REC
  REXIT -- Sí --> LOCAL
  OPP -- No --> LOCAL
  EVENT -- No --> DUE{Auditoría completa o sondeo vencidos y habilitados?}
  DUE -- No --> HOLD
  DUE -- Sí --> SCAN[Estado 1: explorar extremos o un lado; conservar mejor candidato]
  SCAN --> EDGE{Siete muestras en extremo o fin de sondeo corto?}
  EDGE -- No --> SCAN
  EDGE -- Sí --> LEG{Auditoría completa en primer extremo?}
  LEG -- Sí --> OTHER[Seleccionar segundo extremo]
  OTHER --> SCAN
  LEG -- No --> BACK[Estado 2: volver a candidato si mejora supera margen; en otro caso volver a referencia previa]
  BACK --> SETTLE{Ocho muestras asentadas o límite de 260 ms?}
  SETTLE -- No --> BACK
  SETTLE -- Sí --> BAD{Candidato sin confirmar o sin mejora suficiente?}
  BAD -- Sí --> FALLBACK[Restaurar referencia previa; reiniciar retorno y confirmación]
  FALLBACK --> BACK
  BAD -- No --> CONF{Referencia previa confirmada y dentro del margen?}
  CONF -- Sí --> HOLD
  CONF -- No --> LOCAL
```

El diagrama representa las transiciones a lo largo de llamadas sucesivas.
Cada llamada procesa un estado, actualiza las historias y entrega salidas.
El estado interno 5 se registra como recuperación (fase diagnóstica 2).
La solicitud de auditoría completa puede venir de una referencia desplazada;
los vencimientos y las condiciones de estabilidad, región y tensión se
evalúan conjuntamente. Los periodos de 1 s y 4 s no garantizan un plazo de
recuperación para cualquier condición.

## Núcleo local de la integración y sus retiradas

```mermaid
flowchart TD
  A[Entrar al estado de refinamiento] --> NEW{Primera decisión local?}
  NEW -- Sí --> SEED[Dirección negativa; reiniciar memoria y pausa]
  NEW -- No --> PO[Dirección P&O según delta P y delta V; cero si delta P es cero]
  PO --> MEM{Memoria habilitada?}
  MEM -- No --> STEP
  MEM -- Sí --> PAUSED{La decisión anterior pausó?}
  PAUSED -- Sí --> RESUME[Permitir dirección actual; si es cero usar última dirección no nula]
  PAUSED -- No --> PRIOR{Incremento previo de potencia no positivo?}
  PRIOR -- Sí --> PAUSE[Dirección cero durante esta llamada; guardar dirección de retorno]
  PRIOR -- No --> STEP
  RESUME --> STEP
  PAUSE --> STEP
  SEED --> STEP{Adaptación habilitada?}
  STEP -- Sí --> ADAPT[Paso clamp 0.002 V/I dividido por Vm/Im entre 0.002 y 0.006]
  STEP -- No --> FIX[Paso fijo de 0.002]
  ADAPT --> D[Aplicar dirección y paso con saturación]
  FIX --> D
  D --> Q[Actualizar memoria; comprobar ventana de quietud]
```

## Correspondencia entre variantes y código

| Variante | `cfg(11)` modo | `cfg(12)` memoria | `cfg(13)` adaptación | `cfg(10)` sondeo |
| --- | ---: | ---: | ---: | ---: |
| P&O | 0 | Sin efecto | Sin efecto | Sin efecto |
| INC | 1 | Sin efecto | Sin efecto | Sin efecto |
| Fixed-step Meng | 2 | 1 | 0 | Sin efecto |
| Meng V/I | 2 | 1 | 1 | Sin efecto |
| P&O with probing en el manifiesto final | 6 | 0 | 0 | 1 s |
| Meng with probing | 6 | 1 | 1 | 1 s |
| Sin memoria de dos pasos | 6 | 0 | 1 | 1 s |
| Sin adaptación | 6 | 1 | 0 | 1 s |
| Sin sondeo programado | 6 | 1 | 1 | 0 |

`cfg(9)=10` conserva las auditorías globales en las variantes con supervisor.
La retirada del sondeo programado no retira la recuperación ni la auditoría
completa. El modo histórico 3 se conserva en la prueba de equivalencia del
supervisor; el manifiesto final utiliza el modo 6 con memoria y adaptación
desactivadas para P&O with probing.

| Decisión o estado | Ubicación comprobable en el controlador |
| --- | --- |
| P&O, INC y Meng | Función `localArticle`, `cfg(11)<3` |
| Pausa acotada y paso normalizado | Rama `phase==4`, `cfg(11)>=5` |
| Quietud y referencia | `quietWindow` y final de la rama `phase==4` |
| Retención, detector y vencimientos | Rama `phase==3` |
| Recuperación local | Rama `phase==5` |
| Exploración y selección preliminar | Rama `phase==1` |
| Retorno, confirmación y rechazo | Rama `phase==2` |
| Margen de aceptación | Función `margin` |
| Servo de tensión | Función `voltageStep` |
| Saturación | Función `clamp` |

Estos diagramas corresponden a la simulación. El firmware, la calibración y
los diagramas de interfaces del hardware se completarán en la etapa
experimental a cargo de los autores.
