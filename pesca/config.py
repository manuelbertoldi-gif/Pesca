# -*- coding: utf-8 -*-
"""Configuración central del sistema de pronóstico de pesca.

Todo lo que suele cambiar (lugar, fuentes, pesos del modelo) vive acá.
"""

import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR_DATOS = os.path.join(RAIZ, "datos")
DIR_CACHE = os.path.join(DIR_DATOS, "cache")
DIR_WEB = os.path.join(RAIZ, "docs")

# ---------------------------------------------------------------------------
# Lugar
# ---------------------------------------------------------------------------
# El punto costero es el malecón sobre el Río de la Plata, frente a Isla
# Paulino. Sirve igual para cualquier muelle entre Punta Lara y La Balandra:
# la grilla de los modelos meteorológicos es mucho más gruesa (2-9 km), así
# que moverse un par de kilómetros no cambia el pronóstico.
LUGAR = {
    "nombre": "Malecones de Berisso",
    "corto": "Berisso",
    "lat": -34.8610,
    "lon": -57.8725,
    "tz": "America/Argentina/Buenos_Aires",
    "tz_offset_h": -3,
}

# Hacia dónde está el agua abierta desde la costa (grados, rumbo).
# La costa de Berisso corre NO-SE y el río queda al NE.
RUMBO_AGUA = 45.0

# ---------------------------------------------------------------------------
# Fuentes
# ---------------------------------------------------------------------------
CLIMA_URL = "https://api.open-meteo.com/v1/forecast"
MAR_URL = "https://marine-api.open-meteo.com/v1/marine"

# Modelos que se comparan. El primero es el principal.
MODELOS = ["ecmwf_ifs025", "gfs_seamless"]

MAREAS = {
    "estacion": "La Plata",
    "nota": "Puerto La Plata, a ~8 km del malecón. La altura real puede "
            "diferir por el viento (sudestada) y el aporte del río.",
    "url": "https://www.tide-forecast.com/locations/La-Plata-Argentina/tides/latest",
    "url_ref": "https://www.tide-forecast.com/locations/Buenos-Aires-Argentina/tides/latest",
}

NOTICIAS = {
    "consultas": [
        "pesca Berisso",
        "malecones Berisso",
        "pesca Río de la Plata",
        "pejerrey Berisso",
        "corvina Berisso",
        "pesca Ensenada Río de la Plata",
    ],
    # Ventana de recencia que se le agrega a cada búsqueda.
    "ventana": "when:180d",
    "idioma": "es-419",
    "pais": "AR",
}

ENLACES = [
    {"titulo": "Windguru — La Plata", "url": "https://www.windguru.cz/"},
    {"titulo": "Windy — Río de la Plata",
     "url": "https://www.windy.com/?-34.861,-57.873,10"},
    {"titulo": "Tabla de mareas oficial (SHN)",
     "url": "https://www.hidro.gov.ar/oceanografia/Tmareas/Form_Mareas.asp"},
    {"titulo": "Mareas La Plata (tide-forecast)", "url": MAREAS["url"]},
    {"titulo": "Mareas Buenos Aires (referencia)", "url": MAREAS["url_ref"]},
    {"titulo": "Noticias de pesca en Berisso (Google)",
     "url": "https://news.google.com/search?q=pesca%20berisso&hl=es-419&gl=AR&ceid=AR:es-419"},
]

# ---------------------------------------------------------------------------
# Ventanas de caché (segundos)
# ---------------------------------------------------------------------------
TTL = {
    "clima": 15 * 60,
    "mar": 30 * 60,
    "mareas": 6 * 3600,
    "noticias": 45 * 60,
}

# ---------------------------------------------------------------------------
# Modelo de pique
# ---------------------------------------------------------------------------
# Cada factor devuelve un puntaje entre -1 y +1. El total es:
#   pique = 50 + 50 * suma(peso_i * factor_i)
# Los pesos se normalizan solos, así que no hace falta que sumen 1.
FACTORES = [
    ("viento", "Fuerza del viento"),
    ("direccion", "Dirección del viento"),
    ("presion", "Presión y su tendencia"),
    ("lluvia", "Lluvia"),
    ("luna", "Fase lunar"),
    ("marea", "Marea y correntada"),
    ("agua", "Temperatura del agua"),
    ("hora", "Hora del día"),
    ("solunar", "Períodos solunares"),
]

PESOS_BASE = {
    "viento": 0.20,
    "direccion": 0.12,
    "presion": 0.12,
    "lluvia": 0.09,
    "luna": 0.13,
    "marea": 0.17,
    "agua": 0.10,
    "hora": 0.04,
    "solunar": 0.03,
}

# Cada especie ajusta pesos y rangos. "agua_opt" es la temperatura del agua
# (°C) donde la especie está más activa; "agua_tol" cuánto se banca de desvío.
ESPECIES = {
    "mixto": {
        "nombre": "Mixto (lo que haya)",
        "agua_opt": (17.0, 23.0),
        "agua_tol": 7.0,
        "pesos": {},
    },
    "pejerrey": {
        "nombre": "Pejerrey",
        "agua_opt": (13.0, 19.0),
        "agua_tol": 5.0,
        # Le gusta el agua clara: el viento del SO ayuda, la sudestada arruina.
        "pesos": {"direccion": 0.16, "agua": 0.14, "lluvia": 0.11, "viento": 0.22},
    },
    "corvina": {
        "nombre": "Corvina",
        "agua_opt": (18.0, 24.0),
        "agua_tol": 6.0,
        # Tolera agua turbia y se mueve con la correntada.
        "pesos": {"direccion": 0.07, "marea": 0.22, "viento": 0.16},
    },
    "bagre": {
        "nombre": "Bagre",
        "agua_opt": (20.0, 26.0),
        "agua_tol": 6.0,
        "nocturno": True,
        # Nocturno, aguanta turbiedad, la lluvia leve lo activa.
        "pesos": {"hora": 0.12, "lluvia": 0.06, "luna": 0.09, "direccion": 0.08},
    },
    "sabalo": {
        "nombre": "Sábalo",
        "agua_opt": (19.0, 25.0),
        "agua_tol": 7.0,
        # Pez de cardumen: depende de la correntada.
        "pesos": {"marea": 0.24, "viento": 0.14, "luna": 0.10},
    },
    "boga": {
        "nombre": "Boga",
        "agua_opt": (20.0, 26.0),
        "agua_tol": 6.0,
        # Anda en cardumen al pie del malecón cuando la corriente arrastra
        # comida; con el agua parada se arrima pero come con desconfianza.
        "pesos": {"marea": 0.21, "agua": 0.14, "direccion": 0.10, "hora": 0.06},
    },
    "dorado": {
        "nombre": "Dorado",
        "agua_opt": (21.0, 27.0),
        "agua_tol": 6.0,
        # Depredador: el agua turbia y la correntada no lo complican, al
        # contrario, le esconden la presa.
        "pesos": {"marea": 0.22, "viento": 0.16, "agua": 0.14, "lluvia": 0.06},
    },
    "pati": {
        "nombre": "Patí",
        "agua_opt": (20.0, 26.0),
        "agua_tol": 6.0,
        "nocturno": True,
        # De fondo y nocturno, como el bagre: la correntada le trae comida.
        "pesos": {"hora": 0.12, "luna": 0.10, "marea": 0.21, "direccion": 0.08},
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