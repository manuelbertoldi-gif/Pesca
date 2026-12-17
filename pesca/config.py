# -*- coding: utf-8 -*-
"""Configuración global del sistema de pronóstico de pesca.

Acá vive lo que comparten los cuatro puntos de pesca: las fuentes de datos, el
catálogo de especies y los pesos del modelo. Cada lugar (coordenadas, tipo de
agua, noticias y enlaces) está en `pesca/lugares.py`.
"""

import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR_DATOS = os.path.join(RAIZ, "datos")
DIR_CACHE = os.path.join(DIR_DATOS, "cache")
DIR_PESOS = os.path.join(DIR_DATOS, "pesos")
DIR_WEB = os.path.join(RAIZ, "docs")
DIR_DATOS_WEB = os.path.join(DIR_WEB, "datos")

TZ_POR_DEFECTO = "America/Argentina/Buenos_Aires"

# ---------------------------------------------------------------------------
# Fuentes
# ---------------------------------------------------------------------------
CLIMA_URL = "https://api.open-meteo.com/v1/forecast"
MAR_URL = "https://marine-api.open-meteo.com/v1/marine"
RIO_URL = "https://flood-api.open-meteo.com/v1/flood"
RIO_VARIABLES = ("river_discharge,river_discharge_median,"
                 "river_discharge_max,river_discharge_min")

# Modelos que se comparan. El primero es el principal.
MODELOS = ["ecmwf_ifs025", "gfs_seamless"]

# Ventanas de caché (segundos)
TTL = {
    "clima": 15 * 60,
    "mar": 30 * 60,
    "mareas": 6 * 3600,
    "rio": 60 * 60,
    "noticias": 45 * 60,
}

# Búsqueda de noticias: común a todos los lugares (cada uno define las
# consultas y las anclas de su zona en `pesca/lugares.py`).
NOTICIAS = {
    "ventana": "when:180d",
    "idioma": "es-419",
    "pais": "AR",
}

# ---------------------------------------------------------------------------
# Modelo de pique
# ---------------------------------------------------------------------------
# Cada factor devuelve un puntaje entre -1 y +1. El total es:
#   pique = 50 + 50 * suma(peso_i * factor_i)
# Los pesos se normalizan solos, así que no hace falta que sumen 1.
#
# El sistema tiene tres tipos de agua y cada uno reemplaza el factor que
# describe cómo se mueve el agua:
#   * marea  → el movimiento lo pone la marea (Río de la Plata),
#   * río    → lo pone el caudal (Río Uruguay),
#   * laguna → lo pone el viento (lagunas del oeste y del norte bonaerense).
FACTORES = {
    "marea": [
        ("viento", "Fuerza del viento"),
        ("direccion", "Dirección del viento"),
        ("presion", "Presión y su tendencia"),
        ("lluvia", "Lluvia"),
        ("temporada", "Temporada"),
        ("luna", "Fase lunar"),
        ("marea", "Marea y correntada"),
        ("agua", "Temperatura del agua"),
        ("claridad", "Claridad del agua"),
        ("hora", "Hora del día"),
        ("solunar", "Períodos solunares"),
    ],
    "rio": [
        ("viento", "Fuerza del viento"),
        ("direccion", "Dirección del viento"),
        ("presion", "Presión y su tendencia"),
        ("lluvia", "Lluvia"),
        ("temporada", "Temporada"),
        ("luna", "Fase lunar"),
        ("corriente", "Corriente del río"),
        ("agua", "Temperatura del agua"),
        ("claridad", "Claridad del agua"),
        ("hora", "Hora del día"),
        ("solunar", "Períodos solunares"),
    ],
    "laguna": [
        ("viento", "Fuerza del viento"),
        ("direccion", "Dirección del viento"),
        ("presion", "Presión y su tendencia"),
        ("lluvia", "Lluvia"),
        ("temporada", "Temporada"),
        ("luna", "Fase lunar"),
        ("nivel", "Nivel y batido del agua"),
        ("agua", "Temperatura del agua"),
        ("claridad", "Claridad del agua"),
        ("hora", "Hora del día"),
        ("solunar", "Períodos solunares"),
    ],
}

