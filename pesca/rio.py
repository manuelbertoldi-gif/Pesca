# -*- coding: utf-8 -*-
"""Caudal y corriente de un río.

En el Plata manda la marea; en un río manda la crecida. El caudal se pide al
modelo hidrológico **GloFAS** (servido por Open-Meteo), que da el caudal diario
en m³/s para 30 días hacia atrás y 14 hacia adelante.

Con eso se calcula:
  * el caudal de cada día y su relación con la mediana de los últimos 30 días,
  * el nivel: de bajante fuerte a crecida grande,
  * la tendencia (subiendo, bajando o parejo) mirando 3 días para adelante,
  * un índice de corriente de 0 a 100, que es lo que entra al modelo de pique.

La serie diaria se interpola suavemente para poder puntuar hora por hora.
"""

import json
import math
from datetime import datetime, timedelta

from . import config, util

# Cuánto se aparta el caudal de la mediana para considerar que hay crecida.
_NIVELES = [
    (0.55, "bajante-fuerte", "bajante fuerte"),
    (0.80, "bajante", "bajante"),
    (1.15, "normal", "normal"),
    (1.60, "crecida", "crecida"),
    (99.0, "crecida-grande", "crecida grande"),
]

# El índice de corriente llega a 100 cuando el caudal es 1.8 veces la mediana.
_REF_CORRIENTE = 1.8

# Cómo se nombra cada nivel en el texto que ve el pescador.
_FRASES = {
    "bajante-fuerte": "río muy bajo",
    "bajante": "río en bajante",
    "normal": "río normal",
    "crecida": "río de crecida",
    "crecida-grande": "río desbordado",
}


def _val(lista, i):
    if not lista or i < 0 or i >= len(lista):
        return None
    return lista[i]


def _mediana(valores):
    vals = sorted(v for v in valores if v is not None)
    if not vals:
        return None
    n = len(vals)
    medio = n // 2
    if n % 2:
        return vals[medio]
    return (vals[medio - 1] + vals[medio]) / 2.0


def cargar(lugar, forzar=False):
    """Caudal diario (30 días atrás, 14 adelante) con caché por lugar."""
    tz = util.zona(lugar["tz"])

    def productor():
        url = util.url_con(
            config.RIO_URL,
            latitude=lugar["lat"],
            longitude=lugar["lon"],
            daily=config.RIO_VARIABLES,
            past_days=30,
            forecast_days=14,
            timezone=lugar["tz"],
        )
        crudo = json.loads(util.http_get(url, timeout=30))
        diario = crudo.get("daily") or {}
        tiempos = diario.get("time") or []
        caudales = diario.get("river_discharge") or []
        maximos = diario.get("river_discharge_max") or []
        minimos = diario.get("river_discharge_min") or []

        hoy = datetime.now(tz).date().isoformat()
        dias = []
        for i, fecha in enumerate(tiempos):
            caudal = _val(caudales, i)
            if caudal is None:
                continue
            dias.append({
                "fecha": fecha,
                "caudal": round(float(caudal), 0),
                "max": _redondear(_val(maximos, i)),
                "min": _redondear(_val(minimos, i)),
            })
        if len(dias) < 10:
            raise util.ErrorFuente(
                "el modelo de caudal devolvió muy pocos días (%d)" % len(dias))

        # La referencia es la mediana de los 30 días anteriores a hoy: así el
        # nivel se mide contra lo que viene haciendo este río, no contra una
        # tabla fija que envejece.
        pasados = [d["caudal"] for d in dias if d["fecha"] < hoy]
        base = _mediana(pasados) or _mediana([d["caudal"] for d in dias])
        if not base:
            raise util.ErrorFuente("no pude calcular la mediana del caudal")

        for d in dias:
            d["ratio"] = round(d["caudal"] / base, 2)
            clave, texto = _nivel(d["ratio"])
            d["nivel"] = clave
            d["nivel_texto"] = texto

        puntos = []
        for d in dias:
            momento = datetime.fromisoformat(d["fecha"] + "T12:00:00")
            puntos.append([momento.replace(tzinfo=tz).isoformat(),
                           d["caudal"]])

        return {
            "fuente": lugar.get("rio_meta", {}).get("fuente", "GloFAS"),
            "actualizado": datetime.now(tz).isoformat(),
            "unidad": "m³/s",
            "base": round(base, 0),
            "hoy": hoy,
            "dias": dias,
            "puntos": puntos,
        }

    datos, meta = util.obtener("%s-rio" % lugar["id"], config.TTL["rio"],
                               productor, forzar)
    return datos, meta


def _redondear(x):
    return round(float(x), 0) if x is not None else None


def _nivel(ratio):
    for limite, clave, texto in _NIVELES:
        if ratio < limite:
            return clave, texto
    return "crecida-grande", "crecida grande"


def puntos(datos, tz=None):
    """Serie (datetime, caudal) a partir del paquete cacheado."""
    salida = []
    for marca, caudal in datos.get("puntos") or []:
        t = datetime.fromisoformat(marca)
        if t.tzinfo is None and tz is not None:
            t = t.replace(tzinfo=tz)
        salida.append((t, float(caudal)))
    return salida


