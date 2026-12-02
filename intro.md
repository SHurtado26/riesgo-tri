# ¿Cómo terminar un triatlón sin morir en el intento? Versión cuantitativa

## Santiago Hurtado Jiménez

Estudiante de Ciencia de Datos, Universidad del Norte · Triatleta de la Liga de Triatlón del Atlántico · [github.com/SHurtado26](https://github.com/SHurtado26)

:::{admonition} El problema
:class: tip

- La consultora **Organiza OEC** presentó *"¿Cómo terminar un triatlón sin morir en el intento?"*, un ejemplo de gestión integral de riesgos aplicada al deporte. El objetivo era terminar un triatlón sprint: **750 m de natación, 20 km de bicicleta y 5 km de carrera**.
- Su análisis es un **árbol de riesgos**: 6 riesgos que impiden terminar, sus causas y un control para cada causa.
- El árbol es **cualitativo**. No dice qué tan probable es cada riesgo, cuál pesa más ni cuánto lo redujo cada control. Las normas con las que trabaja la consultora (**GTC 45**, **ISO 45001**) valoran el riesgo como **probabilidad × consecuencia**.
:::

:::{admonition} Tablero interactivo
:class: note
¿Sin tiempo para los notebooks? El **[tablero](https://shurtado26.github.io/riesgo-tri/tablero.html)** resume todo en una página: los seis riesgos con su probabilidad, interruptores para probar los controles, el tiempo de corte y la matriz de riesgos.
:::

## El árbol de Organiza y lo que le falta

| Riesgo | Control que reportó Organiza | Lo que no se puede saber con el árbol | Cómo se cuantifica aquí |
|---|---|---|---|
| **Miedo** (ahogamiento, fracasar) | Práctica en aguas abiertas, neopreno, boya | Su propia meta de 2 prácticas en aguas abiertas se cumplió a medias (1 de 2), y aun así la rama se da por resuelta | Ritmo de natación en competencia frente a piscina |
| **Lesiones en los entrenamientos** | Plan con expertos, calentamiento, protecciones | Si la carga de entrenamiento estuvo en zona de riesgo | Carga diaria (TRIMP) y relación fatiga/forma (ACWR) |
| **Descalificación por tiempo** | Plan de entrenamiento por disciplina | Qué tan lejos estuvo del tiempo de corte | Simulación del tiempo final (Monte Carlo) frente al corte |
| **No contar con un elemento esencial** | Lista de elementos, compra de bicicleta | — | Supuesto explícito |
| **Enfermar antes del evento** | Bioseguridad, vacuna, vitaminas | Si hubo señales de enfermedad o fatiga | Alertas de FC en reposo |
| **Llegar tarde** | Dos alarmas, revisión del vehículo, Waze | — | Supuesto explícito |

## Pregunta problema
¿Qué tan probable es **no terminar** un triatlón sprint, qué rama del árbol pesa más y **cuánto reduce el riesgo cada control**? Como apartado, la misma pregunta para la distancia olímpica (1,5 km / 40 km / 10 km).

## Datos
- **Un año de entrenamiento real** del autor en Garmin (noviembre de 2025 a diciembre de 2026): 172 sesiones de ciclismo, 194 de carrera, FC en reposo y estrés diarios. La natación se hizo casi siempre sin reloj, así que se modela por rendimiento y no por volumen.
- **8 competencias de 2026** para calibrar y validar: dos triatlones con tiempos oficiales por segmento (Sprint Calima Lake, Copa Colombia, y Olímpico 5150 Barranquilla), dos duatlones, un 1500 m, un 5000 m y un 3000 m obstáculos en pista, y un 5K de calle.

Los datos personales de Garmin no se publican; los notebooks se muestran con sus resultados guardados.

## Avance

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Carga y limpieza de datos de Garmin; carga de entrenamiento (TRIMP, ACWR) | Terminada |
| 2 | [Análisis exploratorio](notebooks/01_eda.ipynb) | Terminada |
| 3 | [Modelo de tiempo final](notebooks/02_modelo.ipynb) (Monte Carlo) validado contra las carreras reales | Terminada |
| 4 | [Árbol de riesgos cuantificado](notebooks/03_riesgos.ipynb) y matriz GTC 45 inherente frente a residual | Terminada |
| 5 | [Tablero interactivo](https://shurtado26.github.io/riesgo-tri/tablero.html) para lectores no técnicos | Terminada |