MODOS = tuple(FACTORES)
MODO_POR_DEFECTO = "marea"

PESOS_BASE = {
    "marea": {
        "viento": 0.17,
        "direccion": 0.11,
        "presion": 0.10,
        "lluvia": 0.08,
        "temporada": 0.09,
        "luna": 0.08,
        "marea": 0.16,
        "agua": 0.10,
        "claridad": 0.04,
        "hora": 0.05,
        "solunar": 0.02,
    },
    "rio": {
        "viento": 0.15,
        "direccion": 0.10,
        "presion": 0.09,
        "lluvia": 0.08,
        "temporada": 0.11,
        "luna": 0.07,
        "corriente": 0.17,
        "agua": 0.10,
        "claridad": 0.06,
        "hora": 0.05,
        "solunar": 0.02,
    },
    "laguna": {
        "viento": 0.17,
        "direccion": 0.09,
        "presion": 0.08,
        "lluvia": 0.07,
        "temporada": 0.11,
        "luna": 0.07,
        "nivel": 0.19,
        "agua": 0.10,
        "claridad": 0.06,
        "hora": 0.05,
        "solunar": 0.01,
    },
}

# Cómo se nombra el viento según de dónde sople. La costa de cada lugar mira
# hacia el agua: `rumbo_agua` está en `pesca/lugares.py`.
TEXTOS_DIRECCION = {
    "marea": ("viento del sector del río: ensucia y levanta oleaje",
              "viento de la costa: agua más limpia y planchada"),
    "rio": ("viento del lado del río: ensucia la orilla",
            "viento de la barranca: agua más limpia"),
    "laguna": ("viento del lado del agua: olas y agua turbia en la costa",
               "viento de la costa: agua planchada"),
}

