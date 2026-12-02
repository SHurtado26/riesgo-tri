"""Fase 3: modelo del tiempo final de un triatlón.

Idea: el tiempo de cada segmento = distancia / (capacidad × factor de competencia).

- **Capacidad** (lo que muestran los entrenamientos de las 8 semanas previas; las
  actividades de competencia NO cuentan como entrenamiento):
    ciclismo  percentil 90 de la velocidad en salidas exteriores de ≥ 15 km
    carrera   percentil 90 de la velocidad equivalente a la distancia del segmento
              (fórmula de Riegel) en carreras de ≥ 1 km
    natación  mediana del ritmo de piscina registrado (la mayoría se nadó sin reloj,
              así que no hay ventana: se usan todas las sesiones previas)
- **Factor de competencia** = velocidad en competencia / capacidad ese día. Se calibra por
  tipo de segmento con todas las competencias ANTERIORES a la fecha que se predice
  (data/competencias.csv):
    ciclismo, carrera_tras_bici (duatlón y triatlón), carrera_fresca (pista, 5K, primera
    carrera del duatlón) y natacion (aguas abiertas).
- **Transiciones**: media de los triatlones anteriores.
- **Incertidumbre (Monte Carlo)**: la capacidad se remuestrea (bootstrap de las sesiones),
  el factor varía con la dispersión observada entre competencias (piso 3 %) y un "estado
  de forma del día" común a las disciplinas (correlación rho); transiciones ±20 %.

Modelos base para comparar:
    B1  velocidad media de entrenamiento (sin factor de competencia)
    B2  persistencia: la velocidad de la competencia anterior del mismo tipo (Riegel a pie)
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

try:
    from . import config
except ImportError:
    import config

DISC = ("natacion", "ciclismo", "carrera")
SEG = ("natacion", "t1", "ciclismo", "t2", "carrera")
TIPO_DE_DISC = {"natacion": "natacion", "ciclismo": "ciclismo", "carrera": "carrera_tras_bici"}
DEP_DE_TIPO = {"natacion": "natacion", "ciclismo": "ciclismo", "carrera_tras_bici": "carrera", "carrera_fresca": "carrera"}
RIEGEL = 1.06          # T2 = T1 · (D2/D1)^1.06  (Riegel, 1981)
VENTANA_DIAS = 56
SIGMA_PISO, SIGMA_SIN_DATOS = 0.03, 0.05

DIST_REAL = {"sprint": {"natacion": 0.75, "ciclismo": 20, "carrera": 5},
             "olimpico": {"natacion": 1.5, "ciclismo": 40, "carrera": 9.85}}
DIST_NOMINAL = {k: {"natacion": v["natacion_m"] / 1000, "ciclismo": v["ciclismo_km"], "carrera": v["carrera_km"]}
                for k, v in config.DISTANCIAS.items()}


@dataclass
class Supuestos:
    """Supuestos explícitos del Monte Carlo. La sigma del factor sale de los datos."""
    rho_forma: float = 0.5          # correlación del estado de forma del día entre disciplinas
    sigma_transicion: float = 0.20  # variación relativa de T1 y T2
    n: int = 10_000
    semilla: int = 42


# ---------------------------------------------------------------- datos de competencia
def cargar_carreras(path=None) -> pd.DataFrame:
    """Triatlones con tiempos oficiales por segmento (para transiciones y tiempo total)."""
    path = path or config.ROOT / "data" / "carreras_oficiales.csv"
    c = pd.read_csv(path, parse_dates=["fecha"])
    for d in DISC:
        km = c["distancia"].map(lambda x: DIST_REAL[x][d])
        c[f"v_{d}"] = km / (c[f"{d}_s"] / 3600)
    return c.sort_values("fecha").reset_index(drop=True)


def cargar_competencias(path=None) -> pd.DataFrame:
    """Todos los segmentos de competencia (triatlón, duatlón y carreras a pie)."""
    path = path or config.ROOT / "data" / "competencias.csv"
    c = pd.read_csv(path, parse_dates=["fecha"])
    c = c[c["validar"] == "si"].copy()
    c["dep"] = c["tipo"].map(DEP_DE_TIPO)
    c["v"] = c["distancia_km"] / (c["tiempo_s"] / 3600)
    return c.sort_values(["fecha"]).reset_index(drop=True)


# ---------------------------------------------------------------- capacidad
def sesiones_capacidad(act: pd.DataFrame, fecha, dep: str, dist_km: float) -> pd.Series:
    """Velocidades (km/h) de las sesiones de entrenamiento que definen la capacidad antes de `fecha`."""
    fecha = pd.Timestamp(fecha)
    a = act[act["valida"] & (act["deporte"] == dep) & (act["fecha"] < fecha)]
    if "es_competencia" in a:
        a = a[~a["es_competencia"]]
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
    return _estadistico(dep)(rng.choice(v, size=(n, len(v)), replace=True))


# ---------------------------------------------------------------- calibración
def factores(act, comp: pd.DataFrame | None = None) -> pd.DataFrame:
    """Factor de competencia de cada segmento = velocidad en competencia / capacidad ese día."""
    comp = cargar_competencias() if comp is None else comp
    out = comp.copy()
    out["cap"] = [capacidad(act, f, d, km) for f, d, km in zip(out["fecha"], out["dep"], out["distancia_km"])]
    out["factor"] = out["v"] / out["cap"]
    return out


def calibrar(fac: pd.DataFrame, tipo: str, antes) -> tuple[float, float, int]:
    """Factor medio y sigma (dispersión del log-factor, piso 3 %) de un tipo, con datos anteriores a `antes`."""
    f = fac[(fac["tipo"] == tipo) & (fac["fecha"] < pd.Timestamp(antes))]["factor"].dropna()
    if f.empty:
        return np.nan, np.nan, 0
    sigma = max(float(np.std(np.log(f), ddof=1)), SIGMA_PISO) if len(f) > 1 else SIGMA_SIN_DATOS
    return float(np.exp(np.log(f).mean())), sigma, len(f)


# ---------------------------------------------------------------- predicción de un triatlón
def predecir(act, fecha, distancia: str, sup: Supuestos = Supuestos(), dist: dict | None = None,
             fac: pd.DataFrame | None = None, carreras: pd.DataFrame | None = None) -> dict:
    """Monte Carlo del tiempo por segmento (s), con todo lo anterior a `fecha`."""
    fecha = pd.Timestamp(fecha)
    dist = dist or DIST_REAL.get(distancia, DIST_NOMINAL[distancia])
    fac = factores(act) if fac is None else fac
    carreras = cargar_carreras() if carreras is None else carreras
    tri = carreras[carreras["fecha"] < fecha]
    rng = np.random.default_rng(sup.semilla)
    z_comun = rng.standard_normal(sup.n)
    out = {}
    for d in DISC:
        f_med, sigma, _ = calibrar(fac, TIPO_DE_DISC[d], fecha)
        cap = capacidad_bootstrap(act, fecha, d, dist[d], sup.n, rng)
        z = np.sqrt(sup.rho_forma) * z_comun + np.sqrt(1 - sup.rho_forma) * rng.standard_normal(sup.n)
        out[d] = dist[d] / (cap * f_med * np.exp(sigma * z)) * 3600
    for t in ("t1", "t2"):
        out[t] = tri[f"{t}_s"].mean() * np.exp(sup.sigma_transicion * rng.standard_normal(sup.n))
    out["total"] = sum(out[s] for s in SEG)
    return out


def sigmas(fac: pd.DataFrame, antes) -> dict:
    return {d: calibrar(fac, TIPO_DE_DISC[d], antes)[1] for d in DISC}


# ---------------------------------------------------------------- modelos base
def _b1_velocidad(act, fecha, dep, dist_km) -> float:
    """B1: velocidad media de entrenamiento (sin Riegel ni factor)."""
    fecha = pd.Timestamp(fecha)
    a = act[act["valida"] & (act["deporte"] == dep) & (act["fecha"] < fecha) & ~act.get("es_competencia", False)]
    if dep != "natacion":
        a = a[a["fecha"] >= fecha - pd.Timedelta(days=VENTANA_DIAS)]
        a = a[(a["entorno"] == "exterior") & (a["distancia_km"] >= 15)] if dep == "ciclismo" else a[a["distancia_km"] >= 1]
    return float(a["vel_kmh"].mean())


def _b2_velocidad(fac, tipo, fecha, dist_km) -> float:
    """B2: velocidad de la competencia anterior del mismo tipo (Riegel para carrera a pie)."""
    prev = fac[(fac["tipo"] == tipo) & (fac["fecha"] < pd.Timestamp(fecha))]
    if prev.empty:
        return np.nan
    u = prev.iloc[-1]
    return u["v"] * (u["distancia_km"] / dist_km) ** (RIEGEL - 1) if u["dep"] == "carrera" else u["v"]


# ---------------------------------------------------------------- validación con origen móvil
def origen_movil_segmentos(act, sup: Supuestos = Supuestos()) -> pd.DataFrame:
    """Predice cada segmento de competencia con lo anterior a su fecha (mínimo 1 competencia previa del tipo)."""
    fac = factores(act)
    rng = np.random.default_rng(sup.semilla)
    filas = []
    for _, s in fac.iterrows():
        f_med, sigma, n_prev = calibrar(fac, s["tipo"], s["fecha"])
        if n_prev == 0:
            continue
        cap = capacidad_bootstrap(act, s["fecha"], s["dep"], s["distancia_km"], sup.n, rng)
        t = s["distancia_km"] / (cap * f_med * np.exp(sigma * rng.standard_normal(sup.n))) * 3600
        b1, b2 = _b1_velocidad(act, s["fecha"], s["dep"], s["distancia_km"]), _b2_velocidad(fac, s["tipo"], s["fecha"], s["distancia_km"])
        filas.append({
            "fecha": s["fecha"], "evento": s["evento"], "tipo": s["tipo"], "segmento": s["segmento"],
            "distancia_km": s["distancia_km"], "fuente": s["fuente"], "competencias_previas": n_prev,
            "real_s": s["tiempo_s"], "modelo_s": float(np.median(t)),
            "p10_s": float(np.quantile(t, 0.1)), "p90_s": float(np.quantile(t, 0.9)),
            "b1_ritmo_medio_s": s["distancia_km"] / b1 * 3600, "b2_persistencia_s": s["distancia_km"] / b2 * 3600,
        })
    return pd.DataFrame(filas)


def origen_movil_triatlon(act, sup: Supuestos = Supuestos()) -> pd.DataFrame:
    """Tiempo total de cada triatlón que tenga un triatlón anterior (para transiciones y natación)."""
    car, fac = cargar_carreras(), factores(act)
    filas = []
    for _, c in car.iterrows():
        if (car["fecha"] < c["fecha"]).sum() == 0:
            continue
        mc = predecir(act, c["fecha"], c["distancia"], sup, fac=fac, carreras=car)
        dist = DIST_REAL[c["distancia"]]
        prev = car[car["fecha"] < c["fecha"]]
        b1 = {d: dist[d] / _b1_velocidad(act, c["fecha"], d, dist[d]) * 3600 for d in DISC}
        b2 = {d: dist[d] / _b2_velocidad(fac, TIPO_DE_DISC[d], c["fecha"], dist[d]) * 3600 for d in DISC}
        for b in (b1, b2):
            b.update({t: prev[f"{t}_s"].mean() for t in ("t1", "t2")})
            b["total"] = sum(b[s] for s in SEG)
        for s in SEG + ("total",):
            filas.append({"carrera": c["carrera"], "segmento": s,
                          "real_s": c["total_s"] if s == "total" else c[f"{s}_s"],
                          "modelo_s": float(np.median(mc[s])), "p10_s": float(np.quantile(mc[s], 0.1)),
                          "p90_s": float(np.quantile(mc[s], 0.9)), "b1_ritmo_medio_s": b1[s], "b2_persistencia_s": b2[s]})
    return pd.DataFrame(filas)


def metricas(df: pd.DataFrame) -> pd.DataFrame:
    """MAPE (primaria), MAE, RMSE, sesgo y cobertura del intervalo del 80 %."""
    filas = []
    for c, n in (("modelo_s", "Modelo"), ("b1_ritmo_medio_s", "B1 ritmo medio"), ("b2_persistencia_s", "B2 persistencia")):
        e = df[c] - df["real_s"]
        fila = {"Modelo": n, "MAPE (%)": round(float((e.abs() / df["real_s"]).mean() * 100), 1),
                "MAE (s)": round(float(e.abs().mean())), "RMSE (s)": round(float(np.sqrt((e ** 2).mean()))),
                "Sesgo (%)": round(float((e / df["real_s"]).mean() * 100), 1)}
        fila["Cobertura 80 %"] = (f"{int(((df.p10_s <= df.real_s) & (df.real_s <= df.p90_s)).sum())} de {len(df)}"
                                  if n == "Modelo" else "—")
        filas.append(fila)
    return pd.DataFrame(filas)
