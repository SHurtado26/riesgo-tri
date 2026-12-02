# ¿Cómo terminar un triatlón sin morir en el intento? Versión cuantitativa

```{image} reports/figures/02_ritmo_vs_carrera.png
:alt: Velocidad de cada entrenamiento frente al ritmo oficial de carrera, por disciplina
:width: 100%
:align: center
```

## Santiago Hurtado Jiménez

Estudiante de Ciencia de Datos, Universidad del Norte · Triatleta de la Liga de Triatlón del Atlántico · [github.com/SHurtado26](https://github.com/SHurtado26)

:::{admonition} Introducción
:class: tip

- La consultora **Organiza OEC** presentó "¿Cómo terminar un triatlón sin morir en el intento?", un ejemplo de gestión integral de riesgos aplicada al deporte: un árbol con 6 riesgos (miedo, lesiones, descalificación por tiempo, falta de equipo, enfermedad y llegar tarde), sus causas y sus controles.
- El árbol es **cualitativo**: no dice qué tan probable es cada riesgo, cuál pesa más ni cuánto lo redujo cada control. La GTC 45 y la ISO 45001 valoran el riesgo como **probabilidad × consecuencia**.
- Este proyecto le pone números al mismo árbol con **un año de datos reales de entrenamiento** (Garmin) y los resultados oficiales de dos carreras: un **sprint** (eje del proyecto) y un **olímpico** (apartado).
:::

## Pregunta problema
¿Qué tan probable es **no terminar** un triatlón sprint, qué rama del árbol pesa más y **cuánto reduce el riesgo cada control**?

## Avance

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Carga y limpieza de datos de Garmin, carga de entrenamiento (TRIMP, ACWR) | Terminada |
| 2 | [Análisis exploratorio](notebooks/01_eda.ipynb) | Terminada |
| 3 | Modelo de tiempo final (Monte Carlo) validado contra las carreras reales | En curso |
| 4 | Árbol de fallas cuantificado y matriz GTC 45 inherente frente a residual | Pendiente |
| 5 | Tablero interactivo no técnico | Pendiente |

## Primeros hallazgos
- **La natación es la rama con menos evidencia:** 11 sesiones registradas en un año y ninguna en aguas abiertas. Es la misma rama que Organiza marcó como la más grave.
- **En competencia rinde por encima de lo que entrena:** el ritmo del olímpico en bici (36,2 km/h) solo se igualó en 4 de 92 sesiones largas.
- **Picos de carga antes de competir:** las dos carreras tuvieron días con ACWR por encima de 1,5 (zona de riesgo de lesión) en las 6 semanas previas.

Los datos personales de Garmin no se publican; los notebooks se muestran con sus resultados guardados.
