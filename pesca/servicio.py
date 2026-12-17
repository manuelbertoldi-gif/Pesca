# -*- coding: utf-8 -*-
"""Junta todo en un solo paquete listo para la interfaz.

El paquete es el mismo para los cuatro lugares; lo que cambia es la sección
"agua", que según el tipo de lugar trae marea, caudal o nivel de laguna.
"""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from . import (astronomia, clima, config, laguna, lugares, mareas, notas,
               pique, rio, util)


def _ruta_pesos(lugar):
    return os.path.join(config.DIR_PESOS, "%s.json" % lugar["id"])


def _claves_pesos(lugar):
    return [clave for clave, _ in lugares.factores(lugar)]


def leer_pesos(lugar_id=None):
    """Pesos guardados a mano para un lugar (si no hay, devuelve {})."""
    lugar = lugares.obtener(lugar_id)
    claves = set(_claves_pesos(lugar))
    try:
        with open(_ruta_pesos(lugar), "r", encoding="utf-8") as f:
            datos = json.load(f)
        return {k: float(v) for k, v in datos.items() if k in claves}
    except (IOError, OSError, ValueError, TypeError):
        return {}


def guardar_pesos(pesos, lugar_id=None):
    lugar = lugares.obtener(lugar_id)
    claves = set(_claves_pesos(lugar))
    limpios = {}
    for k, v in (pesos or {}).items():
        if k not in claves:
            continue
        try:
            limpios[k] = round(max(0.0, min(1.0, float(v))), 2)
        except (TypeError, ValueError):
            continue
    os.makedirs(config.DIR_PESOS, exist_ok=True)
    with open(_ruta_pesos(lugar), "w", encoding="utf-8") as f:
        json.dump(limpios, f, ensure_ascii=False, indent=2)
    return limpios


def pesos_ordenados(lugar, pesos=None):
    """Pesos efectivos del lugar (base + guardados), en el orden del modelo."""
    if pesos is None:
        pesos = leer_pesos(lugar["id"])
    base = dict(config.PESOS_BASE[lugar["tipo"]])
    base.update(pesos or {})
    return {clave: round(base.get(clave, 0.0), 2)
            for clave in _claves_pesos(lugar)}


def _enlaces(lugar):
    enlaces = list(lugar.get("enlaces") or [])
    mapa = lugar.get("mapa")
    if mapa and not any(e.get("url") == mapa for e in enlaces):
        enlaces.insert(0, {"titulo": "Ver el punto en Google Maps",
                           "url": mapa})
    return enlaces


def _paquete_pique(lugar, resultado, ahora, tz, pesos, disponibles):
    """Sección de pique lista para la app, para la especie de ``resultado``."""
    horas = resultado["horas"]
    detalle = {}
    limite = ahora - timedelta(hours=1)
    horas_detalle = []
    for h in horas:
        t = datetime.fromisoformat(h["t"])
        if t.tzinfo is None:
            t = t.replace(tzinfo=tz)
        if t >= limite:
            horas_detalle.append(h)
    for h in horas_detalle[:48]:
        detalle[h["t"]] = {"factores": h["factores"],
                           "etiqueta": h["etiqueta"],
                           "consejo": h["consejo"]}
    serie = [{"t": h["t"], "p": h["puntaje"]} for h in horas]

    return {
        "especie": resultado["especie"],
        "modo": resultado["modo"],
        "especies": {k: config.ESPECIES[k]["nombre"]
                     for k in disponibles},
        "ahora": _pique_ahora(horas, ahora),
        "serie": serie,
        "detalle": detalle,
        "dias": resultado["dias"],
        "ventanas": resultado["ventanas"],
        "pesos": pesos_ordenados(lugar, pesos),
        "factores": [{"clave": c, "nombre": n}
                     for c, n in lugares.factores(lugar)],
        "especie_info": _info_especie(resultado["especie"], ahora.month),
        "guia": [_info_especie(k, ahora.month) for k in disponibles],
    }


