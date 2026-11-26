# Extensiones propias de Meng V I y de la combinación

Se conserva la reproducción de Meng et al. en el controlador y modelo
originales. Las variantes nuevas se identifican como `Meng_ext` y
`Combinacion_ext`. Cambiar sus reglas no corrige retroactivamente los
resultados de la réplica publicada.

## Entradas y planta

Las decisiones usan tensión y corriente medidas, su historia, el reloj y
constantes de configuración. La resistencia nominal `Rn = 18.25/2.74`
procede de la placa. Irradiancia, carga y GMPP permanecen fuera del control.
El panel nominal es 50.005 W, con 33 celdas y tres grupos con bypass.
Se conservan la planta conmutada, 75 kHz de PWM, consigna de 10 bits,
adquisición de 2 ms, paso eléctrico de 2 us, duty inicial de 0.4 y comienzo
de búsqueda a 20 ms. La referencia y las métricas son las del banco previo.

## Meng V I extendido

La extensión busca mejorar el arranque y reducir la perturbación cerca del
pico. Utiliza la pendiente incremental de potencia normalizada por la
corriente, el cociente V/I normalizado y un factor de contracción:

- `S = deltaP/deltaV`, cuando `abs(deltaV)>0.0025 V`.
- `rho = min(1.5, abs(S)/max(I,0.05 A))`. Con incremento de tensión menor
  se conserva la última dirección y se usa `rho=0.025`.
- `r = sqrt(clamp((V/I)/Rn, 0.25, 4))`, con protección de corriente.
- El factor `z` empieza en 1. Si cambia la dirección, se multiplica por
  0.55, con mínimo 0.03; con dirección persistente se multiplica por 1.12,
  con máximo 1. Un cambio de potencia mayor que `max(0.5 W, 0.12 P)` permite
  recuperar `z` hasta un mínimo de 0.5.
- `h = clamp(kappa*r*max(0.015,rho)*z, 0.00015, 0.040)`.

La dirección reduce duty con pendiente positiva y lo aumenta con pendiente
negativa, conforme al signo del boost. La primera perturbación conserva la
semilla negativa común. La memoria de dos incrementos puede pausar cuando
`rho<0.5` y `deltaP*deltaP_anterior<=0`; la pausa dura como máximo una
llamada válida. Se reanuda la perturbación en la llamada siguiente.

Las cuatro ganancias candidatas son 0.008, 0.016, 0.024 y 0.032. Un solo
valor por control se selecciona por media de eficiencia en U2, PSC-M y X1.
Los resultados de todos los candidatos se conservan. Los valores pequeños
de paso son compatibles con la acumulación fraccionaria de duty del PWM
del modelo; no se atribuyen a una mejora de resolución del hardware.

Esta regla es una extensión propia. Su memoria acotada, pendiente,
contracción y normalización difieren de la transcripción del artículo.

## Meng with probing extendida

La combinación sustituye su núcleo local por la regla anterior y conserva
la retención, recuperación, selección de candidatos y confirmación. Sus
cambios adicionales son:

- Prueba de quietud tras al menos 80 ms, manteniendo la ventana de 32 pares
  y los umbrales de quietud del supervisor original.
- Servo de retención con ganancia 0.003 y límite de duty 0.006 por llamada.
- Recorrido y aproximación a candidato nuevo con límite de duty 0.030 por
  llamada. En la versión final, el retorno a la referencia ya medida admite
  0.100 por llamada sólo si aumenta duty y no existe candidato nuevo por confirmar; al disminuir duty conserva 0.030. La fase de
  confirmación se conserva; servo con ganancia 0.004 y límite 0.010.
- Confirmación de ocho muestras asentadas y margen de mejora
  `max(0.08 W,0.012 P)`, conservados del supervisor.
- Periodo nominal de sondeo de 1 s. Tras visitas sin mejora, el periodo
  efectivo es `1 s * min(3,1+floor(fallos/2))`; los fallos se reinician ante
  un cambio confirmado o una mejora confirmada. El controlador utiliza el
  resultado medido de la visita, no información futura del perfil.
- Auditoría completa nominal cada 6 s, en lugar de 4 s en el control base.
  Este cambio reduce exploración y también puede prolongar la detección de
  un máximo remoto. R9 tiene ocho segundos e incluye ese vencimiento nominal,
  aunque las condiciones de habilitación pueden posponer la auditoría.