# Cada especie ajusta pesos y rangos. "agua_opt" es la temperatura del agua
# (°C) donde la especie está más activa; "agua_tol" cuánto se banca de desvío.
# "nivel_opt" (solo lagunas) es el rango de nivel/batido que prefiere, en %:
# positivo = agua arrimada a la costa que pescás, negativo = agua retirada.
# Los perfiles salen de FishBase, Wikipedia, la CARU y trabajos de la cuenca
# del Plata. Donde la fuente no da un número se usa el rango general de la
# cuenca y se aclara en el comentario: es preferible un supuesto explícito a
# un dato inventado. "temporada" son los meses de mejor pesca (no los de
# desove) y "temporada_fuerza" cuánto castiga el resto del año.
ESPECIES = {
    "mixto": {
        "nombre": "Mixto (lo que haya)",
        "agua_opt": (17.0, 23.0),
        "agua_tol": 7.0,
        "nivel_opt": (-15.0, 55.0),
        "temporada": (),
        "desove": (),
        "actividad": "continuo",
        "turbidez": 0.5,
        "viento_opt": (8.0, 20.0),
        "viento_tol": 12.0,
        "nota": "Mezcla los perfiles: no penaliza por especie y sirve cuando "
                "vas a ver qué sale.",
        "pesos": {},
    },
    "pejerrey": {
        "nombre": "Pejerrey",
        # FishBase da 11–24 °C; en lagunas pampeanas deja de comer bajo 8 y
        # se estresa arriba de 26. El rango fino es 12–22.
        "agua_opt": (12.0, 22.0),
        "agua_tol": 5.0,
        "nivel_opt": (-10.0, 45.0),
        "temporada": (4, 5, 6, 7, 8, 9),
        "temporada_fuerza": 0.55,
        "desove": (9, 10),
        "actividad": "crepuscular",
        # Agua verde, algo turbia; la chocolate le saca visibilidad.
        "turbidez": 0.4,
        "viento_opt": (8.0, 25.0),
        "viento_tol": 14.0,
        "nota": "De agua fría: activo entre 12 y 22 °C, se apaga abajo de 8 "
                "y arriba de 26. Cardúmenes al amanecer y al atardecer. "
                "Mejor otoño e invierno, con pico en septiembre.",
        "pesos": {"viento": 0.20, "direccion": 0.14, "agua": 0.16,
                  "claridad": 0.12, "temporada": 0.14, "luna": 0.04,
                  "hora": 0.08},
    },
    "corvina": {
        "nombre": "Corvina",
        # FishBase no publica rango térmico; 18–24 es la ventana inferida de
        # su desove de noviembre a marzo en el Plata.
        "agua_opt": (18.0, 24.0),
        "agua_tol": 6.0,
        "nivel_opt": (0.0, 65.0),
        "temporada": (11, 12, 1, 2, 3),
        "temporada_fuerza": 0.75,
        "desove": (11, 12, 1, 2, 3),
        "actividad": "crepuscular",
        "turbidez": 0.7,
        "viento_opt": (10.0, 28.0),
        "viento_tol": 14.0,
        "nota": "Entra al estuario a desovar de noviembre a marzo y se mueve "
                "en cardúmenes de fondo. Tolera agua turbia y salinidad "
                "variable; de noche se arrima a la costa.",
        "pesos": {"marea": 0.20, "corriente": 0.20, "agua": 0.12,
                  "temporada": 0.16, "claridad": 0.06, "luna": 0.04,
                  "hora": 0.08},
    },
    "bagre": {
        "nombre": "Bagre",
        "agua_opt": (20.0, 26.0),
        "agua_tol": 6.0,
        "nivel_opt": (10.0, 80.0),
        "temporada": (10, 11, 12, 1, 2, 3),
        "temporada_fuerza": 0.55,
        "desove": (),
        "actividad": "nocturno",
        "turbidez": 0.75,
        "viento_opt": (4.0, 18.0),
        "viento_tol": 12.0,
        "nota": "De fondo y nocturno: la lluvia leve y el agua arrimada lo "
                "activan. Aguanta turbiedad y no depende de la correntada.",
        "pesos": {"hora": 0.14, "lluvia": 0.08, "claridad": 0.08,
                  "nivel": 0.16, "corriente": 0.14, "luna": 0.04,
                  "temporada": 0.10},
    },
    "sabalo": {
        "nombre": "Sábalo",
        # Sin cifra térmica publicada: se usa el rango general de la cuenca.
        "agua_opt": (19.0, 25.0),
        "agua_tol": 7.0,
        "nivel_opt": (0.0, 60.0),
        # Picos de captura documentados en abril y octubre en el bajo Uruguay.
        "temporada": (4, 10),
        "temporada_fuerza": 0.55,
        "desove": (10, 11, 12, 1),
        "actividad": "diurno",
        "turbidez": 0.65,
        "viento_opt": (8.0, 22.0),
        "viento_tol": 14.0,
        "nota": "Migrador de cardumen: la corrida se dispara con la "
                "temperatura y el caudal. Picos en abril y octubre; en el "
                "Plata y el Uruguay se mueve con la crecida.",
        "pesos": {"corriente": 0.22, "marea": 0.20, "temporada": 0.14,
                  "claridad": 0.06, "hora": 0.06, "luna": 0.05},
    },
    "boga": {
        "nombre": "Boga",
        "agua_opt": (20.0, 26.0),
        "agua_tol": 6.0,
        "nivel_opt": (0.0, 60.0),
        "temporada": (10, 11, 12, 1, 2, 3),
        "temporada_fuerza": 0.55,
        "desove": (10, 11, 12, 1),
        "actividad": "crepuscular",
        "turbidez": 0.65,
        "viento_opt": (8.0, 22.0),
        "viento_tol": 14.0,
        "nota": "Omnívora y migradora: anda en cardumen al pie del malecón "
                "cuando la corriente arrastra comida. Prefiere aguas "
                "profundas y con vegetación.",
        "pesos": {"corriente": 0.20, "marea": 0.18, "temporada": 0.14,
                  "claridad": 0.06, "agua": 0.12},
    },
    "dorado": {
        "nombre": "Dorado",
        # 18–26 °C medidos en el río; las fichas de acuario (22–28) son de
        # supervivencia, no de actividad.
        "agua_opt": (18.0, 26.0),
        "agua_tol": 5.0,
        "nivel_opt": (0.0, 65.0),
        # Marzo a julio es la mejor época; enero repunta después de la veda.
        "temporada": (1, 3, 4, 5, 6, 7),
        "temporada_fuerza": 0.65,
        "desove": (10, 11),
        "actividad": "diurno",
        "turbidez": 0.65,
        "viento_opt": (8.0, 24.0),
        "viento_tol": 14.0,
        "nota": "Depredador de corriente: tolera turbiedad y caza apostado. "
                "Mejor de marzo a julio; repunta en enero. Veda de "
                "septiembre a diciembre.",
        "pesos": {"corriente": 0.22, "marea": 0.20, "temporada": 0.16,
                  "claridad": 0.08, "viento": 0.14, "agua": 0.12},
    },
    "pati": {
        "nombre": "Patí",
        # Sin dato térmico propio: rango general de la cuenca.
        "agua_opt": (20.0, 26.0),
        "agua_tol": 6.0,
        "nivel_opt": (10.0, 75.0),
        "temporada": (11, 12, 1, 2, 3),
        "temporada_fuerza": 0.6,
        "desove": (),
        "actividad": "nocturno",
        "turbidez": 0.75,
        "viento_opt": (4.0, 18.0),
        "viento_tol": 12.0,
        "nota": "De fondo, nocturno y de aguas turbias y profundas con "
                "corriente moderada.",
        "pesos": {"hora": 0.14, "corriente": 0.18, "marea": 0.16,
                  "claridad": 0.08, "nivel": 0.14, "luna": 0.04},
    },
    "surubi": {
        "nombre": "Surubí",
        # 21–29,5 °C medidos en el medio Uruguay.
        "agua_opt": (21.0, 29.0),
        "agua_tol": 5.0,
        "nivel_opt": (0.0, 70.0),
        "temporada": (11, 12, 1, 2, 3),
        "temporada_fuerza": 0.75,
        "desove": (12, 1, 2, 3),
        "actividad": "nocturno",
        "turbidez": 0.85,
        "viento_opt": (4.0, 18.0),
        "viento_tol": 12.0,
        "nota": "De canal y fondo: asciende con el caudal creciente en "
                "primavera y desova en verano. Crepuscular y nocturno; la "
                "turbiedad no lo molesta.",
        "pesos": {"corriente": 0.22, "temporada": 0.16, "claridad": 0.10,
                  "agua": 0.12, "hora": 0.10, "luna": 0.04},
    },
    "tararira": {
        "nombre": "Tararira",
        # Con menos de 15 °C se entierra y casi no come.
        "agua_opt": (20.0, 26.0),
        "agua_tol": 5.0,
        "nivel_opt": (-40.0, 20.0),
        # Bimodal: sale del sopor en octubre-noviembre y engorda en otoño.
        "temporada": (3, 4, 10, 11),
        "temporada_fuerza": 0.75,
        "desove": (10, 11, 12),
        "actividad": "nocturno",
        "turbidez": 0.65,
        "viento_opt": (0.0, 10.0),
        "viento_tol": 10.0,
        "nota": "Emboscadora de aguas quietas y vegetadas: bajo 15 °C se "
                "entierra. Nocturna, con picos en octubre-noviembre y "
                "marzo-abril.",
        "pesos": {"nivel": 0.24, "hora": 0.16, "viento": 0.18,
                  "claridad": 0.06, "temporada": 0.16, "luna": 0.06},
    },
    "carpa": {
        "nombre": "Carpa",
        "agua_opt": (20.0, 27.0),
        "agua_tol": 7.0,
        "nivel_opt": (15.0, 85.0),
        "temporada": (10, 11, 12, 1, 2, 3, 4),
        "temporada_fuerza": 0.45,
        "desove": (10, 11, 12, 1),
        "actividad": "crepuscular",
        "turbidez": 0.75,
        "viento_opt": (0.0, 12.0),
        "viento_tol": 10.0,
        "nota": "De fondo y tolerante: come en el barro y aguanta agua "
                "turbia. Crepuscular; se arrima a la costa con el agua alta.",
        "pesos": {"nivel": 0.20, "agua": 0.14, "hora": 0.10,
                  "claridad": 0.08, "temporada": 0.10, "viento": 0.10},
    },
    "mojarra": {
        "nombre": "Mojarra",
        "agua_opt": (20.0, 25.0),
        "agua_tol": 5.0,
        "nivel_opt": (0.0, 60.0),
        "temporada": (10, 11, 12, 1, 2, 3),
        "temporada_fuerza": 0.4,
        "desove": (),
        "actividad": "diurno",
        "turbidez": 0.3,
        "viento_opt": (0.0, 15.0),
        "viento_tol": 12.0,
        "nota": "Cardumen chico de aguas calmas: diurna y crepuscular. "
                "Cuerpo chico, poco sensible a la presión.",
        "pesos": {"hora": 0.10, "agua": 0.14, "claridad": 0.08,
                  "temporada": 0.10, "viento": 0.08},
    },
}