def construir(lugar_id=None, forzar=False, especie=None, pesos=None,
              variantes=False):
    """Paquete completo de un lugar. Nunca falla del todo: informa los errores.

    Con ``variantes=True`` agrega ``piques_especies`` con el pique de todas las
    especies del lugar, reutilizando el mismo clima, agua y luna.
    """
    lugar = lugares.obtener(lugar_id)
    tz = util.zona(lugar["tz"])
    ahora = datetime.now(tz)
    errores = []
    modo = lugar["tipo"]

    disponibles = lugar.get("especies") or list(config.ESPECIES)
    if especie not in disponibles:
        especie = lugar.get("especie_por_defecto") or config.ESPECIE_POR_DEFECTO
    if pesos is None:
        pesos = leer_pesos(lugar["id"])

    # --- clima y el dato del agua (fuentes distintas, en paralelo) ------
    paquete_agua = {}
    meta_agua = {}
    error_agua = None
    datos_rio = {}
    serie_rio = []
    serie_laguna = {}

    with ThreadPoolExecutor(max_workers=2) as pool:
        futuro_clima = pool.submit(clima.cargar, lugar, forzar)
        futuro_agua = None
        if modo == "marea":
            futuro_agua = pool.submit(mareas.cargar, lugar, forzar)
        elif modo == "rio":
            futuro_agua = pool.submit(rio.cargar, lugar, forzar)

        datos_clima, meta_clima = futuro_clima.result()
        if meta_clima.get("error"):
            errores.append("clima: " + str(meta_clima["error"]))

        if futuro_agua is not None:
            try:
                crudo, meta_agua = futuro_agua.result()
                if meta_agua.get("error"):
                    errores.append("%s: %s" % (modo, meta_agua["error"]))
            except Exception as e:  # noqa: BLE001
                crudo = None
                errores.append("%s: %s" % (modo, e))

    if modo == "marea":
        eventos = crudo or []
        if not eventos:
            mensaje = ("no se pudo leer la tabla de mareas de "
                       "tide-forecast.com (la fuente no respondió o cambió "
                       "el formato)")
            if not any(e.startswith("marea") for e in errores):
                errores.append("mareas: " + mensaje)
            error_agua = mensaje
        paquete_agua = {"modo": "marea", "eventos": eventos}
        seccion = _seccion_marea(lugar, eventos, meta_agua, error_agua,
                                 ahora, tz)
    elif modo == "rio":
        datos_rio = crudo or {}
        serie_rio = rio.puntos(datos_rio, tz)
        if not serie_rio:
            mensaje = ("no se pudo leer el caudal del río en el modelo GloFAS "
                       "(la fuente no respondió o cambió el formato)")
            if not any(e.startswith("rio") for e in errores):
                errores.append("río: " + mensaje)
            error_agua = mensaje
        paquete_agua = {"modo": "rio", "datos": datos_rio, "serie": serie_rio}
        seccion = _seccion_rio(lugar, datos_rio, serie_rio, meta_agua,
                               error_agua, ahora, tz)
    else:
        serie_laguna = laguna.serie(datos_clima, lugar)
        if not serie_laguna:
            mensaje = ("no hay serie de viento para calcular el nivel de la "
                       "laguna")
            errores.append("laguna: " + mensaje)
            error_agua = mensaje
        paquete_agua = {"modo": "laguna", "serie": serie_laguna}
        seccion = _seccion_laguna(lugar, serie_laguna, meta_clima,
                                  error_agua, ahora, tz)

    # --- luna ----------------------------------------------------------
    inicio = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    eventos_luna = astronomia.eventos(inicio, tz, lugar["lat"], lugar["lon"],
                                      dias=9)
    fases = {}
    periodos = {}
    for e in eventos_luna:
        fases[e["fecha"]] = e["fase"]
        periodos[e["fecha"]] = astronomia.periodos_solunares(e)

    jd = astronomia.juliano(ahora)
    fase_ahora = astronomia.fase(jd)
    proximas = []
    for p in astronomia.proximas_fases(jd, cantidad=4):
        cuando = ahora + timedelta(days=p["jd"] - jd)
        proximas.append({"tipo": p["tipo"], "t": cuando.isoformat()})

    # --- pique ---------------------------------------------------------
    resultado = pique.calcular(datos_clima, paquete_agua, fases, periodos,
                               especie=especie, pesos=pesos, tz=tz,
                               lugar=lugar)
    paquete_pique = _paquete_pique(lugar, resultado, ahora, tz, pesos,
                                   disponibles)

    # --- notas ---------------------------------------------------------
    try:
        datos_notas, meta_notas = notas.cargar(lugar, forzar)
        if meta_notas.get("error"):
            errores.append("notas: " + str(meta_notas["error"]))
    except Exception as e:  # noqa: BLE001
        datos_notas = {"notas": [], "consultas": lugar["noticias"]["consultas"]}
        errores.append("notas: " + str(e))

    # --- estado actual -------------------------------------------------
    fila_actual = clima.hora_actual(datos_clima, ahora)

    datos = {
        "lugar": lugares.publico(lugar),
        "ahora": ahora.isoformat(),
        "clima": {
            "actual": fila_actual,
            "acuerdo": datos_clima.get("acuerdo"),
            "modelos": datos_clima.get("modelos"),
            "agua_estimada": datos_clima.get("agua_estimada"),
            "elevacion_m": datos_clima.get("elevacion_m"),
            "diario": datos_clima.get("diario", []),
            "horas": clima.siguiente(datos_clima, ahora, 49),
        },
        "agua": seccion,
        "luna": {
            "actual": {k: fase_ahora[k] for k in
                       ("nombre", "iluminacion", "edad_dias", "fuerza",
                        "creciente", "angulo", "distancia_km")},
            "proximas": proximas,
            "dias": [_serializar_luna(e, periodos) for e in eventos_luna[:8]],
        },
        "pique": paquete_pique,
        "notas": datos_notas,
        "enlaces": _enlaces(lugar),
        "errores": errores,
        "generado": ahora.isoformat(),
    }

    if variantes:
        piques = {}
        for clave in disponibles:
            if clave == resultado["especie"]:
                piques[clave] = paquete_pique
                continue
            otro = pique.calcular(datos_clima, paquete_agua, fases, periodos,
                                  especie=clave, pesos=pesos, tz=tz,
                                  lugar=lugar)
            piques[clave] = _paquete_pique(lugar, otro, ahora, tz, pesos,
                                           disponibles)
        datos["piques_especies"] = piques

    return datos