La combinación y la variante local pueden escoger ganancias diferentes,
pero cada una mantiene la suya en todos los perfiles y sus ablaciones.
Los periodos y condiciones de habilitación no garantizan recuperación en
un plazo universal.

## Ablaciones

La nueva combinación se contrasta en U2 y X1 con retiradas de memoria,
adaptación, sondeo y memoria más adaptación. En X3 y X5 se contrasta la
retirada del sondeo para comprobar su beneficio y su coste en máximos
remotos y lóbulos secundarios. Meng extendido se contrasta en U2 y X1 con
retirada de memoria y sustitución de adaptación por paso fijo.

La retirada de adaptación fija el paso en 0.004, el valor elegido por los
comparadores clásicos. La retirada del sondeo conserva la recuperación y
la auditoría completa. Las ablaciones originales continúan disponibles y
se distinguen de estas variantes nuevas.

En X5 se retira además sólo el retorno acelerado (`cfg(1)=1`). Esa retirada
reproduce la combinación de la primera versión: se comprueba tanto mediante
2001 entradas medidas como por simulación completa de la planta.

## Trazabilidad y límites

Una primera versión se cerró tras cuatro pilotos de U2 y X1. Se prueban sus ramas
históricas contra el código original sobre 2001 pares medidos por cada
configuración. Cada simulación conserva su código, configuración, trazas,
versión de MATLAB y huellas. La selección se guarda antes de los siete
perfiles restantes, todos conocidos previamente. Después de observar una
pérdida en X5, se desarrolló el retorno acelerado sin cambiar la ganancia
0.024. Los diez perfiles de esta combinación final son desarrollo. Adaptive Meng
conserva el código y la ganancia 0.032 de la primera selección.

`cierre_definitivo.json` identifica ambos códigos antes de sortear una sola vez
R9. `perfil_reservado_R9.json` guarda su semilla, condiciones y huella
del cierre. R9 se evalúa sin cambios posteriores del controlador. Los planes anteriores H8 y R8 no se ejecutaron ni se contabilizan como resultados.

Se conserva también evidencia de prototipos descartados: dos reglas de poda
que no cambiaron X5, retorno 0.05, retorno 0.10 en ambas direcciones (que perjudicó X3) y una condición adicional de pico
que no mejoró ese retorno. Sus MAT incluyen el código que realmente se usó.
No se mezclan con la tabla de la versión final ni se reinterpretan como
validación independiente. El prototipo V7 de una etapa anterior no forma
parte de este estudio.

Las variantes son de simulación. No actualizan el firmware ni validan la
implementación física. Los resultados experimentales anteriores pertenecen
al control base. La mejora se establecerá con los datos observados; no se
presupone dominancia universal ni mejora simultánea en todas las métricas.

## Flujo de las extensiones

```mermaid
flowchart TD
 A[Leer V, I y reloj] --> B[Calcular potencia, incrementos y pendiente]
 B --> C[Normalizar pendiente y V/I; actualizar contracción]
 C --> D[Aplicar pausa acotada si está habilitada]
 D --> E[Limitar paso y duty]
 E --> F{Control seleccionado}
 F -->|Meng+| A
 F -->|Combinación+| G{Estado del supervisor}
 G -->|Refinar| H[Ventana de quietud; fijar referencia]
 G -->|Retener| I[Servo y detector de cambios]
 I --> J{Visita o auditoría habilitada}
 J -->|Sí| K[Recorrer y medir candidato]
 K --> L{Candidato supera margen}
 L -->|Sí| M[Aproximar a candidato: límite 0.030]
 L -->|No| N[Volver a referencia: subir duty hasta 0.100; bajarlo hasta 0.030]
 M --> O[Confirmar ocho muestras; aceptar o rechazar]
 N --> O
 O --> P[Actualizar fallos y espera; retener o refinar]
 H --> A
 J -->|No| A
 P --> A
```

La descripción completa de estados heredados permanece en
`../ESPECIFICACION_CONTROL.md`; los cambios propios anteriores se aplican
sólo a los modos 7 y 8. El código es la especificación ejecutable de orden,
umbrales y saturaciones.
