"""Rutas, distancias de carrera y resultados oficiales del proyecto."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "reports" / "figures"

# Los datos crudos NO se copian al proyecto: se leen de la carpeta que el
# sincronizador diario de Garmin mantiene al día (Downloads/garmin/data).
# Se puede cambiar con la variable de entorno GARMIN_DATA.
GARMIN_DATA = Path(os.environ.get("GARMIN_DATA", Path.home() / "Downloads" / "garmin" / "data"))

# Distancias oficiales (World Triathlon)
DISTANCIAS = {
    "sprint":   {"natacion_m": 750,  "ciclismo_km": 20, "carrera_km": 5},
    "olimpico": {"natacion_m": 1500, "ciclismo_km": 40, "carrera_km": 10},
}

# Umbrales fisiológicos (de perfil.json, Downloads/garmin/data)
LTHR = 194  # FC de umbral láctico, ppm

# Colores fijos por disciplina (paleta categórica validada, orden fijo)
COLORES = {"natacion": "#2a78d6", "ciclismo": "#eb6834", "carrera": "#1baf7a"}
NOMBRES = {"natacion": "Natación", "ciclismo": "Ciclismo", "carrera": "Carrera"}