# ---------------------------------------------------------------------------
# Sección del agua según el tipo de lugar
# ---------------------------------------------------------------------------

def _base_seccion(lugar):
    seccion = lugar["seccion"]
    return {
        "tipo": lugar["tipo"],
        "titulo": seccion["titulo"],
        "nav": seccion["nav"],
        "grafico": seccion["grafico"],
        "leyenda": [{"clase": c, "texto": t} for c, t in seccion["leyenda"]],
    }


def _seccion_marea(lugar, eventos, meta, error, ahora, tz):
    meta = meta or {}
    origen = meta.get("origen_datos", "oficial")
    nota = lugar["marea"]["nota"]
    if origen == "modelo":
        nota = ("La tabla oficial del puerto no respondió, así que estas "
                "mareas salen de un modelo global. La altura está referida al "
                "nivel medio del mar y los horarios pueden diferir 30-60 min "
                "de la tabla del puerto.")
    inicio = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    if eventos:
        estado = mareas.estado(eventos, ahora)
        dias = mareas.por_dia(eventos, tz, dias=7, desde=ahora)
        curva = mareas.curva(eventos, inicio, inicio + timedelta(days=2),
                             paso_min=30)
        proximos = _proximos(eventos, ahora, 6)
    else:
        estado = {"altura": None, "sentido": "sin dato", "correntada": 0,
                  "correntada_texto": "sin dato", "proxima": None,
                  "ultima": None}
        dias = {}
        curva = []
        proximos = []

    seccion = _base_seccion(lugar)
    seccion.update({
        "error": error,
        "origen": origen,
        "fuente": "tide-forecast.com · estación %s" % lugar["marea"]["estacion"],
        "nota": nota,
        "url": lugar["marea"]["url"],
        "estado": estado,
        "dias": dias,
        "curva": curva,
        "eventos_proximos": proximos,
    })
    return seccion


def _seccion_rio(lugar, datos, serie, meta, error, ahora, tz):
    meta = meta or {}
    inicio = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    estado = rio.estado(datos, serie, ahora) if serie else {
        "caudal": None, "base": None, "indice": 0, "indice_texto": "sin dato",
        "nivel": "sin dato", "nivel_texto": "sin dato", "tendencia": None,
        "tendencia_texto": "sin dato", "pico": None, "unidad": "m³/s",
    }
    seccion = _base_seccion(lugar)
    seccion.update({
        "error": error,
        "fuente": lugar.get("rio_meta", {}).get("fuente", "GloFAS"),
        "nota": lugar.get("rio_meta", {}).get("nota", ""),
        "url": lugar.get("rio_meta", {}).get("url", config.RIO_URL),
        "estado": estado,
        "base": estado.get("base"),
        "dias": rio.por_dia(datos, tz, dias=7, desde=ahora) if serie else {},
        "curva": (rio.curva(datos, serie, inicio,
                            inicio + timedelta(days=9), paso_min=180)
                  if serie else []),
        "eventos_proximos": [],
    })
    return seccion


