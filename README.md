# ¿Cómo terminar un triatlón sin morir en el intento? — versión cuantitativa

**Tipo:** proyecto personal, inspirado en la presentación homónima de Organiza OEC S.A.S. (Gestión Integral de Riesgo). No fue encargado por la empresa ni usa sus datos. · **Estado:** en curso (Fases 1 y 2 terminadas)

## Pregunta problema
¿Qué tan probable es **no terminar** un triatlón sprint (750 m / 20 km / 5 km), qué rama del árbol de riesgos pesa más y **cuánto reduce el riesgo cada control**? Como apartado, la misma pregunta para la distancia olímpica (1,5 km / 40 km / 10 km).

**Por qué:** la presentación de Organiza aplica gestión de riesgos a un triatlón con un árbol de fallas (6 riesgos, sus causas y controles), pero todo es cualitativo: no hay probabilidad ni impacto por rama, los controles se reportan como "se hizo / no se hizo" y no hay riesgo residual. La GTC 45 y la ISO 45001, con las que trabaja la consultora, valoran el riesgo como probabilidad × consecuencia. Este proyecto le pone números al mismo árbol con los datos reales de un triatleta.

## Datos
- **Garmin Connect** del autor: 388 días (10-11-2025 a 02-12-2026), 377 actividades válidas de natación, ciclismo y carrera, con zonas de FC, más FC en reposo, estrés y Body Battery diarios. Se descargan con un sincronizador diario basado en [python-garminconnect](https://github.com/cyberjunky/python-garminconnect) y **no se publican**. El proyecto lee la carpeta local (variable `GARMIN_DATA`, por defecto `~/Downloads/garmin/data`). No se usan coordenadas GPS ni nombres de lugar.
- **Resultados oficiales** (`data/carreras_oficiales.csv`): tiempos por segmento del Sprint Calima Lake (Copa Colombia, 25-10-2026, aliencrono.com) y del Olímpico 5150 Barranquilla (06-09-2026, app IRONMAN).
- **Limitaciones:** el reloj no mide VFC ni Training Readiness; el sueño solo aparece en 21 días; la natación tiene 11 sesiones registradas, ninguna en aguas abiertas.

## Metodología

### Fase 1 – Carga y limpieza (`src/cargar_garmin.py`)
- Una fila por actividad: deporte, entorno (exterior, interior, piscina), distancia, tiempo en movimiento, velocidad, ritmo, FC y minutos por zona.
- Descarte de registros fuera de rango (velocidades imposibles, distancias < 100 m).
- Carga por actividad con **TRIMP de Edwards** (minutos por zona × 1 a 5); carga diaria, **ATL** (7 d), **CTL** (42 d) y **ACWR** = ATL/CTL.
- Detección de *brick* (carrera que empieza ≤ 15 min después de una bici).
- Salidas: `data/processed/actividades.csv` y `data/processed/diario.csv` (no se suben).

### Fase 2 – Análisis exploratorio (`notebooks/01_eda.ipynb`)
Resultados:
- **Natación, la rama más débil:** 11 sesiones en un año (13 % de las semanas), 0 en las 6 semanas previas al sprint. Es la rama que Organiza calificó como la más grave.
- **En competencia rinde por encima de lo que entrena:** el ritmo del olímpico en bici (36,2 km/h) se igualó en 4 de 92 sesiones largas. El modelo necesita un factor de competencia.
- **Carga:** 6 % de los días con ACWR > 1,5 (zona de riesgo de lesión), con picos de 1,87 y 1,67 en las 6 semanas previas a cada carrera.
- **FC en reposo:** alerta (+5 ppm) en el 11 % de los días; señal débil sobre la carga de los días siguientes.

### Fase 3 – Modelo de tiempo final *(pendiente)*
Monte Carlo por disciplina con factor de competencia. Validación con origen móvil (cada carrera se predice solo con entrenamientos anteriores) y comparación contra un modelo base (ritmo medio × distancia).

### Fase 4 – Árbol de fallas cuantificado *(pendiente)*
Las 6 ramas de Organiza con probabilidad (datos propios y tasas publicadas, citadas), matriz GTC 45 de riesgo inherente frente a residual y contribución de cada control.

### Fase 5 – Tablero interactivo *(pendiente)*
Página web no técnica: probabilidad de terminar, tiempo esperado, interruptores de controles y selector sprint/olímpico.

## Cómo ejecutarlo
```bash
pip install -r requirements.txt
python src/cargar_garmin.py          # requiere la carpeta de Garmin (GARMIN_DATA)
jupyter nbconvert --to notebook --execute notebooks/01_eda.ipynb
```

## Estructura
```
data/carreras_oficiales.csv   resultados oficiales por segmento
data/raw/, data/processed/    datos personales (no se suben)
notebooks/01_eda.ipynb        análisis exploratorio
src/config.py                 rutas, distancias y colores
src/cargar_garmin.py          carga, limpieza y carga de entrenamiento
reports/figures/              figuras generadas
```

## Referencias
- Organiza OEC S.A.S. *¿Cómo terminar un triatlón sin morir en el intento? La gestión integral de riesgos aplicada a los deportes.* https://www.organizaoec.com/
- Edwards, S. (1993). *The Heart Rate Monitor Book.* (TRIMP por zonas)
- Gabbett, T. J. (2016). The training–injury prevention paradox. *British Journal of Sports Medicine*, 50(5), 273–280.
- Williams, S. et al. (2017). Better way to determine the acute:chronic workload ratio? *British Journal of Sports Medicine*, 51(3), 209–210.
- ICONTEC. GTC 45: Guía para la identificación de los peligros y la valoración de los riesgos en seguridad y salud ocupacional.
