# -*- coding: utf-8 -*-
"""Mareas del Río de la Plata y estimación de la correntada.

Fuente: tide-forecast.com, estación La Plata (Puerto La Plata), que es la más
cercana al malecón de Berisso (~8 km).

Entre una pleamar y una bajamar la página no da la curva, así que se
interpola con una cosenoide, que es la forma estándar de reconstruir la marea
astronómica entre extremos. La derivada de esa curva da la intensidad de la
corriente: máxima a media marea, nula en las paradas.
"""

import json
import math
import os
import re
from datetime import datetime, timedelta

from . import config, util

MESES = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}

_RE_FILA = re.compile(
    r"<td>(High|Low)\s*Tide</td>\s*<td><b>\s*(\d{1,2}:\d{2}\s*[AP]M)</b>"
    r"\s*<span[^>]*>\((\w{3})\s+(\d{1,2})\s+(\w+)\)</span></td>"
    r".*?<b[^>]*>([\d.]+)\s*m</b>", re.S)

_RE_FECHA = re.compile(
    r"(\d{1,2})\s+(January|February|March|April|May|June|July|August|"
    r"September|October|November|December)\s+(\d{4})", re.I)

# Referencia de corriente: 0.20 m/h de cambio de nivel se toma como 100 %.
_REF_CORRIENTE = 0.20


def _a_datetime(hora_txt, dia, mes, anio, tz):
    h, m = 0, 0
    mt = re.match(r"(\d{1,2}):(\d{2})\s*([AP]M)", hora_txt.strip(), re.I)
    if not mt:
        raise ValueError("hora ilegible: %r" % hora_txt)
    h, m, suf = int(mt.group(1)), int(mt.group(2)), mt.group(3).upper()
    if suf == "AM" and h == 12:
        h = 0
    elif suf == "PM" and h != 12:
        h += 12
    return datetime(anio, mes, dia, h, m, tzinfo=tz)


def parsear(html, tz):
    """Extrae los extremos de marea del HTML de tide-forecast."""
    fechas = _RE_FECHA.findall(html)
    if not fechas:
        raise util.ErrorFuente("No encontré la fecha de referencia en mareas")
    anio_base = int(fechas[0][2])

    filas = _RE_FILA.findall(html)
    if not filas:
        raise util.ErrorFuente("No encontré la tabla de mareas")

    eventos = []
    anio = anio_base
    mes_prev = None
    for (tipo, hora, _dia_sem, dia, mes_nom, altura) in filas:
        mes = MESES.get(mes_nom.lower())
        if mes is None:
            continue
        if mes_prev is not None and mes < mes_prev:
            anio += 1
        mes_prev = mes
        try:
            t = _a_datetime(hora, int(dia), mes, anio, tz)
        except ValueError:
            continue
        eventos.append({
            "t": t,
            "tipo": "pleamar" if tipo == "High" else "bajamar",
            "altura": float(altura),
        })

    eventos.sort(key=lambda e: e["t"])

    # Sacar duplicados y saltos raros de fecha
    limpios = []
    for e in eventos:
        if limpios and abs((e["t"] - limpios[-1]["t"]).total_seconds()) < 60:
            continue
        if limpios and e["t"] < limpios[-1]["t"]:
            continue
        limpios.append(e)
        if len(limpios) >= 120:
            break
    if len(limpios) < 4:
        raise util.ErrorFuente("Mareas insuficientes (%d eventos)" % len(limpios))
    return limpios


def _serializar(eventos):
    return [{"t": e["t"].isoformat(), "tipo": e["tipo"], "altura": e["altura"]}
            for e in eventos]


def _deserializar(datos, tz):
    salida = []
    for e in datos:
        t = datetime.fromisoformat(e["t"])
        if t.tzinfo is None:
            t = t.replace(tzinfo=tz)
        salida.append({"t": t, "tipo": e["tipo"], "altura": e["altura"]})
    return salida


def _limpiar_extremos(candidatos, min_sep_h=3.0, min_amplitud=0.08):
    """Deja extremos que alternan, separados y con amplitud real.

    El muestreo horario genera ondulaciones de pocos centímetros que no son
    una marea: sin este filtro aparecerían "pleamares" de 2 horas de duración.
    """
    limpios = []
    for e in candidatos:
        if limpios:
            ult = limpios[-1]
            if e["tipo"] == ult["tipo"]:
                mas_extremo = (e["altura"] > ult["altura"]
                               if e["tipo"] == "pleamar"
                               else e["altura"] < ult["altura"])
                if mas_extremo:
                    limpios[-1] = e
                continue
            sep = (e["t"] - ult["t"]).total_seconds() / 3600.0
            if sep < min_sep_h:
                continue
            if abs(e["altura"] - ult["altura"]) < min_amplitud:
                continue
        limpios.append(e)
    return limpios


