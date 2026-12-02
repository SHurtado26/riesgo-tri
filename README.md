# ¿Cómo terminar un triatlón sin morir en el intento? — versión cuantitativa

📖 **Versión web (Jupyter Book):** https://shurtado26.github.io/riesgo-tri

## Pregunta problema
¿Qué tan probable es **no terminar** un triatlón sprint (750 m / 20 km / 5 km), qué rama del árbol de riesgos pesa más y **cuánto reduce el riesgo cada control**? Como apartado, la misma pregunta para la distancia olímpica (1,5 km / 40 km / 10 km).

**Por qué:** la presentación de Organiza aplica gestión de riesgos a un triatlón con un árbol de fallas (6 riesgos, sus causas y controles), pero todo es cualitativo: no hay probabilidad ni impacto por rama, los controles se reportan como "se hizo / no se hizo" y no hay riesgo residual. La GTC 45 y la ISO 45001, con las que trabaja la consultora, valoran el riesgo como probabilidad × consecuencia. Este proyecto le pone números al mismo árbol con los datos reales de un triatleta.

## Datos
- **Garmin Connect** del autor: 388 días (10-11-2025 a 02-12-2026), 377 actividades válidas de natación, ciclismo y carrera, con zonas de FC, más FC en reposo, estrés y Body Battery diarios. Se descargan con un sincronizador diario basado en [python-garminconnect](https://github.com/cyberjunky/python-garminconnect) y **no se publican**. El proyecto lee la carpeta local (variable `GARMIN_DATA`, por defecto `~/Downloads/garmin/data`). No se usan coordenadas GPS ni nombres de lugar.
- **Triatlones** (`data/carreras_oficiales.csv`): tiempos oficiales por segmento del Sprint Calima Lake (Copa Colombia, 25-10-2026, aliencrono.com) y del Olímpico 5150 Barranquilla (06-09-2026, app IRONMAN).
- **Todas las competencias** (`data/competencias.csv`): los dos triatlones, el Duatlón Palermo (25-04-2026) y el Duatlón Valledupar (16-08-2026) con tiempos del reloj por segmento, 1500 m (4:20) y 5000 m (17:28) en pista en Cartagena (07 y 08-05-2026, reportados por el atleta), 3000 m obstáculos (no se usa) y el 5K Corre con un Norte (30-08-2026, reloj). Sus actividades de Garmin cuentan como carga, pero no como entrenamiento al medir la capacidad.
- **Limitaciones:** el reloj no mide VFC ni Training Readiness; el sueño solo aparece en 21 días; la natación se hizo casi siempre sin reloj (11 sesiones registradas), así que su volumen se declara no observado y se modela por rendimiento: tiempos oficiales en aguas abiertas y ritmo de piscina como referencia.

## Metodología

### Fase 1 – Carga y limpieza (`src/cargar_garmin.py`)
- Una fila por actividad: deporte, entorno (exterior, interior, piscina), distancia, tiempo en movimiento, velocidad, ritmo, FC y minutos por zona.
- Descarte de registros fuera de rango (velocidades imposibles, distancias < 100 m).
- Carga por actividad con **TRIMP de Edwards** (minutos por zona × 1 a 5); carga diaria con ciclismo y carrera (la natación registrada es parcial y metería picos falsos), **ATL** (7 d), **CTL** (42 d) y **ACWR** = ATL/CTL.
- Detección de *brick* (carrera que empieza ≤ 15 min después de una bici).
- Salidas: `data/processed/actividades.csv` y `data/processed/diario.csv` (no se suben).

### Fase 2 – Análisis exploratorio (`notebooks/01_eda.ipynb`)
Resultados:
- **Natación:** en aguas abiertas nada entre un 7 % y un 10 % más lento que en piscina (1:32 frente a 1:38–1:41 /100 m). Ese factor es la entrada de natación del modelo.
- **En competencia rinde por encima de lo que entrena:** el ritmo del olímpico en bici (36,2 km/h) se igualó en 4 de 92 sesiones largas. El modelo necesita un factor de competencia.
- **Carga:** 6 % de los días con ACWR > 1,5 (zona de riesgo de lesión), con picos de 1,88 y 1,63 en las 6 semanas previas a cada carrera.
- **FC en reposo:** alerta (+5 ppm) en el 11 % de los días; señal débil sobre la carga de los días siguientes.

### Fase 3 – Modelo de tiempo final (`src/modelo_tiempo.py`, `notebooks/02_modelo.ipynb`)
- Tiempo por segmento = distancia ÷ (capacidad × factor de competencia). Capacidad: percentil 90 de las 8 semanas previas (bici ≥ 15 km; carrera ≥ 1 km llevada a la distancia de carrera con Riegel; natación, ritmo mediano de piscina). Factor: velocidad en competencia ÷ capacidad, calibrado por tipo de segmento (bici, carrera tras la bici, carrera sin fatiga, natación) con las competencias anteriores.
- Monte Carlo de 10 000 carreras: bootstrap de las sesiones, variación del factor y estado de forma del día común a las tres disciplinas.
- Validación con origen móvil sobre 11 segmentos de competencia y el sprint completo, frente a B1 (ritmo medio de entrenamiento) y B2 (persistencia de la competencia anterior del mismo tipo). Métricas: MAPE (primaria), MAE, RMSE, sesgo y cobertura del intervalo del 80 %.

Resultados:
- **11 segmentos predichos sin datos del futuro: MAPE de 5,7 %**, frente a 6,8 % de B2 (−16 %) y 29,1 % de B1 (−80 %); MAE de 61 s frente a 86 s de B2 (−29 %). 10 de 11 tiempos reales dentro del intervalo del 80 %.
- Sprint de Calima predicho completo: 1:12:15 frente a 1:12:07 reales (+8 s); 34 s de error por segmento frente a 68 s de B2 y 120 s de B1.
- Factor de competencia por tipo: bici 1,04–1,11; carrera tras la bici 0,83–0,97; carrera sin fatiga 0,91–1,20; natación 0,82–0,85.
- Riesgo de descalificación por tiempo < 1 % con cortes por encima de 1:24:46 (sprint) y 2:47:35 (olímpico): para este atleta la rama es prácticamente nula.
- Límites: 11 predicciones (pocas para pruebas de significancia); tiempos de distinta fuente (oficial, reloj, reportado); el recorrido no está en el modelo.


### Fase 4 – Árbol de riesgos cuantificado (`src/riesgos.py`, `notebooks/03_riesgos.ipynb`)
- Cada rama como probabilidad × consecuencia en una matriz 5 × 5 (lógica GTC 45 / ISO 45001): verde 1–4, amarillo 5–9, rojo 10–25.
- Lesión: proceso de Poisson con tasas publicadas (2,39–4,6 por 1000 h) sobre las horas reales de las 6 semanas previas; días con ACWR > 1,5 con riesgo relativo 2 (supuesto, con sensibilidad).
- Enfermedad: 1,8–13,1 por 1000 días-atleta en la última semana. Incidente grave en natación: 2,40 por 100 000 hombres × 75 % en la natación. Tiempo: Monte Carlo de la Fase 3.

Resultados (Sprint Calima):
- **La lesión es el único riesgo en rojo** (6–11 %); planificar la carga (ACWR ≤ 1,3) lo baja 25 %, de 11,0 % a 8,2 %.
- El ahogamiento, el riesgo principal de Organiza, tiene < 2 en 100 000: amarillo solo por su consecuencia.
- Enfermar en la última semana: 1,3–8,8 %. Descalificación por tiempo: 0,02 % con un corte de 1:30.
- 4 de las 6 ramas se pueden cuantificar; equipo y llegada siguen siendo cualitativas.

### Fase 5 – Tablero interactivo (`src/exportar_tablero.py` → `interactivo/tablero.html`)
Página para lectores no técnicos, publicada en https://shurtado26.github.io/riesgo-tri/tablero.html:
- Selector sprint / olímpico, tiempo esperado y probabilidad de llegar a la salida y terminar.
- Los seis riesgos del árbol con su probabilidad y su nivel (semáforo).
- Interruptores para probar los controles (planificar la carga, estudio de referencia de lesiones, riesgo de enfermedad) y 100 puntos que muestran cuántos triatletas no terminarían.
- Control deslizante del tiempo de corte, calculado sobre las 10 000 carreras simuladas, y tiempo por segmento con su rango.
- Matriz de riesgos 5 × 5 que se actualiza con los controles.

La página no necesita servidor: `exportar_tablero.py` calcula los datos y los inserta en la plantilla `src/plantilla_tablero.html`.

## Cómo ejecutarlo
```bash
pip install -r requirements.txt
python src/cargar_garmin.py          # requiere la carpeta de Garmin (GARMIN_DATA)
python src/exportar_tablero.py       # regenera el tablero
jupyter nbconvert --to notebook --execute notebooks/01_eda.ipynb
```

## Estructura
```
data/carreras_oficiales.csv   triatlones: tiempos oficiales por segmento
data/competencias.csv         todas las competencias por segmento (triatlón, duatlón, pista, calle)
data/raw/, data/processed/    datos personales (no se suben)
notebooks/01_eda.ipynb        análisis exploratorio
notebooks/02_modelo.ipynb     modelo de tiempo final y validación
notebooks/03_riesgos.ipynb    árbol de riesgos cuantificado y matriz
src/modelo_tiempo.py          capacidad, factor de competencia, Monte Carlo y modelos base
src/riesgos.py                tasas publicadas, probabilidades por rama y matriz 5 × 5
src/exportar_tablero.py       genera el tablero (interactivo/tablero.html)
src/config.py                 rutas, distancias y colores
src/cargar_garmin.py          carga, limpieza y carga de entrenamiento
reports/figures/              gráficas interactivas (HTML)
```

## Referencias
- Organiza OEC S.A.S. *¿Cómo terminar un triatlón sin morir en el intento? La gestión integral de riesgos aplicada a los deportes.* https://www.organizaoec.com/
- Edwards, S. (1993). *The Heart Rate Monitor Book.* (TRIMP por zonas)
- Riegel, P. S. (1981). Athletic records and human endurance. *American Scientist*, 69(3), 285–290.
- Burns, J., Keenan, A. M., & Redmond, A. C. (2003). Factors associated with triathlon-related overuse injuries. *J Orthop Sports Phys Ther*, 33(4), 177–184.
- Guevara, S. A. et al. (2024). Injury and illness in short-course triathletes: A systematic review. *Journal of Sport and Health Science*.
- Harris, K. M. et al. (2017). Death and cardiac arrest in U.S. triathlon participants, 1985 to 2016: A case series. *Annals of Internal Medicine*, 167(8), 529–535.
- Hulin, B. T., Gabbett, T. J., Caputi, P., Lawson, D. W., & Sampson, J. A. (2016). Low chronic workload and the acute:chronic workload ratio are more predictive of injury than between-match recovery time. *Br J Sports Med*, 50(16), 1008–1012.
- Minghelli, B. et al. (2020). Triathlon-related musculoskeletal injuries: a study on a Portuguese Triathlon Championship. *Rev Assoc Med Bras*, 66(11). doi:10.1590/1806-9282.66.11.1536
- Gabbett, T. J. (2016). The training–injury prevention paradox. *British Journal of Sports Medicine*, 50(5), 273–280.
- Williams, S. et al. (2017). Better way to determine the acute:chronic workload ratio? *British Journal of Sports Medicine*, 51(3), 209–210.
- ICONTEC. GTC 45: Guía para la identificación de los peligros y la valoración de los riesgos en seguridad y salud ocupacional.
