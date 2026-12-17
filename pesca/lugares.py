# -*- coding: utf-8 -*-
"""Los puntos de pesca que cubre el sistema.

Cada lugar es un diccionario con todo lo que lo diferencia del resto:
coordenadas, huso horario, hacia dónde mira la costa, qué tipo de agua tiene
(marea, río o laguna), qué especies se pescan, qué noticias se buscan y qué
enlaces conviene mostrar.

Para sumar un punto nuevo alcanza con agregar otro diccionario acá y su id en
`ORDEN`. No hace falta tocar el resto del programa.
"""

from . import config

LUGARES = {
    # ------------------------------------------------------------------
    # 1. Río de la Plata: la marea manda
    # ------------------------------------------------------------------
    "berisso": {
        "id": "berisso",
        "nombre": "Malecones de Berisso",
        "corto": "Berisso",
        "menu": "Berisso",
        "detalle": "Río de la Plata · malecones",
        "descripcion": ("Pique, marea, correntada, luna y clima en los "
                        "malecones de Berisso, Río de la Plata."),
        "tipo": "marea",
        "rio": "Río de la Plata",
        "lat": -34.8610,
        "lon": -57.8725,
        "tz": "America/Argentina/Buenos_Aires",
        "tz_offset_h": -3,
        # La costa corre NO-SE y el río queda al NE.
        "rumbo_agua": 45.0,
        "mar": True,
        "especies": ["mixto", "pejerrey", "corvina", "bagre", "sabalo",
                     "boga", "dorado", "pati"],
        "especie_por_defecto": "mixto",
        "marea": {
            "estacion": "La Plata",
            "nota": ("Puerto La Plata, a ~8 km del malecón. La altura real "
                     "puede diferir por el viento (sudestada) y el aporte "
                     "del río."),
            "url": ("https://www.tide-forecast.com/locations/"
                    "La-Plata-Argentina/tides/latest"),
            "url_ref": ("https://www.tide-forecast.com/locations/"
                        "Buenos-Aires-Argentina/tides/latest"),
        },
        "seccion": {
            "titulo": "Mareas y correntada",
            "nav": "Mareas",
            "grafico": "Curva de marea y correntada",
            "leyenda": [["altura", "altura del agua"],
                        ["corriente", "correntada"]],
        },
        "noticias": {
            "consultas": [
                "pesca Berisso",
                "malecones Berisso",
                "pesca Río de la Plata",
                "pejerrey Berisso",
                "corvina Berisso",
                "pesca Ensenada Río de la Plata",
            ],
            "anclas": [
                "berisso", "la plata", "buenos aires", "rio de la plata",
                "argentina", "la balandra", "punta lara", "isla paulino",
                "atalaya", "magdalena", "quilmes", "avellaneda", "sarandi",
            ],
            "fuentes_pesca": ["weekend / perfil", "perfil", "revista weekend",
                              "crónica", "cronica", "el día", "eldia"],
            "ajenas": [],
        },
        "enlaces": [
            {"titulo": "Windguru — La Plata", "url": "https://www.windguru.cz/"},
            {"titulo": "Windy — Río de la Plata",
             "url": "https://www.windy.com/?-34.861,-57.873,10"},
            {"titulo": "Tabla de mareas oficial (SHN)",
             "url": ("https://www.hidro.gov.ar/oceanografia/Tmareas/"
                     "Form_Mareas.asp")},
            {"titulo": "Mareas La Plata (tide-forecast)",
             "url": ("https://www.tide-forecast.com/locations/"
                     "La-Plata-Argentina/tides/latest")},
            {"titulo": "Mareas Buenos Aires (referencia)",
             "url": ("https://www.tide-forecast.com/locations/"
                     "Buenos-Aires-Argentina/tides/latest")},
            {"titulo": "Noticias de pesca en Berisso (Google)",
             "url": ("https://news.google.com/search?q=pesca%20berisso"
                     "&hl=es-419&gl=AR&ceid=AR:es-419")},
        ],
        "windy": ("https://embed.windy.com/embed2.html?lat=-34.861&lon=-57.873"
                  "&zoom=9&overlay=wind&level=surface&menu=&message=&marker="
                  "&calendar=&pressure=&type=map&location=coordinates&detail="
                  "&detailLat=-34.861&detailLon=-57.873&metricWind=km%2Fh"
                  "&metricTemp=%C2%B0C&radarRange=-1"),
        "mapa": "https://www.google.com/maps?q=-34.8610,-57.8725&z=13",
    },

    # ------------------------------------------------------------------
    # 2. Río Uruguay: el caudal manda
    # ------------------------------------------------------------------
    "gualeguaychu": {
        "id": "gualeguaychu",
        "nombre": "El Point de Carlos",
        "corto": "El Point",
        "menu": "Gualeguaychú",
        "detalle": "Río Uruguay · frente a Gualeguaychú",
        "descripcion": ("Pique, corriente del río, luna y clima en El Point "
                        "de Carlos, Río Uruguay frente a Gualeguaychú."),
        "tipo": "rio",
        "rio": "Río Uruguay",
        "lat": -33.0340,
        "lon": -58.1407,
        "tz": "America/Argentina/Cordoba",
        "tz_offset_h": -3,
        # La costa mira al este: el canal principal del Uruguay queda de ese
        # lado.
        "rumbo_agua": 85.0,
        "mar": False,
        # En un río la temperatura del agua se estima por inercia térmica.
        "agua_tau_h": 72.0,
        "especies": ["mixto", "dorado", "surubi", "pati", "bagre", "boga",
                     "sabalo", "pejerrey", "tararira"],
        "especie_por_defecto": "mixto",
        "rio_meta": {
            "fuente": "GloFAS (Open-Meteo)",
            "nota": ("El caudal sale de un modelo hidrológico global "
                     "(GloFAS), no de un hidrómetro local. Sirve para ver si "
                     "el río viene de bajante, parejo o de crecida y cuánta "
                     "corriente baja; el número exacto puede diferir de la "
                     "regla del puerto."),
            "url": "https://flood-api.open-meteo.com/v1/flood",
            "url_ref": "https://www.open-meteo.com/en/docs/flood-api",
        },
        "seccion": {
            "titulo": "Corriente y caudal",
            "nav": "Río",
            "grafico": "Caudal del río y su mediana",
            "leyenda": [["altura", "caudal del río"],
                        ["mediana", "mediana de los últimos 30 días"]],
        },
        "noticias": {
            "consultas": [
                "pesca Gualeguaychú",
                "dorado Gualeguaychú",
                "surubí río Uruguay",
                "pesca río Uruguay",
                "pesca Concepción del Uruguay",
                "pesca Colón Entre Ríos",
            ],
            "anclas": [
                "gualeguaychu", "entre rios", "rio uruguay",
                "concepcion del uruguay", "colon entre rios", "gualeguay",
                "victoria entre rios", "federacion", "ibicuy",
                "puerto ibicuy", "nueva palmira", "fray bentos",
                "islas del ibicuy", "costa del uruguay", "delta del parana",
            ],
            "fuentes_pesca": [
                "el dia de gualeguaychu", "diario el dia", "el argentino",
                "maxima online", "uno entre rios", "ahora gualeguaychu",
                "el once", "semana", "weekend / perfil", "perfil",
                "revista weekend", "cronica", "cronica entre rios",
                "despertar entrerriano", "el debate pregon", "r2820",
                "diario el sur", "noticias de gualeguaychu",
            ],
            "ajenas": ["montevideo", "punta del este", "piriapolis",
                       "piriápolis"],
        },
        "enlaces": [
            {"titulo": "Windy — Río Uruguay",
             "url": "https://www.windy.com/?-33.034,-58.141,10"},
            {"titulo": "Windguru — Gualeguaychú",
             "url": "https://www.windguru.cz/"},
            {"titulo": "Caudal del río (Open-Meteo / GloFAS)",
             "url": ("https://flood-api.open-meteo.com/v1/flood?latitude=-33.034"
                     "&longitude=-58.141&daily=river_discharge&past_days=30"
                     "&forecast_days=14")},
            {"titulo": "Noticias de pesca en Gualeguaychú (Google)",
             "url": ("https://news.google.com/search?q=pesca%20gualeguaychu"
                     "&hl=es-419&gl=AR&ceid=AR:es-419")},
        ],
        "windy": ("https://embed.windy.com/embed2.html?lat=-33.034&lon=-58.141"
                  "&zoom=9&overlay=wind&level=surface&menu=&message=&marker="
                  "&calendar=&pressure=&type=map&location=coordinates&detail="
                  "&detailLat=-33.034&detailLon=-58.141&metricWind=km%2Fh"
                  "&metricTemp=%C2%B0C&radarRange=-1"),
        "mapa": "https://www.google.com/maps?q=-33.0340,-58.1407&z=13",
    },

    # ------------------------------------------------------------------
    # 3. Laguna Hinojo Grande: el viento manda
    # ------------------------------------------------------------------
    "hinojo": {
        "id": "hinojo",
        "nombre": "Laguna Hinojo Grande",
        "corto": "Hinojo Grande",
        "menu": "Hinojo Grande",
        "detalle": "Laguna · entre Pehuajó y Trenque Lauquen",
        "descripcion": ("Pique, viento, nivel de la laguna, luna y clima en "
                        "Hinojo Grande, entre Pehuajó y Trenque Lauquen, "
                        "Buenos Aires."),
        "tipo": "laguna",
        "rio": "Laguna Hinojo Grande",
        "lat": -35.9073,
        "lon": -62.4810,
        "tz": "America/Argentina/Buenos_Aires",
        "tz_offset_h": -3,
        # El punto de referencia (Loma Alta) está en la costa norte: el agua
        # queda al sur.
        "rumbo_agua": 180.0,
        "mar": False,
        # Laguna somera: el agua sigue al aire más rápido que en un río.
        "agua_tau_h": 48.0,
        "especies": ["mixto", "pejerrey", "tararira", "bagre", "carpa",
                     "mojarra"],
        "especie_por_defecto": "pejerrey",
        "laguna_meta": {
            "fuente": "Viento (Open-Meteo)",
            "nota": ("Una laguna no tiene tabla de mareas ni hidrómetro: el "
                     "nivel en la costa lo mueve el viento. Cuando sopla "
                     "desde el agua, el agua se arrima a la costa que pescás "
                     "y el fondo se revuelve; cuando sopla desde la tierra, "
                     "el agua se retira y queda planchada. El índice se "
                     "calcula con el viento de las últimas horas y no "
                     "reemplaza mirar la laguna."),
            "url": "https://open-meteo.com/en/docs",
        },
        "seccion": {
            "titulo": "Nivel y batido",
            "nav": "Nivel",
            "grafico": "Nivel estimado en la costa y batido del agua",
            "leyenda": [["nivel", "nivel en la costa"],
                        ["batido", "batido del agua"]],
        },
        "noticias": {
            "consultas": [
                "pesca laguna Hinojo",
                "pejerrey Trenque Lauquen",
                "pesca Pehuajó",
                "laguna Hinojo Grande",
                "pesca lagunas encadenadas",
            ],
            "anclas": [
                "hinojo", "trenque lauquen", "pehuajo", "loma alta",
                "lagunas encadenadas", "buenos aires",
            ],
            "fuentes_pesca": ["weekend / perfil", "perfil", "revista weekend",
                              "crónica", "cronica", "el día", "eldia",
                              "la razón de trenque lauquen", "la opinion",
                              "diario la opinion"],
            "ajenas": ["cordoba", "córdoba"],
        },
        "enlaces": [
            {"titulo": "Windy — Laguna Hinojo",
             "url": "https://www.windy.com/?-35.907,-62.481,10"},
            {"titulo": "Windguru — Trenque Lauquen",
             "url": "https://www.windguru.cz/"},
            {"titulo": "Noticias de pesca en Hinojo (Google)",
             "url": ("https://news.google.com/search?q=pesca%20laguna%20hinojo"
                     "&hl=es-419&gl=AR&ceid=AR:es-419")},
            {"titulo": "Ver el punto en Google Maps",
             "url": "https://www.google.com/maps?q=-35.9073,-62.4810&z=13"},
        ],
        "windy": ("https://embed.windy.com/embed2.html?lat=-35.907&lon=-62.481"
                  "&zoom=9&overlay=wind&level=surface&menu=&message=&marker="
                  "&calendar=&pressure=&type=map&location=coordinates&detail="
                  "&detailLat=-35.907&detailLon=-62.481&metricWind=km%2Fh"
                  "&metricTemp=%C2%B0C&radarRange=-1"),
        "mapa": "https://www.google.com/maps?q=-35.9073,-62.4810&z=13",
    },

    # ------------------------------------------------------------------
    # 4. Laguna Agustina: el viento manda
    # ------------------------------------------------------------------
    "agustina": {
        "id": "agustina",
        "nombre": "Laguna Agustina",
        "corto": "Agustina",
        "menu": "Agustina",
        "detalle": "Laguna · cerca de Rojas",
        "descripcion": ("Pique, viento, nivel de la laguna, luna y clima en "
                        "la laguna Agustina, cerca de Rojas, Buenos Aires."),
        "tipo": "laguna",
        "rio": "Laguna Agustina",
        # El pin que se usa es el de la laguna conocida como Mar Chiquita, a
        # unos 40 km al suroeste de Rojas.
        "lat": -34.4392,
        "lon": -61.1819,
        "tz": "America/Argentina/Buenos_Aires",
        "tz_offset_h": -3,
        # Se toma como referencia la costa norte, que es por donde se llega
        # desde Rojas: el agua queda al sur.
        "rumbo_agua": 180.0,
        "mar": False,
        "agua_tau_h": 48.0,
        "especies": ["mixto", "pejerrey", "tararira", "bagre", "carpa",
                     "mojarra"],
        "especie_por_defecto": "pejerrey",
        "laguna_meta": {
            "fuente": "Viento (Open-Meteo)",
            "nota": ("Una laguna no tiene tabla de mareas ni hidrómetro: el "
                     "nivel en la costa lo mueve el viento. Cuando sopla "
                     "desde el agua, el agua se arrima a la costa que pescás "
                     "y el fondo se revuelve; cuando sopla desde la tierra, "
                     "el agua se retira y queda planchada. El índice se "
                     "calcula con el viento de las últimas horas y no "
                     "reemplaza mirar la laguna."),
            "url": "https://open-meteo.com/en/docs",
        },
        "seccion": {
            "titulo": "Nivel y batido",
            "nav": "Nivel",
            "grafico": "Nivel estimado en la costa y batido del agua",
            "leyenda": [["nivel", "nivel en la costa"],
                        ["batido", "batido del agua"]],
        },
        "noticias": {
            "consultas": [
                "pesca laguna Agustina",
                "pesca Rojas Buenos Aires",
                "pejerrey Rojas",
                "laguna Mar Chiquita pesca",
                "pesca laguna Junín",
            ],
            "anclas": [
                "laguna agustina", "rojas", "junin", "mar chiquita",
                "buenos aires",
            ],
            "fuentes_pesca": ["weekend / perfil", "perfil", "revista weekend",
                              "crónica", "cronica", "el día", "eldia",
                              "la verdad de junin", "diario la verdad",
                              "semanario de rojas"],
            "ajenas": ["cordoba", "córdoba", "santa fe"],
        },
        "enlaces": [
            {"titulo": "Windy — Laguna Agustina",
             "url": "https://www.windy.com/?-34.439,-61.182,11"},
            {"titulo": "Windguru — Rojas",
             "url": "https://www.windguru.cz/"},
            {"titulo": "Noticias de pesca en Rojas (Google)",
             "url": ("https://news.google.com/search?q=pesca%20laguna%20agustina"
                     "&hl=es-419&gl=AR&ceid=AR:es-419")},
            {"titulo": "Ver el punto en Google Maps",
             "url": "https://www.google.com/maps?q=-34.4392,-61.1819&z=13"},
        ],
        "windy": ("https://embed.windy.com/embed2.html?lat=-34.439&lon=-61.182"
                  "&zoom=10&overlay=wind&level=surface&menu=&message=&marker="
                  "&calendar=&pressure=&type=map&location=coordinates&detail="
                  "&detailLat=-34.439&detailLon=-61.182&metricWind=km%2Fh"
                  "&metricTemp=%C2%B0C&radarRange=-1"),
        "mapa": "https://www.google.com/maps?q=-34.4392,-61.1819&z=13",
    },
}

# Orden en el menú de la app.
ORDEN = ["berisso", "gualeguaychu", "hinojo", "agustina"]

LUGAR_POR_DEFECTO = ORDEN[0]


def lista():
    """Los lugares en el orden del menú."""
    return [LUGARES[clave] for clave in ORDEN]


def obtener(lugar_id=None):
    """El lugar pedido o el primero si no se especifica."""
    clave = lugar_id or LUGAR_POR_DEFECTO
    if clave not in LUGARES:
        raise KeyError("no existe el lugar %r" % (lugar_id,))
    return LUGARES[clave]


def existe(lugar_id):
    return lugar_id in LUGARES


def publico(lugar):
    """Lo que la app necesita del lugar (sin datos internos de las fuentes)."""
    claves = ("id", "nombre", "corto", "menu", "detalle", "descripcion",
              "tipo", "rio", "lat", "lon", "tz", "mapa", "seccion", "enlaces",
              "windy")
    return {k: lugar[k] for k in claves if k in lugar}


def factores(lugar):
    return list(config.FACTORES[lugar["tipo"]])


def especies(lugar):
    """Catálogo recortado a las especies del lugar."""
    return {clave: config.ESPECIES[clave] for clave in lugar["especies"]}