def ruta_oficial(lugar):
    """Dónde queda guardada la tabla oficial que se trae a mano."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "oficiales", "%s-mareas.json" % lugar["id"])


def guardar_oficial(lugar, eventos):
    """Deja la tabla oficial en el proyecto, para no depender de la red."""
    ruta = ruta_oficial(lugar)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({"estacion": lugar["marea"]["estacion"],
                   "actualizado": datetime.now(tz=util.zona(lugar["tz"])).isoformat(
                       timespec="minutes"),
                   "eventos": _serializar(eventos)}, f,
                  ensure_ascii=False, separators=(",", ":"))
    return ruta


def _desde_archivo(lugar, tz, ahora=None):
    """Lee la tabla oficial guardada, si sigue cubriendo la fecha de hoy.

    Una descarga de tide-forecast trae ~30 días, así que alcanza para varias
    semanas aunque después la fuente no se pueda leer.
    """
    ruta = ruta_oficial(lugar)
    if not os.path.isfile(ruta):
        return None
    try:
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
        eventos = _deserializar(datos.get("eventos") or [], tz)
    except Exception:  # noqa: BLE001
        return None
    if len(eventos) < 4:
        return None
    ahora = ahora or datetime.now(tz)
    # Sirve solo si la tabla abarca el momento actual
    if not (eventos[0]["t"] <= ahora <= eventos[-1]["t"]):
        return None
    return eventos


def _desde_openmeteo(lugar, tz):
    """Respaldo: extremos deducidos de la curva de nivel del mar del modelo.

    Se usa solo si la tabla oficial no se puede leer. Las alturas quedan
    referidas al nivel medio del mar, no al cero del puerto, así que el
    tablero las muestra con una aclaración.
    """
    url = ("https://marine-api.open-meteo.com/v1/marine?latitude=%.4f"
           "&longitude=%.4f&hourly=sea_level_height_msl&timezone=%s"
           "&forecast_days=7"
           % (lugar["lat"], lugar["lon"], lugar["tz"]))
    datos = json.loads(util.http_get(url, timeout=25))
    horas = (datos.get("hourly") or {}).get("time") or []
    alturas = (datos.get("hourly") or {}).get("sea_level_height_msl") or []

    puntos = []
    for marca, altura in zip(horas, alturas):
        if altura is None:
            continue
        puntos.append((datetime.fromisoformat(marca).replace(tzinfo=tz),
                       float(altura)))
    if len(puntos) < 12:
        raise util.ErrorFuente("el respaldo de mareas no devolvió datos")

    candidatos = []
    for i in range(1, len(puntos) - 1):
        (_, h0), (t1, h1), (_, h2) = puntos[i - 1], puntos[i], puntos[i + 1]
        if h1 >= h0 and h1 > h2:
            tipo = "pleamar"
        elif h1 <= h0 and h1 < h2:
            tipo = "bajamar"
        else:
            continue
        candidatos.append({"t": t1, "tipo": tipo, "altura": round(h1, 2)})

    eventos = _limpiar_extremos(candidatos)
    if len(eventos) < 4:
        raise util.ErrorFuente("el respaldo no alcanzó para armar la tabla")
    return eventos


def cargar(lugar, forzar=False):
    """Eventos de marea, con caché por lugar y respaldo si la fuente falla."""
    tz = util.zona(lugar["tz"])
    fuente = lugar["marea"]

    def productor():
        error_oficial = None
        try:
            html = util.http_get(fuente["url"], timeout=30)
            eventos = parsear(html, tz)
            origen = "oficial"
        except Exception as e:  # noqa: BLE001
            eventos = None
            origen = "guardada"
            error_oficial = str(e)
        if not eventos:
            # Segunda oportunidad: la tabla oficial que dejamos guardada
            eventos = _desde_archivo(lugar, tz)
        if not eventos:
            origen = "modelo"
            eventos = _desde_openmeteo(lugar, tz)
        return {"estacion": fuente["estacion"],
                "eventos": _serializar(eventos),
                "origen": origen,
                "error_oficial": error_oficial}

    datos, meta = util.obtener("%s-mareas" % lugar["id"], config.TTL["mareas"],
                               productor, forzar)
    meta = dict(meta)
    meta["origen_datos"] = datos.get("origen", "oficial")
    if datos.get("error_oficial"):
        meta["error_oficial"] = datos["error_oficial"]
    return _deserializar(datos["eventos"], tz), meta


# ---------------------------------------------------------------------------
# Curva y corriente
# ---------------------------------------------------------------------------

def _periodo_medio(eventos):
    """Separación media entre extremos consecutivos (~6.2 h)."""
    if len(eventos) < 2:
        return timedelta(hours=6.2)
    difs = [(eventos[i + 1]["t"] - eventos[i]["t"]).total_seconds()
            for i in range(len(eventos) - 1)]
    difs = [d for d in difs if 3 * 3600 < d < 10 * 3600]
    if not difs:
        return timedelta(hours=6.2)
    return timedelta(seconds=sum(difs) / len(difs))


def _par(eventos, t):
    """Extremos que rodean t. Fuera de la serie se agrega un extremo virtual."""
    if len(eventos) < 2:
        return None
    if t < eventos[0]["t"]:
        per = _periodo_medio(eventos)
        virtual = {"t": eventos[0]["t"] - per,
                   "tipo": eventos[1]["tipo"],
                   "altura": eventos[1]["altura"]}
        return virtual, eventos[0]
    for i in range(len(eventos) - 1):
        if eventos[i]["t"] <= t <= eventos[i + 1]["t"]:
            return eventos[i], eventos[i + 1]
    per = _periodo_medio(eventos)
    virtual = {"t": eventos[-1]["t"] + per,
               "tipo": eventos[-2]["tipo"],
               "altura": eventos[-2]["altura"]}
    return eventos[-1], virtual


def altura_en(eventos, t):
    """Altura interpolada (m) y derivada (m/h) en un instante."""
    par = _par(eventos, t)
    if not par:
        return None, None
    a, b = par
    dur = (b["t"] - a["t"]).total_seconds()
    if dur <= 0:
        return a["altura"], 0.0
    u = (t - a["t"]).total_seconds() / dur
    u = min(1.0, max(0.0, u))
    dh = b["altura"] - a["altura"]
    h = a["altura"] + dh * (1 - math.cos(math.pi * u)) / 2.0
    dt_h = dh * math.pi / (2 * dur / 3600.0) * math.sin(math.pi * u)
    return h, dt_h


def correntada_indice(dhdt):
    if dhdt is None:
        return 0
    return util.limitar(abs(dhdt) / _REF_CORRIENTE * 100.0, 0, 100)


def correntada_texto(indice):
    if indice < 8:
        return "parada"
    if indice < 30:
        return "débil"
    if indice < 58:
        return "moderada"
    if indice < 82:
        return "fuerte"
    return "muy fuerte"


def sentido(dhdt):
    if dhdt is None or abs(dhdt) < 0.005:
        return "parada"
    return "creciente" if dhdt > 0 else "vaciante"


def curva(eventos, desde, hasta, paso_min=30):
    """Serie de altura y correntada entre dos instantes."""
    serie = []
    t = desde
    while t <= hasta:
        h, dh = altura_en(eventos, t)
        if h is not None:
            serie.append({
                "t": t.isoformat(),
                "altura": round(h, 2),
                "dh": round(dh, 4) if dh is not None else None,
                "correntada": round(correntada_indice(dh), 0),
            })
        t += timedelta(minutes=paso_min)
    return serie


def estado(eventos, ahora):
    """Situación de marea ahora: altura, sentido, próxima parada."""
    h, dh = altura_en(eventos, ahora)
    proximo = None
    for e in eventos:
        if e["t"] > ahora:
            proximo = e
            break
    anterior = None
    for e in eventos:
        if e["t"] <= ahora:
            anterior = e

    idx = correntada_indice(dh)
    res = {
        "altura": round(h, 2) if h is not None else None,
        "dh": round(dh, 4) if dh is not None else None,
        "correntada": round(idx, 0),
        "correntada_texto": correntada_texto(idx),
        "sentido": sentido(dh),
        "ultima": _ev_dic(anterior),
        "proxima": _ev_dic(proximo),
    }
    if proximo:
        res["minutos_proxima"] = int((proximo["t"] - ahora).total_seconds() / 60)
    if anterior:
        res["minutos_desde_ultima"] = int(
            (ahora - anterior["t"]).total_seconds() / 60)
    return res


def _ev_dic(e):
    if not e:
        return None
    return {"t": e["t"].isoformat(), "tipo": e["tipo"], "altura": e["altura"]}


def por_dia(eventos, tz, dias=8, desde=None):
    """Agrupa los extremos por fecha local y calcula la amplitud del día."""
    desde = desde or datetime.now(tz)
    inicio = desde.replace(hour=0, minute=0, second=0, microsecond=0)
    salida = {}
    for i in range(dias):
        fecha = (inicio + timedelta(days=i)).date().isoformat()
        evs = [e for e in eventos
               if e["t"].astimezone(tz).date().isoformat() == fecha]
        if not evs:
            continue
        alturas = [e["altura"] for e in evs]
        salida[fecha] = {
            "eventos": [_ev_dic(e) for e in evs],
            "maxima": max(alturas),
            "minima": min(alturas),
            "amplitud": round(max(alturas) - min(alturas), 2),
        }
    return salida


def factor_marea(eventos, t):
    """Aporte de la marea al pique: agua moviéndose es mejor que parada.

    Devuelve -1..1. Se premia la correntada moderada/fuerte y se castiga
    la parada, que en el Río de la Plata suele ser el momento más flojo.
    """
    h, dh = altura_en(eventos, t)
    if h is None:
        return 0.0, "sin datos de marea"
    idx = correntada_indice(dh)
    if idx < 8:
        v = -0.55
        txt = "marea parada, agua quieta"
    elif idx < 30:
        v = 0.15
        txt = "correntada débil"
    elif idx < 58:
        v = 0.65
        txt = "correntada moderada, buena"
    elif idx < 82:
        v = 0.85
        txt = "correntada fuerte"
    else:
        v = 0.45
        txt = "correntada muy fuerte, cuesta fondear"
    if sentido(dh) == "creciente":
        txt += " y entrando"
    elif sentido(dh) == "vaciante":
        txt += " y saliendo"
    return v, txt