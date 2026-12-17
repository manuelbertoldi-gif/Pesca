# -*- coding: utf-8 -*-
"""Últimas notas de pesca de cada punto y su zona.

Usa el RSS de Google Noticias, que no necesita clave ni registro y agrupa
medios locales y regionales. Se hacen varias búsquedas por lugar y se mezclan
los resultados, filtrando lo que no tiene que ver: cada lugar define sus
anclas (la zona que tiene que nombrar la nota), sus medios de pesca y las
señales de que la nota es de otro lado.
"""

import re
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from . import config, util

# Palabras propias de la pesca (se buscan con límite de palabra).
CLAVES = [
    "pesca", "pescador", "pescadores", "pesquero", "pesquera", "malecon",
    "malecones", "pique", "corvina", "corvinas", "pejerrey", "pejerreyes",
    "pejes", "peje", "sabalo", "bagre", "dorado", "tararira", "carnada",
    "anzuelo", "cana", "canas", "espigon", "variada", "espinel",
    "coto de pesca", "temporada de pesca", "guardapesca", "surubi",
    "carpa", "mojarra", "dientudo", "embarcado", "flotada",
]

# Señales de que la nota es de otro país y no tiene nada que ver.
AJENAS = [
    "baja california", "mexico", "méxico", "chile", "peru", "perú",
    "colombia", "venezuela", "ecuador", "bolivia", "paraguay", "brasil",
    "españa", "espana", "estados unidos", "florida", "costa rica",
    "nicaragua", "guatemala", "honduras", "panamá", "panama", "cuba",
]


def _sin_acentos(txt):
    return "".join(c for c in unicodedata.normalize("NFD", txt)
                   if unicodedata.category(c) != "Mn")


def _normalizar(txt):
    return _sin_acentos((txt or "").lower())


def _contiene(texto, termino):
    return re.search(r"\b%s\b" % re.escape(termino), texto) is not None


def _es_de_pesca(titulo, descripcion, medio, lugar):
    """Pide tema de pesca y referencia explícita a la zona del lugar."""
    reglas = lugar["noticias"]
    texto = _normalizar(titulo + " " + descripcion)
    ajenas = list(AJENAS) + list(reglas.get("ajenas") or [])
    if any(_contiene(texto, a) for a in ajenas):
        return False
    if not any(_contiene(texto, c) for c in CLAVES):
        return False
    if any(_contiene(texto, a) for a in reglas.get("anclas") or []):
        return True
    return _normalizar(medio) in (reglas.get("fuentes_pesca") or [])


def _limpiar_titulo(titulo, medio):
    titulo = (titulo or "").strip()
    if medio and titulo.endswith(" - " + medio):
        titulo = titulo[: -(len(medio) + 3)].strip()
    return re.sub(r"\s+", " ", titulo)


def _consultar(consulta, lugar):
    reglas = lugar["noticias"]
    base = config.NOTICIAS
    params = {
        "q": "%s %s" % (consulta, reglas.get("ventana", base["ventana"])),
        "hl": reglas.get("idioma", base["idioma"]),
        "gl": reglas.get("pais", base["pais"]),
        "ceid": "%s:%s" % (reglas.get("pais", base["pais"]),
                           reglas.get("idioma", base["idioma"])),
    }
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(params)
    xml = util.http_get(url, timeout=25)
    raiz = ET.fromstring(xml)
    canal = raiz.find("channel")
    if canal is None:
        return []

    salida = []
    for item in canal.findall("item"):
        titulo = item.findtext("title") or ""
        link = item.findtext("link") or ""
        fuente = item.find("source")
        medio = (fuente.text or "").strip() if fuente is not None else ""
        descripcion = item.findtext("description") or ""
        fecha = None
        pub = item.findtext("pubDate")
        if pub:
            try:
                fecha = parsedate_to_datetime(pub)
                if fecha.tzinfo is None:
                    fecha = fecha.replace(tzinfo=timezone.utc)
            except (TypeError, ValueError):
                fecha = None
        if not link or not titulo:
            continue
        if not _es_de_pesca(titulo, descripcion, medio, lugar):
            continue
        salida.append({
            "titulo": _limpiar_titulo(titulo, medio),
            "url": link,
            "medio": medio,
            "fecha": fecha.isoformat() if fecha else None,
            "consulta": consulta,
        })
    return salida


def cargar(lugar, forzar=False):
    """Notas del lugar, sin repetir y ordenadas por fecha."""
    consultas = list(lugar["noticias"]["consultas"])

    def productor():
        todas = []
        errores = []
        # Las consultas son independientes: en paralelo tardan lo que la más
        # lenta.
        with ThreadPoolExecutor(max_workers=min(8, len(consultas))) as pool:
            futuros = {pool.submit(_consultar, c, lugar): c for c in consultas}
            for fut in as_completed(futuros):
                consulta = futuros[fut]
                try:
                    todas.extend(fut.result())
                except Exception as e:  # noqa: BLE001 - una caída no rompe todo
                    errores.append("%s: %s" % (consulta, e))

        vistas = set()
        unicas = []
        for n in todas:
            clave = _normalizar(n["titulo"])[:90]
            if clave in vistas:
                continue
            vistas.add(clave)
            unicas.append(n)

        unicas.sort(key=lambda n: n["fecha"] or "", reverse=True)
        if not unicas and errores:
            raise util.ErrorFuente("; ".join(errores))
        return {
            "actualizado": datetime.now(util.zona(lugar["tz"])).isoformat(),
            "notas": unicas[:40],
            "consultas": consultas,
            "errores": errores,
        }

    datos, meta = util.obtener("%s-notas" % lugar["id"],
                               config.TTL["noticias"], productor, forzar)
    return datos, meta