# -*- coding: utf-8 -*-
"""Nivel y batido de una laguna, estimados con el viento.

Una laguna somera no tiene tabla de mareas ni hidrómetro: el nivel en la costa
lo mueve el viento. Cuando sopla desde el lado del agua, el agua se arrima a
la costa que pescás y el fondo se revuelve; cuando sopla desde la tierra, el
agua se retira y la orilla queda planchada.

Se modela como un depósito con memoria: en cada hora se suma el «esfuerzo» del
viento —la componente que empuja hacia la costa por la velocidad al cuadrado—
y se relaja solo con una constante de tiempo de unas 6 horas. De ahí salen dos
índices:

  * **nivel** (-100 a +100 %): positivo es agua arrimada a la costa que pescás,
    negativo es agua retirada. Se normaliza para que un viento sostenido de
    25 km/h desde el agua dé alrededor de +75 %.
  * **batido** (0 a 100 %): cuánta mezcla y turbiedad hay en el agua.

Son estimaciones, no mediciones: sirven para comparar horas y días entre sí y
para ver para qué lado va el agua, no para saber la cota exacta de la laguna.
"""

import math
from datetime import datetime, timedelta

from . import util

# Constante de tiempo del nivel: cuánto tarda el agua en volver atrás.
TAU_H = 6.0
# Viento de referencia para el esfuerzo (km/h) y escala de normalización.
_VEL_REF = 25.0
_ESCALA = 6.0
# Velocidad a la que el batido por olas se considera máximo.
_VEL_BATIDO = 38.0


def _fecha(txt):
    try:
        return datetime.fromisoformat(txt)
    except (TypeError, ValueError):
        return None


def _naive(dt):
    """Las marcas del clima van en hora local sin zona: comparamos igual."""
    return dt.replace(tzinfo=None) if dt is not None and dt.tzinfo else dt


def esfuerzo(viento, direccion, rumbo_agua):
    """Empuje del viento hacia la costa, en unidades de viento² (sin signo)."""
    if viento is None or direccion is None:
        return 0.0
    onshore = util.direccion_relativa(direccion, rumbo_agua)
    return onshore * (float(viento) / _VEL_REF) ** 2


def serie(clima, lugar):
    """Índice horario de nivel y batido a partir de la serie de viento.

    Devuelve un diccionario con la misma marca de tiempo que usa el clima
    («2026-12-17T15:00»), así el modelo de pique lo consulta sin conversiones.
    """
    salida = {}
    acumulado = 0.0
    anterior = None
    rumbo = lugar["rumbo_agua"]

    for fila in clima.get("horas") or []:
        marca = fila.get("t")
        t = _fecha(marca)
        if t is None:
            continue
        if anterior is None:
            dt = 1.0
        else:
            dt = util.limitar((t - anterior).total_seconds() / 3600.0, 0.1, 6.0)
        anterior = t

        viento = fila.get("viento")
        direccion = fila.get("dir")
        empuje = esfuerzo(viento, direccion, rumbo)
        acumulado = acumulado * math.exp(-dt / TAU_H) + empuje * dt

        nivel = 100.0 * math.tanh(acumulado / _ESCALA)
        olas = 0.0
        if viento is not None:
            olas = (float(viento) / _VEL_BATIDO) ** 2
        batido = 100.0 * (0.6 * abs(acumulado) / _ESCALA + 0.4 * olas)

        salida[marca] = {
            "nivel": round(nivel),
            "batido": round(util.limitar(batido, 0, 100)),
            "viento": viento,
            "dir": direccion,
        }
    return salida


def _items(serie_datos):
    """Pares (datetime, datos) ordenados por hora."""
    salida = []
    for marca, datos in serie_datos.items():
        t = _fecha(marca)
        if t is not None:
            salida.append((t, datos))
    salida.sort(key=lambda x: x[0])
    return salida


def _cerca(items, cuando):
    if not items:
        return None
    return min(items, key=lambda x: abs((x[0] - cuando).total_seconds()))


def texto_nivel(nivel):
    if nivel is None:
        return "sin dato"
    if nivel >= 70:
        return "agua muy arrimada, orilla revuelta"
    if nivel >= 30:
        return "agua arrimada a la costa"
    if nivel > -15:
        return "nivel parejo"
    if nivel > -55:
        return "agua retirada de la costa"
    return "costa seca, agua muy baja"


def texto_batido(batido):
    if batido is None:
        return "sin dato"
    if batido < 15:
        return "agua planchada"
    if batido < 35:
        return "batido leve"
    if batido < 60:
        return "batido moderado"
    if batido < 80:
        return "batido fuerte"
    return "agua chocolate"