ESPECIE_POR_DEFECTO = "mixto"

# Umbrales de la escala final
ESCALA = [
    (78, "Muy bueno", "Andá seguro"),
    (64, "Bueno", "Vale la pena"),
    (50, "Regular", "Probá un rato"),
    (36, "Flojo", "Cuesta"),
    (0, "Malo", "Mejor quedarse"),
]
# ---------------------------------------------------------------------------
# Cómo se cuenta cada especie
# ---------------------------------------------------------------------------
# Los meses son los de mejor pesca en Argentina (hemisferio sur), no los de
# desove: hay especies que se pescan mejor antes o después de la puesta.
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre")

ACTIVIDAD_TEXTO = {
    "crepuscular": "Amanecer y atardecer",
    "nocturno": "Noche y madrugada",
    "diurno": "Día",
    "continuo": "Todo el día",
}


def nombre_mes(n):
    """Nombre del mes (1 a 12) para los textos del tablero."""
    return MESES[(int(n) - 1) % 12]


def texto_temporada(meses):
    """'abril a septiembre', 'diciembre a febrero' o 'todo el año'.

    Comprime los meses consecutivos y entiende el verano a caballo de fin de
    año, que es como se lee una temporada de pesca.
    """
    if not meses:
        return "todo el año"
    ms = sorted(set(int(m) for m in meses))
    tramos = []
    for m in ms:
        if tramos and m == tramos[-1][-1] + 1:
            tramos[-1].append(m)
        else:
            tramos.append([m])
    if len(tramos) > 1 and tramos[0][0] == 1 and tramos[-1][-1] == 12:
        tramos[0] = tramos[-1] + tramos[0]
        tramos.pop()

    partes = []
    for tramo in tramos:
        if len(tramo) == 1:
            partes.append(nombre_mes(tramo[0]))
        elif len(tramo) == 2:
            partes.append("%s–%s" % (nombre_mes(tramo[0]),
                                     nombre_mes(tramo[1])))
        else:
            partes.append("%s a %s" % (nombre_mes(tramo[0]),
                                       nombre_mes(tramo[-1])))
    if len(partes) == 1:
        return partes[0]
    return ", ".join(partes[:-1]) + " y " + partes[-1]


def estado_temporada(perfil, mes):
    """Alta, Media, Baja o Todo el año, para la ficha del veredicto."""
    meses = perfil.get("temporada") or ()
    if not meses:
        return "Todo el año"
    d = min(min(abs(mes - m), 12 - abs(mes - m)) for m in meses)
    if d == 0:
        return "Alta"
    if d == 1:
        return "Media"
    return "Baja"


def texto_turbidez(pref):
    """Cómo se lee la preferencia de agua de una especie."""
    if pref is None:
        return "cualquier agua"
    if pref <= 0.32:
        return "agua clara"
    if pref <= 0.48:
        return "clara a algo turbia"
    if pref <= 0.6:
        return "se adapta"
    if pref <= 0.8:
        return "agua turbia"
    return "bien turbia"
