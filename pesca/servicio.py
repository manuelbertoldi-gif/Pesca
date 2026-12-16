# -*- coding: utf-8 -*-
"""Junta todo en un solo paquete listo para la interfaz."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from . import astronomia, clima, config, mareas, notas, pique, util

ARCHIVO_PESOS = os.path.join(config.DIR_DATOS, "pesos.json")


def leer_pesos():
    try:
        with open(ARCHIVO_PESOS, "r", encoding="utf-8") as f:
            datos = json.load(f)
        return {k: float(v) for k, v in datos.items()
                if k in config.PESOS_BASE}
    except (IOError, OSError, ValueError, TypeError):
        return {}


def guardar_pesos(pesos):
    limpios = {}
    for k, v in (pesos or {}).items():
        if k not in config.PESOS_BASE:
            continue
        try:
            limpios[k] = round(max(0.0, min(1.0, float(v))), 2)
        except (TypeError, ValueError):
            continue
    os.makedirs(config.DIR_DATOS, exist_ok=True)
    with open(ARCHIVO_PESOS, "w", encoding="utf-8") as f:
        json.dump(limpios, f, ensure_ascii=False, indent=2)
    return limpios


def construir(forzar=False, especie=None, pesos=None):
    """Paquete completo de datos. Nunca falla del todo: informa los errores."""
    tz = util.zona()
    ahora = datetime.now(tz)
    errores = []

    especie = especie or config.ESPECIE_POR_DEFECTO
    if especie not in config.ESPECIES:
        especie = config.ESPECIE_POR_DEFECTO
    if pesos is None:
        pesos = leer_pesos()

    # --- clima y mareas (fuentes distintas, van en paralelo) -----------
    with ThreadPoolExecutor(max_workers=2) as pool:
        futuro_clima = pool.submit(clima.cargar, forzar)
        futuro_marea = pool.submit(mareas.cargar, tz, forzar)

        datos_clima, meta_clima = futuro_clima.result()
        if meta_clima.get("error"):
            errores.append("clima: " + str(meta_clima["error"]))

        try:
            eventos, meta_marea = futuro_marea.result()
            if meta_marea.get("error"):
                errores.append("mareas: " + str(meta_marea["error"]))
        except Exception as e:  # noqa: BLE001
            eventos = []
            errores.append("mareas: " + str(e))

    origen_marea = (meta_marea or {}).get("origen_datos", "oficial")
    nota_marea = config.MAREAS["nota"]
    if origen_marea == "modelo":
        nota_marea = ("La tabla oficial del puerto no respondió, así que estas "
                      "mareas salen de un modelo global. La altura está referida "
                      "al nivel medio del mar y los horarios pueden diferir "
                      "30-60 min de la tabla del puerto.")

    error_marea = None
    if not eventos:
        mensaje = ("no se pudo leer la tabla de mareas de tide-forecast.com "
                   "(la fuente no respondió o cambió el formato)")
        if not any(e.startswith("mareas:") for e in errores):
            errores.append("mareas: " + mensaje)
        error_marea = mensaje

    # --- luna ----------------------------------------------------------
    inicio = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    eventos_luna = astronomia.eventos(inicio, tz, config.LUGAR["lat"],
                                      config.LUGAR["lon"], dias=9)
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
    resultado = pique.calcular(datos_clima, eventos, fases, periodos,
                               especie=especie, pesos=pesos, tz=tz)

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

    # --- notas ---------------------------------------------------------
    try:
        datos_notas, meta_notas = notas.cargar(forzar)
        if meta_notas.get("error"):
            errores.append("notas: " + str(meta_notas["error"]))
    except Exception as e:  # noqa: BLE001
        datos_notas = {"notas": [], "consultas": config.NOTICIAS["consultas"]}
        errores.append("notas: " + str(e))

    # --- estado actual -------------------------------------------------
    fila_actual = clima.hora_actual(datos_clima, ahora)
    hora_pique = _pique_ahora(horas, ahora)
    estado_marea = (mareas.estado(eventos, ahora) if eventos else {
        "altura": None, "sentido": "sin dato", "correntada": 0,
        "correntada_texto": "sin dato", "proxima": None, "ultima": None})

    contexto = {
        "lugar": config.LUGAR,
        "ahora": ahora.isoformat(),
        "clima": {
            "actual": fila_actual,
            "acuerdo": datos_clima.get("acuerdo"),
            "modelos": datos_clima.get("modelos"),
            "diario": datos_clima.get("diario", []),
            "horas": clima.siguiente(datos_clima, ahora, 49),
        },
        "marea": {
            "error": error_marea,
            "origen": origen_marea,
            "estado": estado_marea,
            "estacion": config.MAREAS["estacion"],
            "nota": nota_marea,
            "url": config.MAREAS["url"],
            "dias": mareas.por_dia(eventos, tz, dias=7, desde=ahora) if eventos else {},
            "curva": (mareas.curva(eventos, inicio,
                                   inicio + timedelta(days=2), paso_min=30)
                      if eventos else []),
            "eventos_proximos": _proximos(eventos, ahora, 6),
        },
        "luna": {
            "actual": {k: fase_ahora[k] for k in
                       ("nombre", "iluminacion", "edad_dias", "fuerza",
                        "creciente", "angulo", "distancia_km")},
            "proximas": proximas,
            "dias": [_serializar_luna(e, periodos) for e in eventos_luna[:8]],
        },
        "pique": {
            "especie": especie,
            "especies": {k: v["nombre"] for k, v in config.ESPECIES.items()},
            "ahora": hora_pique,
            "serie": serie,
            "detalle": detalle,
            "dias": resultado["dias"],
            "ventanas": resultado["ventanas"],
            "pesos": _pesos_ordenados(pesos),
            "factores": [{"clave": c, "nombre": n} for c, n in config.FACTORES],
        },
        "notas": datos_notas,
        "enlaces": config.ENLACES,
        "errores": errores,
        "generado": ahora.isoformat(),
    }
    return contexto


def _pesos_ordenados(pesos):
    base = dict(config.PESOS_BASE)
    base.update(pesos or {})
    return {k: round(v, 2) for k, v in base.items()}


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