def _seccion_laguna(lugar, serie, meta, error, ahora, tz):
    meta = meta or {}
    inicio = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    estado = laguna.estado(serie, ahora) if serie else {
        "nivel": None, "nivel_texto": "sin dato", "batido": None,
        "batido_texto": "sin dato", "viento": None, "dir": None,
        "tendencia": None, "tendencia_texto": "sin dato", "pico": None,
        "unidad": "%",
    }
    seccion = _base_seccion(lugar)
    seccion.update({
        "error": error,
        "fuente": lugar.get("laguna_meta", {}).get("fuente", "Open-Meteo"),
        "nota": lugar.get("laguna_meta", {}).get("nota", ""),
        "url": lugar.get("laguna_meta", {}).get("url", ""),
        "estado": estado,
        "dias": laguna.por_dia(serie, tz, dias=7, desde=ahora) if serie else {},
        "curva": (laguna.curva(serie, inicio, inicio + timedelta(days=2),
                               paso_min=60) if serie else []),
        "eventos_proximos": [],
    })
    meta_error = meta.get("error")
    if meta_error and not seccion["error"]:
        seccion["error"] = str(meta_error)
    return seccion


# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------

def _info_especie(clave, mes=None):
    """Ficha breve de una especie para la guía del tablero."""
    perfil = config.ESPECIES[clave]
    actividad = perfil.get("actividad", "continuo")
    viento = perfil.get("viento_opt")
    if not viento:
        viento_txt = "cualquiera"
    elif viento[0] <= 2:
        viento_txt = "calma (hasta %d km/h)" % viento[1]
    else:
        viento_txt = "%d a %d km/h" % (viento[0], viento[1])
    return {
        "clave": clave,
        "nombre": perfil["nombre"],
        "nota": perfil.get("nota", ""),
        "temporada": list(perfil.get("temporada") or ()),
        "temporada_texto": config.texto_temporada(perfil.get("temporada")),
        "temporada_estado": (config.estado_temporada(perfil, mes)
                             if mes else ""),
        "desove_texto": (config.texto_temporada(perfil.get("desove"))
                         if perfil.get("desove") else ""),
        "actividad": actividad,
        "actividad_texto": config.ACTIVIDAD_TEXTO.get(actividad,
                                                      "Todo el día"),
        "agua_texto": "%d–%d °C" % tuple(perfil["agua_opt"]),
        "turbidez_texto": config.texto_turbidez(perfil.get("turbidez")),
        "viento_texto": viento_txt,
    }


def _pique_ahora(horas, ahora):
    if not horas:
        return None
    mejor, dif = None, None
    for h in horas:
        try:
            t = datetime.fromisoformat(h["t"])
        except ValueError:
            continue
        if t.tzinfo is None:
            t = t.replace(tzinfo=ahora.tzinfo)
        d = abs((t - ahora).total_seconds())
        if dif is None or d < dif:
            mejor, dif = h, d
    if not mejor:
        return None
    return {
        "puntaje": mejor["puntaje"],
        "etiqueta": mejor["etiqueta"],
        "consejo": mejor["consejo"],
        "factores": mejor["factores"],
        "t": mejor["t"],
    }


def _proximos(eventos, ahora, n):
    salida = []
    for e in eventos:
        if e["t"] > ahora:
            salida.append({"t": e["t"].isoformat(), "tipo": e["tipo"],
                           "altura": e["altura"]})
        if len(salida) >= n:
            break
    return salida


def _serializar_luna(e, periodos):
    def hora(x):
        return x.isoformat() if x else None

    return {
        "fecha": e["fecha"],
        "salida_luna": hora(e["salida_luna"]),
        "puesta_luna": hora(e["puesta_luna"]),
        "transito": hora(e["transito_luna"]),
        "salida_sol": hora(e["salida_sol"]),
        "puesta_sol": hora(e["puesta_sol"]),
        "fase": {
            "nombre": e["fase"]["nombre"],
            "iluminacion": e["fase"]["iluminacion"],
            "edad_dias": e["fase"]["edad_dias"],
            "fuerza": e["fase"]["fuerza"],
            "creciente": e["fase"]["creciente"],
        },
        "periodos": [{
            "tipo": p["tipo"],
            "etiqueta": p["etiqueta"],
            "inicio": p["inicio"].isoformat(),
            "fin": p["fin"].isoformat(),
            "centro": p["centro"].isoformat(),
            "causa": p["causa"],
        } for p in periodos.get(e["fecha"], [])],
    }