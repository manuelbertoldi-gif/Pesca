# -*- coding: utf-8 -*-
"""Utilidades: HTTP con reintentos, caché en disco, conversiones y formato."""

import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from . import config

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Safari/605.1.15")


class ErrorFuente(Exception):
    """Falla al consultar una fuente externa."""


def http_get(url, timeout=25, reintentos=2, cabeceras=None):
    """GET de texto con reintentos y backoff corto."""
    hdrs = {
        "User-Agent": UA,
        "Accept": "application/json, text/xml, application/xml, text/html;q=0.9,*/*;q=0.8",
        "Accept-Language": "es-AR,es;q=0.9,en;q=0.7",
        "Accept-Encoding": "identity",
    }
    if cabeceras:
        hdrs.update(cabeceras)

    ultimo = None
    for intento in range(reintentos + 1):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                datos = r.read()
                charset = r.headers.get_content_charset() or "utf-8"
                return datos.decode(charset, "replace")
        except urllib.error.HTTPError as e:
            ultimo = "HTTP %s en %s" % (e.code, url)
            if e.code in (400, 401, 403, 404):
                break
        except Exception as e:  # noqa: BLE001 - red, DNS, timeout
            ultimo = "%s: %s" % (type(e).__name__, e)
        if intento < reintentos:
            time.sleep(0.8 * (intento + 1))
    raise ErrorFuente(ultimo or ("No se pudo leer %s" % url))


# ---------------------------------------------------------------------------
# Caché
# ---------------------------------------------------------------------------

def _ruta_cache(nombre):
    return os.path.join(config.DIR_CACHE, nombre + ".json")


def leer_cache(nombre, ttl=None):
    """Devuelve el valor cacheado si sigue vigente (o siempre si ttl=None)."""
    ruta = _ruta_cache(nombre)
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            caja = json.load(f)
    except (IOError, OSError, ValueError):
        return None
    if ttl is not None and time.time() - caja.get("ts", 0) > ttl:
        return None
    return caja.get("valor")


def leer_cache_viejo(nombre):
    """Último valor conocido aunque esté vencido (para modo degradado)."""
    return leer_cache(nombre, ttl=None)


def guardar_cache(nombre, valor):
    os.makedirs(config.DIR_CACHE, exist_ok=True)
    ruta = _ruta_cache(nombre)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"ts": time.time(), "valor": valor}, f, ensure_ascii=False)
    os.replace(tmp, ruta)


def obtener(nombre, ttl, productor, forzar=False):
    """Caché con respaldo: si la fuente falla se usa el último dato bueno.

    Devuelve (valor, meta) donde meta indica origen y antigüedad.
    """
    if not forzar:
        vigente = leer_cache(nombre, ttl)
        if vigente is not None:
            return vigente, {"origen": "cache", "edad_s": 0}

    try:
        valor = productor()
        guardar_cache(nombre, valor)
        return valor, {"origen": "red", "edad_s": 0}
    except Exception as e:  # noqa: BLE001
        viejo = leer_cache_viejo(nombre)
        if viejo is not None:
            edad = time.time() - (os.path.getmtime(_ruta_cache(nombre)))
            return viejo, {"origen": "cache-vieja", "edad_s": int(edad),
                           "error": str(e)}
        raise


# ---------------------------------------------------------------------------
# Matemática y ángulos
# ---------------------------------------------------------------------------

def norm360(x):
    x = math.fmod(x, 360.0)
    return x + 360.0 if x < 0 else x


def norm180(x):
    x = norm360(x)
    return x - 360.0 if x > 180.0 else x


def a_rad(g):
    return g * math.pi / 180.0


def a_grad(r):
    return r * 180.0 / math.pi


def limitar(x, lo, hi):
    return max(lo, min(hi, x))


def interp_lineal(x, xs, ys):
    """Interpolación lineal simple sobre una serie ordenada."""
    if not xs:
        return None
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(1, len(xs)):
        if xs[i] >= x:
            x0, x1 = xs[i - 1], xs[i]
            y0, y1 = ys[i - 1], ys[i]
            if x1 == x0:
                return y0
            t = (x - x0) / (x1 - x0)
            return y0 + t * (y1 - y0)
    return ys[-1]


RUMBOS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
          "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]


def rumbo(grados):
    """Nombre del rumbo en español (O = Oeste)."""
    if grados is None:
        return "—"
    i = int((norm360(grados) / 22.5) + 0.5) % 16
    return RUMBOS[i]


def rumbo_largo(grados):
    """Como rumbo() pero con el punto cardinal completo."""
    corto = rumbo(grados)
    mapa = {"N": "norte", "S": "sur", "E": "este", "O": "oeste"}
    if corto in mapa:
        return mapa[corto]
    if len(corto) == 2:
        return mapa[corto[0]] + mapa[corto[1]]
    return mapa[corto[0]] + "-" + mapa[corto[1]] + mapa[corto[2]]


def direccion_relativa(grados, rumbo_agua):
    """+1 = viento que viene del agua (onshore), -1 = de la costa (offshore)."""
    return math.cos(a_rad(norm180(grados - rumbo_agua)))


def viento_texto(kmh):
    if kmh is None:
        return "—"
    if kmh < 2:
        return "calmo"
    if kmh < 12:
        return "brisa leve"
    if kmh < 20:
        return "brisa"
    if kmh < 29:
        return "viento moderado"
    if kmh < 39:
        return "viento fuerte"
    if kmh < 50:
        return "temporal"
    return "temporal fuerte"


def estado_mar(altura):
    if altura is None:
        return "—"
    if altura < 0.2:
        return "plano"
    if altura < 0.5:
        return "rizado"
    if altura < 0.9:
        return "oleaje leve"
    if altura < 1.4:
        return "oleaje"
    return "mar gruesa"


def fmt_hora(dt):
    return dt.strftime("%H:%M")


def fmt_fecha(dt):
    dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    meses = ["ene", "feb", "mar", "abr", "may", "jun",
             "jul", "ago", "sep", "oct", "nov", "dic"]
    return "%s %d %s" % (dias[dt.weekday()], dt.day, meses[dt.month - 1])


def url_con(base, **params):
    limpios = {k: v for k, v in params.items() if v is not None}
    sep = "&" if "?" in base else "?"
    return base + sep + urllib.parse.urlencode(limpios)

def zona(nombre=None):
    """Zona horaria pedida (o la del país), con respaldo de UTC."""
    from datetime import timezone
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(nombre or config.TZ_POR_DEFECTO)
    except Exception:  # noqa: BLE001 - sin base de datos de zonas
        return timezone.utc
