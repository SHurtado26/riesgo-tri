"""Fase 4: cuantificación de las ramas del árbol de riesgos de Organiza OEC.

Cada rama se valora como probabilidad × consecuencia en una matriz 5 × 5 (misma lógica
GTC 45 / ISO 45001 que el proyecto de gestión de riesgos):
    probabilidad 1–5 por rangos de P, consecuencia 1–5 por severidad,
    nivel = P × C  →  verde 1–4, amarillo 5–9, rojo 10–25.

Las tasas base vienen de la literatura (citas en TASAS) y se combinan con los datos
del atleta (horas reales, ACWR, FC en reposo, Monte Carlo del tiempo).
"""
import numpy as np
import pandas as pd

# ---------------------------------------------------------------- tasas publicadas
TASAS = {
    "lesion_1000h_temporada": {
        "valor": 4.6, "unidad": "lesiones por 1000 h de entrenamiento (temporada de competencia)",
        "fuente": "Burns, Keenan y Redmond (2003). J Orthop Sports Phys Ther, 33(4), 177–184.",
    },
    "lesion_1000h_general": {
        "valor": 2.39, "unidad": "lesiones por 1000 h de entrenamiento",
        "fuente": "Minghelli et al. (2020). Rev Assoc Med Bras, 66(11). doi:10.1590/1806-9282.66.11.1536",
    },
    "enfermedad_1000d": {
        "valor": (1.8, 13.1), "unidad": "enfermedades por 1000 días-atleta (rango)",
        "fuente": "Guevara et al. (2024). Injury and illness in short-course triathletes: a systematic review. J Sport Health Sci.",
    },
    "muerte_paro_100k_hombres": {
        "valor": 2.40, "unidad": "muertes o paros cardíacos por 100 000 participantes (hombres)",
        "fuente": "Harris et al. (2017). Ann Intern Med, 167(8), 529–535.",
    },
    "fraccion_natacion": {
        "valor": 90 / 120, "unidad": "fracción de muertes súbitas y paros ocurridos en la natación (90 de 120)",
        "fuente": "Harris et al. (2017).",
    },
}

# Supuestos explícitos (se muestran en el notebook y se pueden cambiar)
RR_ACWR = 2.0            # riesgo relativo de lesión en días con ACWR > 1,5 (supuesto conservador;
                         # en rugby se reportó 3,4–5,8 con ACWR ≥ 1,6: Hulin et al., 2016)
VENTANA_DIAS = 42        # preparación: 6 semanas antes de la carrera
DIAS_ENFERMEDAD = 7      # una enfermedad en la última semana impide competir bien

# ---------------------------------------------------------------- escalas de la matriz
CORTES_P = [0.001, 0.01, 0.05, 0.20]     # <0,1 % · 0,1–1 % · 1–5 % · 5–20 % · >20 %
NOMBRES_P = {1: "Muy baja (< 0,1 %)", 2: "Baja (0,1–1 %)", 3: "Media (1–5 %)", 4: "Alta (5–20 %)", 5: "Muy alta (> 20 %)"}
NOMBRES_C = {1: "Insignificante", 2: "Menor", 3: "Moderada", 4: "Mayor", 5: "Catastrófica"}
DESC_C = {1: "pierde unos minutos", 2: "peor tiempo o molestia", 3: "no compite o semanas sin entrenar",
          4: "no termina la carrera", 5: "lesión grave o muerte"}


def nivel_p(p: float) -> int:
    return 1 + int(np.searchsorted(CORTES_P, p, side="right"))


def semaforo(n: int) -> str:
    return "Rojo" if n >= 10 else "Amarillo" if n >= 5 else "Verde"


# ---------------------------------------------------------------- ramas cuantificadas
def p_poisson(tasa_por_unidad: float, exposicion: float) -> float:
    """Probabilidad de al menos un evento con tasa constante (proceso de Poisson)."""
    return float(1 - np.exp(-tasa_por_unidad * exposicion))


def riesgo_lesion(act: pd.DataFrame, dia: pd.DataFrame, fecha, tasa_1000h: float,
                  rr: float = RR_ACWR, acwr_max_control: float | None = None) -> dict:
    """P(lesión en las 6 semanas previas), ponderando cada día por su ACWR.

    Horas reales de ciclismo y carrera en la ventana; la natación (sin reloj) no se cuenta,
    así que el resultado es una cota inferior. Con `acwr_max_control` se simula el control
    "planificar la carga": ningún día supera ese ACWR (riesgo relativo 1).
    """
    fecha = pd.Timestamp(fecha)
    ini = fecha - pd.Timedelta(days=VENTANA_DIAS)
    a = act[act["valida"] & act["deporte"].isin(["ciclismo", "carrera"]) & (act["fecha"] >= ini) & (act["fecha"] < fecha)]
    horas_dia = a.groupby("fecha")["tiempo_mov_min"].sum() / 60
    acwr = dia.loc[ini: fecha - pd.Timedelta(days=1), "acwr"]
    rr_dia = pd.Series(np.where(acwr > 1.5, rr, 1.0), index=acwr.index)
    if acwr_max_control is not None:
        rr_dia[:] = 1.0
    exposicion = float((horas_dia.reindex(rr_dia.index).fillna(0) * rr_dia).sum())
    return {"horas": float(horas_dia.sum()), "dias_acwr_alto": int((acwr > 1.5).sum()),
            "p": p_poisson(tasa_1000h / 1000, exposicion)}


def riesgo_enfermedad(tasa_1000d: float, dias: int = DIAS_ENFERMEDAD) -> float:
    return p_poisson(tasa_1000d / 1000, dias)


def riesgo_natacion_grave() -> float:
    t = TASAS["muerte_paro_100k_hombres"]["valor"] / 100_000
    return t * TASAS["fraccion_natacion"]["valor"]


def riesgo_tiempo(totales_s: np.ndarray, corte_s: float) -> float:
    return float((np.asarray(totales_s) > corte_s).mean())


def matriz(ramas: pd.DataFrame, col_p: str) -> pd.DataFrame:
    """Agrega nivel de probabilidad, nivel de riesgo y semáforo para la columna de P dada."""
    out = ramas.copy()
    out["nivel_p"] = out[col_p].map(nivel_p)
    out["nivel"] = out["nivel_p"] * out["consecuencia"]
    out["semaforo"] = out["nivel"].map(semaforo)
    return out
