"""Fase 3: modelo del tiempo final de un triatlón.

Idea: el tiempo de cada segmento = distancia / (capacidad × factor de competencia).

- **Capacidad** (lo que muestran los entrenamientos de las 8 semanas previas):
    ciclismo  percentil 90 de la velocidad en salidas exteriores de ≥ 15 km
    carrera   percentil 90 de la velocidad equivalente a la distancia de carrera (Riegel)
              en carreras de ≥ 1 km
    natación  mediana del ritmo de piscina registrado (la mayoría se nadó sin reloj,
              así que no hay ventana: se usan todas las sesiones previas)
- **Factor de competencia** = velocidad oficial en carrera / capacidad, calibrado con las
  carreras anteriores a la fecha que se predice. Para natación es el factor
  piscina → aguas abiertas.
- **Transiciones**: media de las carreras de calibración.
- **Incertidumbre (Monte Carlo)**: la capacidad se remuestrea (bootstrap de las sesiones),
  el factor varía con una sigma por disciplina y un "estado de forma del día" común a las
  tres disciplinas (correlación rho), y las transiciones varían ±20 %.

Modelos base para comparar:
    B1  ritmo medio de entrenamiento × distancia (sin factor de competencia)
    B2  persistencia: la velocidad de la carrera anterior (Riegel para carrera a pie)
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

try:
    from . import config
except ImportError:
    import config

DISC = ("natacion", "ciclismo", "carrera")
SEG = ("natacion", "t1", "ciclismo", "t2", "carrera")
RIEGEL = 1.06          # T2 = T1 · (D2/D1)^1.06  (Riegel, 1981)
VENTANA_DIAS = 56

# Distancias reales de cada carrera (km). El recorrido a pie del olímpico midió 9,85 km en Garmin.
DIST_REAL = {"sprint": {"natacion": 0.75, "ciclismo": 20, "carrera": 5},
             "olimpico": {"natacion": 1.5, "ciclismo": 40, "carrera": 9.85}}
DIST_NOMINAL = {k: {"natacion": v["natacion_m"] / 1000, "ciclismo": v["ciclismo_km"], "carrera": v["carrera_km"]}
                for k, v in config.DISTANCIAS.items()}


@dataclass
class Supuestos:
    """Supuestos explícitos del Monte Carlo (se pueden cambiar y se muestran en el notebook)."""
    sigma_factor: dict = field(default_factory=lambda: {"natacion": 0.05, "ciclismo": 0.05, "carrera": 0.05})
    rho_forma: float = 0.5          # correlación del estado de forma del día entre disciplinas
    sigma_transicion: float = 0.20  # variación relativa de T1 y T2
    n: int = 10_000
    semilla: int = 42


def cargar_carreras(path=None) -> pd.DataFrame:
    path = path or config.ROOT / "data" / "carreras_oficiales.csv"
    c = pd.read_csv(path, parse_dates=["fecha"])
    for d in DISC:
        km = c["distancia"].map(lambda x: DIST_REAL[x][d])
        c[f"v_{d}"] = km / (c[f"{d}_s"] / 3600)
    return c.sort_values("fecha").reset_index(drop=True)


# ---------------------------------------------------------------- capacidad
def sesiones_capacidad(act: pd.DataFrame, fecha, dep: str, dist_km: float) -> pd.Series:
    """Velocidades (km/h) de las sesiones que definen la capacidad antes de `fecha`."""
    fecha = pd.Timestamp(fecha)
    a = act[act["valida"] & (act["deporte"] == dep) & (act["fecha"] < fecha)]
    if dep == "natacion":
        return a["vel_kmh"]
    a = a[a["fecha"] >= fecha - pd.Timedelta(days=VENTANA_DIAS)]
    if dep == "ciclismo":
        return a.loc[(a["entorno"] == "exterior") & (a["distancia_km"] >= 15), "vel_kmh"]
    a = a[a["distancia_km"] >= 1]
    return a["vel_kmh"] * (a["distancia_km"] / dist_km) ** (RIEGEL - 1)


def _estadistico(dep):
    return (lambda v: np.median(v, axis=-1)) if dep == "natacion" else (lambda v: np.quantile(v, 0.9, axis=-1))


def capacidad(act, fecha, dep, dist_km) -> float:
    v = sesiones_capacidad(act, fecha, dep, dist_km).to_numpy()
    return float(_estadistico(dep)(v)) if len(v) else np.nan


def capacidad_bootstrap(act, fecha, dep, dist_km, n, rng) -> np.ndarray:
    v = sesiones_capacidad(act, fecha, dep, dist_km).to_numpy()
    muestras = rng.choice(v, size=(n, len(v)), replace=True)
    return _estadistico(dep)(muestras)


# ---------------------------------------------------------------- calibración
def factores(act, carreras: pd.DataFrame) -> pd.DataFrame:
    """Factor de competencia de cada carrera = velocidad oficial / capacidad ese día."""
    filas = []
    for _, c in carreras.iterrows():
        f = {"carrera": c["carrera"], "fecha": c["fecha"], "distancia": c["distancia"]}
        for d in DISC:
            cap = capacidad(act, c["fecha"], d, DIST_REAL[c["distancia"]][d])
            f[f"cap_{d}"], f[f"factor_{d}"] = cap, c[f"v_{d}"] / cap
        filas.append(f)
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- predicción
def predecir(act, fecha, distancia: str, calib: pd.DataFrame, sup: Supuestos = Supuestos(),
             dist: dict | None = None) -> dict:
    """Monte Carlo del tiempo por segmento (s). `calib` = carreras anteriores a `fecha`."""
    dist = dist or DIST_REAL.get(distancia, DIST_NOMINAL[distancia])
    rng = np.random.default_rng(sup.semilla)
    fac = factores(act, calib)
    # Estado de forma del día: un componente común (rho) y uno propio de cada disciplina
    z_comun = rng.standard_normal(sup.n)
    out = {}
    for d in DISC:
        cap = capacidad_bootstrap(act, fecha, d, dist[d], sup.n, rng)
        f_med = fac[f"factor_{d}"].mean()
        z = np.sqrt(sup.rho_forma) * z_comun + np.sqrt(1 - sup.rho_forma) * rng.standard_normal(sup.n)
        v = cap * f_med * np.exp(sup.sigma_factor[d] * z)
        out[d] = dist[d] / v * 3600
    for t in ("t1", "t2"):
        media = (calib[f"{t}_s"]).mean()
        out[t] = media * np.exp(sup.sigma_transicion * rng.standard_normal(sup.n))
    out["total"] = sum(out[s] for s in SEG)
    return out


def base_ritmo_medio(act, fecha, distancia, calib, dist=None) -> dict:
    """B1: velocidad media de las sesiones de capacidad × distancia (sin factor de competencia)."""
    dist = dist or DIST_REAL.get(distancia, DIST_NOMINAL[distancia])
    out = {}
    for d in DISC:
        s = sesiones_capacidad(act, fecha, d, dist[d])
        if d == "carrera":  # ritmo medio real, sin la equivalencia de Riegel
            a = act[act["valida"] & (act["deporte"] == "carrera") & (act["fecha"] < pd.Timestamp(fecha))
                    & (act["fecha"] >= pd.Timestamp(fecha) - pd.Timedelta(days=VENTANA_DIAS)) & (act["distancia_km"] >= 1)]
            s = a["vel_kmh"]
        out[d] = dist[d] / s.mean() * 3600
    for t in ("t1", "t2"):
        out[t] = calib[f"{t}_s"].mean()
    out["total"] = sum(out[s] for s in SEG)
    return out


def base_persistencia(distancia, calib, dist=None) -> dict:
    """B2: repetir la velocidad de la última carrera (Riegel para ajustar la distancia a pie)."""
    dist = dist or DIST_REAL.get(distancia, DIST_NOMINAL[distancia])
    u = calib.iloc[-1]
    du = DIST_REAL[u["distancia"]]
    out = {}
    for d in DISC:
        v = u[f"v_{d}"]
        if d == "carrera":
            v = v * (du[d] / dist[d]) ** (RIEGEL - 1)
        out[d] = dist[d] / v * 3600
    for t in ("t1", "t2"):
        out[t] = u[f"{t}_s"]
    out["total"] = sum(out[s] for s in SEG)
    return out


def origen_movil(act, carreras, sup: Supuestos = Supuestos()) -> pd.DataFrame:
    """Predice cada carrera usando solo entrenamientos y carreras anteriores a ella.

    La primera carrera no se puede predecir con el modelo (no hay carrera previa para
    calibrar el factor de competencia); se omite.
    """
    filas = []
    for i in range(1, len(carreras)):
        obj, calib = carreras.iloc[i], carreras.iloc[:i]
        mc = predecir(act, obj["fecha"], obj["distancia"], calib, sup)
        b1 = base_ritmo_medio(act, obj["fecha"], obj["distancia"], calib)
        b2 = base_persistencia(obj["distancia"], calib)
        for s in SEG + ("total",):
            real = obj["total_s"] if s == "total" else obj[f"{s}_s"]
            filas.append({
                "carrera": obj["carrera"], "segmento": s, "real_s": real,
                "modelo_s": float(np.median(mc[s])),
                "p10_s": float(np.quantile(mc[s], 0.10)), "p90_s": float(np.quantile(mc[s], 0.90)),
                "b1_ritmo_medio_s": b1[s], "b2_persistencia_s": b2[s],
            })
    return pd.DataFrame(filas)


def sigma_empirica(fac: pd.DataFrame, piso: float = 0.03) -> dict:
    """Desviación estándar del log-factor entre carreras, con un piso (pocas carreras)."""
    return {d: max(float(np.std(np.log(fac[f"factor_{d}"]), ddof=1)), piso) if len(fac) > 1 else 0.05
            for d in DISC}
