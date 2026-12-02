"""Fase 1: carga y limpieza de los datos de Garmin.

Lee los JSON que deja el sincronizador diario (Downloads/garmin/data) y produce:
    data/processed/actividades.csv   una fila por actividad (natación, ciclismo, carrera)
    data/processed/diario.csv        una fila por día: FC en reposo, estrés, Body Battery,
                                     sueño y carga de entrenamiento (TRIMP, ATL, CTL, ACWR)

No guarda coordenadas GPS, nombres de lugar ni identificadores de la cuenta.

Uso:  python src/cargar_garmin.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from . import config
except ImportError:  # ejecutado como script
    import config

DEPORTES = {
    "running": ("carrera", "exterior"),
    "track_running": ("carrera", "pista"),
    "treadmill_running": ("carrera", "interior"),
    "cycling": ("ciclismo", "exterior"),
    "road_biking": ("ciclismo", "exterior"),
    "virtual_ride": ("ciclismo", "interior"),
    "indoor_cycling": ("ciclismo", "interior"),
    "lap_swimming": ("natacion", "piscina"),
    "open_water_swimming": ("natacion", "aguas_abiertas"),
}

# Velocidades plausibles (km/h) para descartar errores de GPS o registros a medias
RANGO_VEL = {"carrera": (5, 25), "ciclismo": (10, 55), "natacion": (1.2, 8)}


def _leer_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def cargar_actividades(garmin_dir: Path = config.GARMIN_DATA) -> pd.DataFrame:
    filas = []
    for f in sorted((garmin_dir / "activities").glob("*.json")):
        if f.name.endswith("_extra.json"):
            continue
        a = _leer_json(f)
        tipo = (a.get("activityType") or {}).get("typeKey", "otro")
        deporte, entorno = DEPORTES.get(tipo, ("otro", tipo))
        zonas = [a.get(f"hrTimeInZone_{i}") for i in range(1, 6)]
        filas.append({
            "id": a["activityId"],
            "inicio": pd.Timestamp(a["startTimeLocal"]),
            "deporte": deporte,
            "entorno": entorno,
            "distancia_km": (a.get("distance") or 0) / 1000,
            "tiempo_mov_min": (a.get("movingDuration") or a.get("duration") or 0) / 60,
            "tiempo_total_min": (a.get("elapsedDuration") or a.get("duration") or 0) / 60,
            "fc_prom": a.get("averageHR"),
            "fc_max": a.get("maxHR"),
            **{f"z{i}_min": (z or 0) / 60 if z is not None else np.nan for i, z in enumerate(zonas, 1)},
            "swolf": a.get("averageSwolf"),
            "potencia_prom": a.get("avgPower"),
            "desnivel_m": a.get("elevationGain"),
        })
    df = pd.DataFrame(filas)
    df["fecha"] = df["inicio"].dt.normalize()
    df["fin"] = df["inicio"] + pd.to_timedelta(df["tiempo_total_min"], unit="min")
    df["vel_kmh"] = df["distancia_km"] / (df["tiempo_mov_min"] / 60)
    df.loc[df["tiempo_mov_min"] <= 0, "vel_kmh"] = np.nan
    # Ritmos en la unidad de cada deporte
    df["ritmo_min_km"] = np.where(df["deporte"] == "carrera", 60 / df["vel_kmh"], np.nan)
    df["ritmo_min_100m"] = np.where(df["deporte"] == "natacion", 6 / df["vel_kmh"], np.nan)

    # Validez: velocidad dentro de rango y distancia mínima
    df["valida"] = df["distancia_km"] > 0.1
    for dep, (lo, hi) in RANGO_VEL.items():
        m = df["deporte"] == dep
        df.loc[m, "valida"] &= df.loc[m, "vel_kmh"].between(lo, hi)

    df["trimp"] = _trimp(df)
    df["es_transicion"] = _marcar_transiciones(df)
    # Segmentos de competencia (data/competencias.csv): cuentan como carga, pero no como
    # entrenamiento al medir la capacidad, porque son esfuerzos de carrera.
    comp = pd.read_csv(config.ROOT / "data" / "competencias.csv")
    ids = set(comp["garmin_id"].dropna().astype("int64"))
    df["es_competencia"] = df["id"].isin(ids)
    return df.sort_values("inicio").reset_index(drop=True)


def _trimp(df: pd.DataFrame) -> pd.Series:
    """TRIMP de Edwards: minutos en cada zona de FC × peso de la zona (1 a 5).

    Si la actividad no tiene zonas, se estima con la mediana de TRIMP por minuto
    de ese deporte (se marca en `trimp_estimado`).
    """
    zonas = df[[f"z{i}_min" for i in range(1, 6)]]
    trimp = (zonas * np.arange(1, 6)).sum(axis=1, min_count=1)
    sin_fc = trimp.isna() | (zonas.sum(axis=1) < 0.5 * df["tiempo_mov_min"])
    por_min = (trimp / df["tiempo_mov_min"]).where(~sin_fc).groupby(df["deporte"]).transform("median")
    df["trimp_estimado"] = sin_fc
    return trimp.where(~sin_fc, por_min * df["tiempo_mov_min"])


def _marcar_transiciones(df: pd.DataFrame, max_min: float = 15) -> pd.Series:
    """Carrera que empieza menos de `max_min` minutos después de terminar una bici (brick)."""
    d = df.sort_values("inicio")
    out = pd.Series(False, index=df.index)
    bicis = d[d["deporte"] == "ciclismo"]
    for idx, r in d[d["deporte"] == "carrera"].iterrows():
        gap = (r["inicio"] - bicis["fin"]).dt.total_seconds() / 60
        out[idx] = bool(((gap >= -2) & (gap <= max_min)).any())
    return out


def cargar_diario(garmin_dir: Path = config.GARMIN_DATA) -> pd.DataFrame:
    filas = []
    for f in sorted((garmin_dir / "daily").glob("*.json")):
        d = _leer_json(f)
        hr = d.get("heart_rate") or {}
        st = d.get("stress") or {}
        sl = ((d.get("sleep") or {}).get("dailySleepDTO") or {})
        bb = (d.get("body_battery") or [{}])
        bb = bb[0] if bb else {}
        su = d.get("summary") or {}
        filas.append({
            "fecha": pd.Timestamp(d["date"]),
            "fc_reposo": hr.get("restingHeartRate"),
            "fc_reposo_7d": hr.get("lastSevenDaysAvgRestingHeartRate"),
            "estres_prom": st.get("avgStressLevel") if (st.get("avgStressLevel") or -1) >= 0 else np.nan,
            "bb_cargado": bb.get("charged"),
            "bb_drenado": bb.get("drained"),
            "sueno_h": (sl.get("sleepTimeSeconds") or np.nan) / 3600,
            "pasos": su.get("totalSteps"),
        })
    out = pd.DataFrame(filas).set_index("fecha").sort_index()
    # FC en reposo fuera de rango fisiológico para él (días con reloj puesto pocas horas)
    out.loc[~out["fc_reposo"].between(35, 90), "fc_reposo"] = np.nan
    return out


def _ewma(s: pd.Series, dias: int, semilla: float) -> pd.Series:
    alpha = 2 / (dias + 1)
    vals, prev = [], semilla
    for x in s.to_numpy():
        prev = prev + alpha * (x - prev)
        vals.append(prev)
    return pd.Series(vals, index=s.index)


def agregar_carga(diario: pd.DataFrame, act: pd.DataFrame) -> pd.DataFrame:
    """Carga diaria (TRIMP de ciclismo y carrera), ATL (7 d), CTL (42 d) y ACWR = ATL/CTL.

    Medias móviles exponenciales (Williams et al., 2017). El ACWR de los
    primeros 42 días no es confiable porque la CTL aún se está formando.
    """
    idx = pd.date_range(min(diario.index.min(), act["fecha"].min()), diario.index.max(), freq="D")
    out = diario.reindex(idx)
    for dep in ("natacion", "ciclismo", "carrera"):
        out[f"carga_{dep}"] = act[act["deporte"] == dep].groupby("fecha")["trimp"].sum().reindex(idx).fillna(0)
    # La natación se hizo casi siempre sin reloj: incluir las pocas sesiones registradas
    # metería picos falsos. La carga se calcula con ciclismo y carrera, que están completos.
    out["carga"] = out["carga_ciclismo"] + out["carga_carrera"]
    # Semilla = carga media de los primeros 42 días (si no, la media arranca en el valor del día 1)
    semilla = out["carga"].iloc[:42].mean()
    out["atl"] = _ewma(out["carga"], 7, semilla)
    out["ctl"] = _ewma(out["carga"], 42, semilla)
    out["acwr"] = out["atl"] / out["ctl"]
    out.loc[out.index < idx[0] + pd.Timedelta(days=42), "acwr"] = np.nan
    out.index.name = "fecha"
    return out


def main() -> None:
    config.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    act = cargar_actividades()
    diario = agregar_carga(cargar_diario(), act)
    act.to_csv(config.DATA_PROCESSED / "actividades.csv", index=False)
    diario.to_csv(config.DATA_PROCESSED / "diario.csv")
    tri = act[act["deporte"] != "otro"]
    print(f"Actividades: {len(act)} ({len(tri)} de triatlón, {(~tri['valida']).sum()} descartadas por rango)")
    print(tri.groupby("deporte").agg(n=("id", "size"), km=("distancia_km", "sum"), horas=("tiempo_mov_min", lambda s: s.sum() / 60)).round(1))
    print(f"Días: {len(diario)} ({diario.index.min().date()} → {diario.index.max().date()}), "
          f"FC reposo en {diario['fc_reposo'].notna().sum()}, sueño en {diario['sueno_h'].notna().sum()}")


if __name__ == "__main__":
    main()