def estado(serie_datos, ahora):
    """Situación de la laguna ahora: nivel, batido y tendencia."""
    ahora = _naive(ahora)
    items = _items(serie_datos)
    if not items:
        return {"nivel": None, "nivel_texto": "sin dato", "batido": None,
                "batido_texto": "sin dato", "viento": None, "dir": None,
                "tendencia": None, "tendencia_texto": "sin dato",
                "pico": None, "unidad": "%"}
    ahora_item = _cerca(items, ahora)
    actual = ahora_item[1]

    luego = _cerca(items, ahora + timedelta(hours=6))
    tendencia = None
    if luego and luego[1]["nivel"] is not None:
        tendencia = luego[1]["nivel"] - actual["nivel"]

    siguiente = [(t, d) for t, d in items
                 if ahora <= t <= ahora + timedelta(hours=24)]
    pico = None
    if siguiente:
        t, d = max(siguiente, key=lambda x: x[1]["batido"] or 0)
        pico = {"t": t.isoformat(), "batido": d["batido"]}

    return {
        "nivel": actual["nivel"],
        "nivel_texto": texto_nivel(actual["nivel"]),
        "batido": actual["batido"],
        "batido_texto": texto_batido(actual["batido"]),
        "viento": actual["viento"],
        "dir": actual["dir"],
        "tendencia": tendencia,
        "tendencia_texto": _texto_tendencia(tendencia),
        "pico": pico,
        "unidad": "%",
    }


def _texto_tendencia(delta):
    if delta is None:
        return "sin dato"
    if delta > 20:
        return "subiendo rápido"
    if delta > 6:
        return "subiendo"
    if delta < -20:
        return "bajando rápido"
    if delta < -6:
        return "bajando"
    return "parejo"


def curva(serie_datos, desde, hasta, paso_min=60):
    """Serie de nivel y batido entre dos instantes."""
    desde, hasta = _naive(desde), _naive(hasta)
    items = _items(serie_datos)
    if not items:
        return []
    salida = []
    t = desde
    while t <= hasta:
        item = _cerca(items, t)
        if item is not None:
            marca, datos = item
            # Solo se interpola dentro de la ventana con datos
            if abs((marca - t).total_seconds()) <= 3600:
                salida.append({
                    "t": t.isoformat(),
                    "nivel": datos["nivel"],
                    "batido": datos["batido"],
                    "viento": datos["viento"],
                })
        t += timedelta(minutes=paso_min)
    return salida


def por_dia(serie_datos, tz, dias=7, desde=None):
    """Resumen día por día desde hoy: nivel medio, batido máximo y viento."""
    desde = _naive(desde or datetime.now(tz))
    hoy = desde.date()
    grupos = {}
    for t, datos in _items(serie_datos):
        fecha = t.date()
        if fecha < hoy:
            continue
        if (fecha - hoy).days >= dias:
            continue
        grupos.setdefault(fecha.isoformat(), []).append(datos)

    salida = {}
    for fecha, filas in grupos.items():
        niveles = [f["nivel"] for f in filas if f["nivel"] is not None]
        batidos = [f["batido"] for f in filas if f["batido"] is not None]
        con_viento = [f for f in filas if f["viento"] is not None]
        fuerte = max(con_viento, key=lambda f: f["viento"]) if con_viento else None
        salida[fecha] = {
            "nivel": round(sum(niveles) / len(niveles)) if niveles else None,
            "batido": max(batidos) if batidos else None,
            "viento_max": fuerte["viento"] if fuerte else None,
            "dir": fuerte["dir"] if fuerte else None,
            "nivel_texto": texto_nivel(
                round(sum(niveles) / len(niveles)) if niveles else None),
        }
    return salida


def factor_nivel(serie_datos, marca, perfil):
    """Aporte del nivel/batido al pique (-1..1) para una especie.

    Cada especie tiene su rango preferido (`nivel_opt`): la tararira busca
    aguas quietas y el bagre, agua alta y turbia. Fuera del rango el aporte
    baja de forma lineal hasta -0,85.
    """
    datos = serie_datos.get(marca)
    if not datos or datos.get("nivel") is None:
        return 0.0, "sin datos de nivel"

    nivel = datos["nivel"]
    batido = datos.get("batido")
    lo, hi = perfil.get("nivel_opt", (-15.0, 55.0))
    tol = float(perfil.get("nivel_tol") or 45.0)
    if lo <= nivel <= hi:
        valor = 0.7
    else:
        d = (lo - nivel) if nivel < lo else (nivel - hi)
        valor = util.limitar(0.7 - (d / tol) * 1.4, -0.85, 0.7)

    texto = "%s (%+d%%)" % (texto_nivel(nivel), int(round(nivel)))
    if batido is not None:
        texto += ", %s" % texto_batido(batido)
    return valor, texto