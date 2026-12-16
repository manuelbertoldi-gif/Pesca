# -*- coding: utf-8 -*-
"""Últimas notas sobre pesca en Berisso y la zona.

Usa el RSS de Google Noticias, que no necesita clave ni registro y agrupa
medios locales (El Día, 0221, Infocielo, Perfil, Weekend, etc.). Se hacen
varias búsquedas y se mezclan los resultados.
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
    "coto de pesca", "temporada de pesca", "guardapesca",
]

# La nota tiene que nombrar la zona. Ojo: "ensenada" no va como ancla porque
# se cuelan las notas de Ensenada (Baja California, México).
ANCLAS = [
    "berisso", "la plata", "buenos aires", "rio de la plata", "argentina",
    "la balandra", "punta lara", "isla paulino", "atalaya", "magdalena",
    "quilmes", "avellaneda", "sarandi",
]

# Columnas de pesca de medios argentinos: valen aunque no nombren la zona.
FUENTES_PESCA = ["weekend / perfil", "perfil", "revista weekend", "crónica",
                 "cronica", "el día", "eldia"]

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


def _es_de_pesca(titulo, descripcion, medio=""):
    """Pide tema de pesca y referencia explícita a la zona."""
    texto = _normalizar(titulo + " " + descripcion)
    if any(_contiene(texto, a) for a in AJENAS):
        return False
    if not any(_contiene(texto, c) for c in CLAVES):
        return False
    if any(_contiene(texto, a) for a in ANCLAS):
        return True
    return _normalizar(medio) in FUENTES_PESCA


def _limpiar_titulo(titulo, medio):
    titulo = (titulo or "").strip()
    if medio and titulo.endswith(" - " + medio):
        titulo = titulo[: -(len(medio) + 3)].strip()
    return re.sub(r"\s+", " ", titulo)


def _consultar(consulta):
    params = {
        "q": "%s %s" % (consulta, config.NOTICIAS.get("ventana", "")),
        "hl": config.NOTICIAS["idioma"],
        "gl": config.NOTICIAS["pais"],
        "ceid": "%s:%s" % (config.NOTICIAS["pais"], config.NOTICIAS["idioma"]),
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
        if not _es_de_pesca(titulo, descripcion, medio):
            continue
        salida.append({
            "titulo": _limpiar_titulo(titulo, medio),
            "url": link,
            "medio": medio,
            "fecha": fecha.isoformat() if fecha else None,
            "consulta": consulta,
        })
    return salida


def cargar(forzar=False):
    """Notas mezcladas, sin repetir y ordenadas por fecha."""
    def productor():
        todas = []
        errores = []
        consultas = config.NOTICIAS["consultas"]
        # Las consultas son independientes: en paralelo tardan lo que la más lenta.
        with ThreadPoolExecutor(max_workers=min(8, len(consultas))) as pool:
            futuros = {pool.submit(_consultar, c): c for c in consultas}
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
            "actualizado": datetime.now(util.zona()).isoformat(),
            "notas": unicas[:40],
            "consultas": config.NOTICIAS["consultas"],
            "errores": errores,
        }

    datos, meta = util.obtener("notas", config.TTL["noticias"], productor, forzar)
    return datos, meta