def caudal_en(serie, t):
    """Caudal interpolado (m³/s) en un instante cualquiera."""
    if not serie:
        return None
    if t <= serie[0][0]:
        return serie[0][1]
    if t >= serie[-1][0]:
        return serie[-1][1]
    for i in range(1, len(serie)):
        t1, q1 = serie[i]
        if t <= t1:
            t0, q0 = serie[i - 1]
            dur = (t1 - t0).total_seconds()
            if dur <= 0:
                return q1
            u = (t - t0).total_seconds() / dur
            # Interpolación con coseno: la serie diaria queda suave, sin
            # escalones, que es como se comporta un río de verdad.
            suave = (1 - math.cos(math.pi * u)) / 2.0
            return q0 + (q1 - q0) * suave
    return serie[-1][1]


def indice(caudal, base):
    """Corriente de 0 a 100 (referencia: 1.8 × la mediana = 100 %)."""
    if caudal is None or not base:
        return 0
    ratio = caudal / base
    return int(round(util.limitar(ratio / _REF_CORRIENTE * 100.0, 3, 100)))


def indice_texto(idx):
    if idx < 20:
        return "muy poca"
    if idx < 40:
        return "poca"
    if idx < 60:
        return "normal"
    if idx < 80:
        return "mucha"
    return "muy fuerte"


def tendencia(serie, t, horas=72):
    """Cuánto cambia el caudal en las próximas `horas` (fracción)."""
    ahora = caudal_en(serie, t)
    luego = caudal_en(serie, t + timedelta(hours=horas))
    if not ahora or luego is None:
        return None
    return (luego - ahora) / ahora


def tendencia_texto(frac):
    if frac is None:
        return "sin dato"
    if frac > 0.20:
        return "subiendo fuerte"
    if frac > 0.07:
        return "subiendo"
    if frac < -0.20:
        return "bajando fuerte"
    if frac < -0.07:
        return "bajando"
    return "parejo"


def pico(serie, desde, dias=7):
    """Caudal máximo previsto y cuándo, dentro de la ventana."""
    recorte = [(t, q) for t, q in serie if desde <= t <= desde + timedelta(days=dias)]
    if not recorte:
        return None
    t, q = max(recorte, key=lambda x: x[1])
    return {"t": t.isoformat(), "caudal": round(q, 0)}


def estado(datos, serie, ahora):
    """Situación del río ahora: caudal, nivel, tendencia y pico previsto."""
    caudal = caudal_en(serie, ahora)
    base = datos.get("base") or 0
    if caudal is None:
        return {"caudal": None, "base": base, "indice": 0,
                "indice_texto": "sin dato", "nivel": "sin dato",
                "nivel_texto": "sin dato", "tendencia": None,
                "tendencia_texto": "sin dato", "pico": None}
    ratio = caudal / base if base else 0
    _, texto = _nivel(ratio)
    frac = tendencia(serie, ahora)
    return {
        "caudal": round(caudal, 0),
        "base": round(base, 0),
        "ratio": round(ratio, 2),
        "nivel": _nivel(ratio)[0],
        "nivel_texto": texto,
        "indice": indice(caudal, base),
        "indice_texto": indice_texto(indice(caudal, base)),
        "tendencia": round(frac, 3) if frac is not None else None,
        "tendencia_texto": tendencia_texto(frac),
        "pico": pico(serie, ahora),
        "unidad": "m³/s",
    }


def curva(datos, serie, desde, hasta, paso_min=180):
    """Serie de caudal e índice de corriente entre dos instantes."""
    base = datos.get("base") or 0
    salida = []
    t = desde
    while t <= hasta:
        q = caudal_en(serie, t)
        if q is not None:
            salida.append({
                "t": t.isoformat(),
                "caudal": round(q, 0),
                "corriente": indice(q, base),
            })
        t += timedelta(minutes=paso_min)
    return salida


def por_dia(datos, tz, dias=7, desde=None):
    """Resumen día por día desde hoy."""
    desde = desde or datetime.now(tz)
    inicio = desde.date().isoformat()
    salida = {}
    for d in datos.get("dias") or []:
        if d["fecha"] < inicio:
            continue
        if len(salida) >= dias:
            break
        salida[d["fecha"]] = d
    return salida


def factor_corriente(datos, serie, t):
    """Aporte de la corriente al pique (-1..1).

    Un río que baja con caudal normal o de crecida mueve comida y enturbia el
    agua: eso activa a los de fondo y a los depredadores. La bajante deja el
    agua clara y quieta, y la crecida desbordada dispersa todo.
    """
    caudal = caudal_en(serie, t)
    if caudal is None:
        return 0.0, "sin datos de caudal"
    base = datos.get("base") or 0
    if not base:
        return 0.0, "sin referencia de caudal"
    ratio = caudal / base
    val = util.interp_lineal(ratio, [0.35, 0.55, 0.75, 0.95, 1.15, 1.40,
                                     1.80, 2.40, 3.20],
                             [-0.65, -0.45, -0.15, 0.35, 0.65, 0.75,
                              0.50, 0.10, -0.35]) or 0.0
    frac = tendencia(serie, t, horas=48)
    if frac is not None:
        val += 0.30 * util.limitar(frac, -1.0, 1.0)
    val = util.limitar(val, -1.0, 1.0)

    clave, _ = _nivel(ratio)
    txt = "%s: %s m³/s (%s%% de la mediana)" % (
        _FRASES.get(clave, "río normal"), _miles(caudal), round(ratio * 100))
    if frac is not None and frac > 0.12:
        txt += ", subiendo"
    elif frac is not None and frac < -0.12:
        txt += ", bajando"
    return val, txt


def _miles(x):
    """12345 -> '12.345' (separador de miles a la argentina)."""
    try:
        return "{:,.0f}".format(float(x)).replace(",", ".")
    except (TypeError, ValueError):
        return "—"