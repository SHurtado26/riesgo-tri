"""Fase 5: genera interactivo/tablero.html a partir de los modelos.

Calcula todo lo que el tablero necesita (Monte Carlo del tiempo, probabilidades por rama)
y lo inserta como JSON dentro de la plantilla src/plantilla_tablero.html, para que la
página funcione sola, sin servidor y sin leer archivos externos.

Uso:  python src/exportar_tablero.py
"""
import json

import numpy as np
import pandas as pd

try:
    from . import config, modelo_tiempo as mt, riesgos as rz
except ImportError:
    import config
    import modelo_tiempo as mt
    import riesgos as rz

SALIDA = config.ROOT / "interactivo" / "tablero.html"
PLANTILLA = config.ROOT / "src" / "plantilla_tablero.html"


def datos() -> dict:
    act = pd.read_csv(config.DATA_PROCESSED / "actividades.csv", parse_dates=["inicio", "fecha"])
    dia = pd.read_csv(config.DATA_PROCESSED / "diario.csv", parse_dates=["fecha"], index_col="fecha")
    car = mt.cargar_carreras()
    hoy = dia.index.max() + pd.Timedelta(days=1)
    sup = mt.Supuestos(sigma_factor=mt.sigma_empirica(mt.factores(act, car)))

    out = {"fecha_datos": str(dia.index.max().date()), "distancias": {}}
    enf = rz.TASAS["enfermedad_1000d"]["valor"]
    out["enfermedad"] = {"baja": rz.riesgo_enfermedad(enf[0]), "central": rz.riesgo_enfermedad(float(np.sqrt(enf[0] * enf[1]))),
                         "alta": rz.riesgo_enfermedad(enf[1])}
    out["natacion"] = rz.riesgo_natacion_grave()

    for d in ("sprint", "olimpico"):
        sim = mt.predecir(act, hoy, d, car, sup, dist=mt.DIST_NOMINAL[d])
        real = car[car["distancia"] == d].iloc[0]
        les = {}
        for clave, tasa in (("alta", rz.TASAS["lesion_1000h_temporada"]["valor"]), ("baja", rz.TASAS["lesion_1000h_general"]["valor"])):
            a = rz.riesgo_lesion(act, dia, real["fecha"], tasa)
            b = rz.riesgo_lesion(act, dia, real["fecha"], tasa, acwr_max_control=1.3)
            les[clave] = {"sin_control": a["p"], "con_control": b["p"]}
        les["horas"] = round(a["horas"], 1)
        les["dias_acwr_alto"] = a["dias_acwr_alto"]
        out["distancias"][d] = {
            "carrera_real": {"nombre": real["carrera"], "fecha": str(real["fecha"].date()),
                             **{s: float(real[f"{s}_s"]) for s in mt.SEG}, "total": float(real["total_s"])},
            "segmentos": {s: [float(np.quantile(sim[s], q)) for q in (0.1, 0.5, 0.9)] for s in mt.SEG + ("total",)},
            # Los 10 000 tiempos simulados: la probabilidad de pasar el corte se calcula en el navegador
            "totales": np.round(np.sort(sim["total"])).astype(int).tolist(),
            "lesion": les,
        }
    return out


def main() -> None:
    d = datos()
    html = PLANTILLA.read_text(encoding="utf-8").replace("/*__DATOS__*/null", json.dumps(d, ensure_ascii=False))
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(html, encoding="utf-8")
    print(f"Guardado {SALIDA.relative_to(config.ROOT)} (datos al {d['fecha_datos']})")


if __name__ == "__main__":
    main()
