# -*- coding: utf-8 -*-
"""Modelo de pique.

Es un modelo de reglas, no una caja negra: cada factor devuelve un valor entre
-1 y +1, se multiplica por su peso y el resultado se convierte en un puntaje
de 0 a 100. La interfaz muestra el aporte de cada factor, así que se puede ver
por qué el sistema dice lo que dice y corregirle el peso si la experiencia del
pescador dice otra cosa.

Los criterios salen de prácticas conocidas de pesca en el Río de la Plata, el
Río Uruguay y las lagunas bonaerenses: agua movida y viento que no ensucie el
agua juegan a favor; la calma chicha, la sudestada fuerte y las lluvias
copiosas juegan en contra; luna nueva y llena mueven más que los cuartos.

El factor que describe el movimiento del agua cambia según el lugar:

  * **marea**: la correntada del Plata (sube y baja con la marea),
  * **corriente**: el caudal del río (crecida o bajante),
  * **nivel**: el viento que arrima o retira el agua en una laguna.

El resto de los factores es común a los tres: viento y dirección, presión y
lluvia, temporada, luna, temperatura y claridad del agua, hora del día y
períodos solunares. La temporada y el horario salen del comportamiento de
cada especie (FishBase, CARU y trabajos de la cuenca); la claridad es una
estimación con el viento y la lluvia reciente, porque no hay sensor de
turbidez en ninguna laguna.
"""

from datetime import datetime, timedelta

from . import config, laguna, lugares, mareas, rio
from .util import direccion_relativa, limitar

# ---------------------------------------------------------------------------
# Curvas de cada factor
# ---------------------------------------------------------------------------

_Viento = [
    (0, -0.20), (3, 0.20), (8, 0.75), (14, 1.00), (20, 0.85),
    (26, 0.45), (32, 0.00), (38, -0.55), (45, -0.90), (60, -1.00),
]

_PresionNivel = [
    (990, -0.60), (1000, -0.30), (1008, 0.10), (1013, 0.35),
    (1018, 0.45), (1025, 0.30), (1035, 0.00),
]

_PresionTendencia = [
    (-3.0, -0.90), (-1.5, -0.60), (-0.5, -0.15), (0.2, 0.35),
    (1.0, 0.50), (2.0, 0.10), (3.0, -0.20),
]

# Cuánto suma cada momento del día según el hábito de la especie. El valor
# sale de la bibliografía de cada pez y de la práctica de pesca: los
# crepusculares se mueven en la franja de una hora después del amanecer y la
# última antes de anochecer; los nocturnos, de noche; los de fondo, también.
_HORA = {
    "crepuscular": {"alba": 0.72, "ocaso": 0.72, "noche": -0.25, "dia": -0.10},
    "nocturno": {"alba": 0.55, "ocaso": 0.55, "noche": 0.70, "dia": -0.45},
    "diurno": {"alba": 0.50, "ocaso": 0.50, "noche": -0.50, "dia": 0.25},
    "continuo": {"alba": 0.45, "ocaso": 0.45, "noche": -0.10, "dia": 0.0},
}

_Lluvia = [
    (0.0, 0.45), (0.1, 0.35), (0.5, 0.10), (1.0, -0.15),
    (2.5, -0.45), (5.0, -0.70), (10.0, -0.90), (20.0, -1.00),
]


def _interpolar(x, puntos):
    if x is None:
        return 0.0
    if x <= puntos[0][0]:
        return puntos[0][1]
    if x >= puntos[-1][0]:
        return puntos[-1][1]
    for i in range(1, len(puntos)):
        x0, y0 = puntos[i - 1]
        x1, y1 = puntos[i]
        if x <= x1:
            t = (x - x0) / (x1 - x0) if x1 != x0 else 0.0
            return y0 + t * (y1 - y0)
    return puntos[-1][1]


# ---------------------------------------------------------------------------
# Contexto
# ---------------------------------------------------------------------------

class Contexto(object):
    """Todo lo que hace falta para puntuar una hora."""

    def __init__(self, clima, agua, periodos, fases=None,
                 especie=None, pesos=None, tz=None, lugar=None):
        from .util import zona
        self.lugar = lugar or lugares.obtener()
        self.modo = self.lugar["tipo"]
        self.tz = tz or zona(self.lugar["tz"])
        self.clima = clima
        self.agua = agua or {}
        self.periodos = periodos or {}
        self.fases = fases or {}
        disponibles = self.lugar.get("especies") or ["mixto"]
        if especie not in disponibles:
            especie = self.lugar.get("especie_por_defecto", "mixto")
        self.especie = especie
        self.perfil = config.ESPECIES[self.especie]
        self.pesos = self._resolver_pesos(pesos)

        # Datos del agua según el tipo de lugar.
        self.eventos = self.agua.get("eventos") if self.modo == "marea" else None
        self.rio_datos = self.agua.get("datos") if self.modo == "rio" else None
        self.rio_serie = self.agua.get("serie") if self.modo == "rio" else None
        self.nivel = self.agua.get("serie") if self.modo == "laguna" else None

        self.sol = {}
        for d in clima.get("diario", []):
            amanecer = _parsear(d.get("amanecer"), self.tz)
            atardecer = _parsear(d.get("atardecer"), self.tz)
            self.sol[d["fecha"]] = (amanecer, atardecer)

    def _resolver_pesos(self, extra):
        # Solo cuentan los factores del tipo de lugar: una especie puede traer
        # pesos de marea, corriente y nivel, y acá se usa el que corresponde.
        claves = [clave for clave, _ in config.FACTORES[self.modo]]
        pesos = {k: config.PESOS_BASE[self.modo][k] for k in claves}
        for k, v in self.perfil.get("pesos", {}).items():
            if k in pesos:
                pesos[k] = v
        if extra:
            for k, v in extra.items():
                if k in pesos:
                    try:
                        pesos[k] = max(0.0, float(v))
                    except (TypeError, ValueError):
                        pass
        total = sum(pesos.values()) or 1.0
        return {k: v / total for k, v in pesos.items()}

    # -- factores ----------------------------------------------------------

    def f_viento(self, t, f):
        v = f.get("viento")
        if v is None:
            return 0.0, "sin dato de viento"
        # Cada especie tiene su ventana de viento: la tararira quiere calma,
        # el pejerrey y la corvina se mueven con la rompiente. Fuera de la
        # ventana el castigo crece con la distancia.
        lo, hi = self.perfil.get("viento_opt", (8.0, 20.0))
        tol = float(self.perfil.get("viento_tol", 12.0))
        if lo <= v <= hi:
            val = 1.0
        elif v < lo:
            val = limitar(1.0 - (lo - v) / max(1.0, lo) * 1.2, -0.6, 1.0)
        else:
            val = limitar(1.0 - (v - hi) / max(1.0, tol) * 1.1, -1.0, 1.0)
        return val, "viento %s (%s)" % (
            _kmh(v), _palabra_viento(val))

    def _lluvia_reciente(self, t, horas=12):
        """Milímetros caídos en las horas previas: es lo que enturbia el agua."""
        total = 0.0
        for h in self.clima.get("horas", []):
            ht = _parsear(h.get("t"), self.tz)
            if ht and t - timedelta(hours=horas) < ht <= t:
                total += h.get("lluvia") or 0.0
        return total

    def f_temporada(self, t, f):
        """Disponibilidad por época del año.

        Los meses del perfil son los de mejor pesca (no los de desove). La
        distancia se mide en meses y da la vuelta en diciembre, así que una
        temporada de verano se escribe 12, 1, 2.
        """
        meses = self.perfil.get("temporada") or ()
        if not meses:
            return 0.0, "todo el año"
        d = min(min(abs(t.month - m), 12 - abs(t.month - m)) for m in meses)
        fuerza = float(self.perfil.get("temporada_fuerza", 0.7))
        if d == 0:
            return 0.7, "temporada alta (%s)" % config.nombre_mes(t.month)
        if d == 1:
            return 0.35, "temporada media (%s)" % config.nombre_mes(t.month)
        val = limitar(0.35 - (d - 1) * 0.45, -fuerza, 0.35)
        return val, "fuera de temporada (%s)" % config.nombre_mes(t.month)

    def f_claridad(self, t, f):
        """Turbidez estimada y cuánto le gusta a la especie.

        No hay sensor de turbidez en ninguna de las cuatro lagunas: se estima
        con lo que sí hay. El viento resuspende el sedimento y la lluvia de las
        últimas horas lava la cuenca; cada tipo de agua arranca con una
        turbidez de base distinta (el Plata ya viene turbio, una laguna no).
        """
        base = {"marea": 30.0, "rio": 50.0, "laguna": 20.0}[self.modo]
        viento = f.get("viento") or 0.0
        lluvia = self._lluvia_reciente(t)
        turb = base + (100.0 - base) * (
            0.65 * min(1.0, viento / 35.0)
            + 0.35 * min(1.0, lluvia / 12.0))
        turb = limitar(turb, 0.0, 100.0)
        pref = float(self.perfil.get("turbidez", 0.5)) * 100.0
        dif = abs(turb - pref) / 100.0
        val = limitar(0.7 - dif * 1.6, -0.8, 0.7)
        if turb < 30:
            txt = "agua clara"
        elif turb < 55:
            txt = "agua algo turbia"
        elif turb < 78:
            txt = "agua turbia"
        else:
            txt = "agua chocolate"
        if dif <= 0.18:
            txt += ", le viene bien"
        elif turb < pref:
            txt += ", la preferiría más turbia"
        else:
            txt += ", la preferiría más clara"
        return val, txt

    def f_direccion(self, t, f):
        dirv = f.get("dir")
        v = f.get("viento") or 0.0
        if dirv is None:
            return 0.0, "sin dato de dirección"
        onshore = direccion_relativa(dirv, self.lugar["rumbo_agua"])
        # Con poco viento la dirección casi no influye.
        peso_v = min(1.0, v / 14.0)
        val = limitar(-onshore * 0.9 * peso_v, -1.0, 1.0)
        desde_agua, desde_costa = config.TEXTOS_DIRECCION[self.modo]
        if onshore > 0.55:
            txt = desde_agua
        elif onshore < -0.55:
            txt = desde_costa
        else:
            txt = "viento cruzado"
        if v < 6:
            txt += " (con poco viento pesa menos)"
        return val, txt

    def f_presion(self, t, f):
        p = f.get("presion")
        tend = f.get("tendencia")
        if p is None:
            return 0.0, "sin dato de presión"
        nivel = _interpolar(p, _PresionNivel)
        if tend is None:
            val = nivel
            txt = "presión %s hPa" % _num(p, 0)
        else:
            val = 0.4 * nivel + 0.6 * _interpolar(tend, _PresionTendencia)
            if tend > 1.0:
                txt = "presión subiendo rápido, frente pasando"
            elif tend > 0.2:
                txt = "presión estable o subiendo despacio"
            elif tend > -0.5:
                txt = "presión pareja"
            elif tend > -1.5:
                txt = "presión bajando"
            else:
                txt = "presión desplomándose, mal indicio"
        return limitar(val, -1, 1), txt

    def f_lluvia(self, t, f):
        mm = f.get("lluvia")
        if mm is None:
            return 0.0, "sin dato de lluvia"
        val = _interpolar(mm, _Lluvia)
        if mm < 0.05:
            txt = "sin lluvia"
        elif mm < 0.5:
            txt = "llovizna"
        elif mm < 2.5:
            txt = "lluvia débil"
        elif mm < 8:
            txt = "lluvia"
        else:
            txt = "lluvia fuerte"
        prob = f.get("prob_lluvia")
        if prob is not None and prob >= 60 and mm < 0.1:
            txt += " (aunque hay %d%% de probabilidad)" % prob
        return val, txt

    def f_luna(self, t, f):
        fase = self.clase_luna(t)
        if not fase:
            return 0.0, "sin dato de luna"
        val = limitar((fase["fuerza"] - 0.5) * 1.8, -0.85, 0.85)
        if fase["fuerza"] > 0.8:
            txt = "%s: marea lunar fuerte" % fase["nombre"].lower()
        elif fase["fuerza"] < 0.3:
            txt = "%s: poca influencia" % fase["nombre"].lower()
        else:
            txt = fase["nombre"].lower()
        return val, txt

    def f_marea(self, t, f):
        return mareas.factor_marea(self.eventos or [], t)

    def f_corriente(self, t, f):
        return rio.factor_corriente(self.rio_datos or {},
                                    self.rio_serie or [], t)

    def f_nivel(self, t, f):
        return laguna.factor_nivel(self.nivel or {}, f.get("t"), self.perfil)

    def f_agua(self, t, f):
        temp = f.get("agua")
        if temp is None:
            return 0.0, "sin dato de temperatura del agua"
        lo, hi = self.perfil["agua_opt"]
        tol = self.perfil["agua_tol"]
        if lo <= temp <= hi:
            val = 0.75
            txt = "agua a %s °C, en el rango de la especie" % _num(temp, 1)
        else:
            d = (lo - temp) if temp < lo else (temp - hi)
            val = limitar(0.75 - (d / tol) * 1.5, -0.8, 0.75)
            txt = "agua a %s °C, %s del rango ideal" % (
                _num(temp, 1), "por debajo" if temp < lo else "por encima")
        return val, txt

    def f_hora(self, t, f):
        actividad = self.perfil.get("actividad")
        if not actividad:
            actividad = ("nocturno" if self.perfil.get("nocturno")
                         else "continuo")
        valores = _HORA.get(actividad, _HORA["continuo"])
        amanecer, atardecer = self.sol.get(t.date().isoformat(), (None, None))
        if amanecer and atardecer:
            if abs((t - amanecer).total_seconds()) <= 3600:
                fase = "alba"
            elif abs((t - atardecer).total_seconds()) <= 3600:
                fase = "ocaso"
            elif (t < amanecer - timedelta(hours=1)
                  or t > atardecer + timedelta(hours=1)):
                fase = "noche"
            else:
                fase = "dia"
        else:
            fase = "noche" if (t.hour < 6 or t.hour >= 20) else "dia"
        textos = {
            "alba": "primera hora después del amanecer",
            "ocaso": "última hora antes de anochecer",
            "dia": "pleno día",
            "noche": "noche cerrada",
        }
        txt = textos[fase]
        if actividad == "nocturno" and fase == "noche":
            txt = "noche cerrada, su mejor horario"
        elif actividad == "crepuscular" and fase in ("alba", "ocaso"):
            txt += ", su mejor momento"
        elif fase == "dia" and actividad in ("crepuscular", "nocturno"):
            txt = "pleno día, poco movimiento"
        elif fase == "noche" and actividad in ("crepuscular", "diurno"):
            txt = "noche cerrada, poco movimiento"
        return valores[fase], txt

    def f_solunar(self, t, f):
        from .astronomia import fuerza_solunar
        periodos = self.periodos.get(t.date().isoformat(), [])
        if not periodos:
            return 0.0, "sin períodos solunares"
        fuerza = fuerza_solunar(t, periodos)
        val = 2.0 * fuerza - 0.2
        for p in periodos:
            if p["inicio"] <= t <= p["fin"]:
                return limitar(val, -1, 1), "%s (%s)" % (p["etiqueta"], p["causa"])
        return limitar(val, -1, 1), "fuera de período solunar"

    # -- evaluación --------------------------------------------------------

    def evaluar(self, t, f):
        factores = []
        total = 0.0
        for clave, nombre in config.FACTORES[self.modo]:
            fn = getattr(self, "f_" + clave)
            valor, texto = fn(t, f)
            valor = limitar(valor, -1.0, 1.0)
            peso = self.pesos.get(clave, 0.0)
            aporte = 50.0 * peso * valor
            total += aporte
            factores.append({
                "clave": clave,
                "nombre": nombre,
                "valor": round(valor, 3),
                "peso": round(peso, 3),
                "aporte": round(aporte, 1),
                "texto": texto,
            })
        puntaje = int(round(limitar(50.0 + total, 0, 100)))
        etiqueta, consejo = rotulo(puntaje)
        factores.sort(key=lambda x: abs(x["aporte"]), reverse=True)
        return {
            "puntaje": puntaje,
            "etiqueta": etiqueta,
            "consejo": consejo,
            "factores": factores,
        }

    def clase_luna(self, t):
        return self.fases.get(t.date().isoformat())


def _parsear(txt, tz=None):
    if not txt:
        return None
    try:
        dt = datetime.fromisoformat(txt)
    except ValueError:
        return None
    if tz is not None and dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    return dt


def _num(x, dec=0):
    if x is None:
        return "—"
    return ("%." + str(dec) + "f") % x


def _kmh(v):
    return "%d km/h" % round(v)


def _palabra_viento(val):
    if val > 0.8:
        return "ideal"
    if val > 0.5:
        return "bueno"
    if val > 0.1:
        return "aceptable"
    if val > -0.3:
        return "molesto"
    return "demasiado"


def rotulo(puntaje):
    for umbral, etiqueta, consejo in config.ESCALA:
        if puntaje >= umbral:
            return etiqueta, consejo
    return "Malo", "Mejor quedarse"


# ---------------------------------------------------------------------------
# Cálculo para todo el horizonte
# ---------------------------------------------------------------------------

def calcular(clima, agua, fases, periodos, especie=None, pesos=None, tz=None,
             lugar=None):
    """Puntaje hora por hora, resumen diario y mejores ventanas."""
    ctx = Contexto(clima, agua, periodos, fases, especie, pesos, tz, lugar)

    horas = []
    for f in clima.get("horas", []):
        t = _parsear(f.get("t"), ctx.tz)
        if not t:
            continue
        ev = ctx.evaluar(t, f)
        ev["t"] = f["t"]
        horas.append(ev)

    desde = None
    if tz is not None:
        desde = datetime.now(tz).replace(minute=0, second=0, microsecond=0
                                        ).isoformat()[:16]
    diario = _resumen_diario(horas, clima, desde=desde)
    ventanas = _ventanas(horas)
    return {
        "especie": ctx.especie,
        "modo": ctx.modo,
        "horas": horas,
        "dias": diario,
        "ventanas": ventanas,
    }


def _fin_exclusivo(t):
    """La ventana se muestra "de 11 a 15" (fin exclusivo): son cuatro horas."""
    return (datetime.fromisoformat(t) + timedelta(hours=1)).isoformat()[:16]


def _mejor_tramo(filas, largo=4):
    """Mejor ventana de `largo` horas dentro del día."""
    if not filas:
        return None
    if len(filas) <= largo:
        mejor = max(filas, key=lambda x: x["puntaje"])
        return {"inicio": filas[0]["t"], "fin": _fin_exclusivo(filas[-1]["t"]),
                "puntaje": mejor["puntaje"]}
    mejor, mejor_suma = None, -1
    for i in range(len(filas) - largo + 1):
        trozo = filas[i:i + largo]
        suma = sum(x["puntaje"] for x in trozo)
        if suma > mejor_suma:
            mejor, mejor_suma = trozo, suma
    return {"inicio": mejor[0]["t"], "fin": _fin_exclusivo(mejor[-1]["t"]),
            "puntaje": max(x["puntaje"] for x in mejor)}


def _resumen_diario(horas, clima, desde=None):
    """Resumen por día. Para el día en curso solo cuentan las horas que faltan:
    el pico de las 10 de la mañana no sirve de nada a las 4 de la tarde."""
    agrupado = {}
    for h in horas:
        fecha = h["t"][:10]
        agrupado.setdefault(fecha, []).append(h)

    salida = []
    for d in clima.get("diario", []):
        fecha = d["fecha"]
        filas = agrupado.get(fecha, [])
        if not filas:
            continue
        if desde and fecha == desde[:10]:
            restantes = [x for x in filas if x["t"] >= desde]
            if restantes:
                filas = restantes
        puntajes = [x["puntaje"] for x in filas]
        mejor = max(filas, key=lambda x: x["puntaje"])
        etiqueta, consejo = rotulo(mejor["puntaje"])
        # Promedio de las horas de luz, que es cuando se pesca
        luz = [x["puntaje"] for x in filas
               if 6 <= int(x["t"][11:13]) <= 20]
        ventana = _mejor_tramo(filas)
        salida.append({
            "fecha": fecha,
            "maximo": mejor["puntaje"],
            "promedio": int(round(sum(luz) / len(luz))) if luz else None,
            "etiqueta": etiqueta,
            "consejo": consejo,
            "mejor_hora": mejor["t"],
            "ventana": ventana,
            "lluvia_total": d.get("lluvia_total"),
            "tmax": d.get("tmax"),
            "tmin": d.get("tmin"),
            "viento_max": d.get("viento_max"),
            "amanecer": d.get("amanecer"),
            "atardecer": d.get("atardecer"),
        })
    return salida


def _ventanas(horas, umbral=64, minimo_h=2, maximo=6, largo_max=4):
    """Tramos consecutivos por encima del umbral (los mejores momentos).

    Si un tramo es muy largo se recorta a la mejor ventana de `largo_max`
    horas: "de 4 a 8" es accionable, "de 4 a 21" no.
    """
    tramos = []
    actual = []
    for h in horas:
        if h["puntaje"] >= umbral:
            actual.append(h)
        else:
            if len(actual) >= minimo_h:
                tramos.append(actual)
            actual = []
    if len(actual) >= minimo_h:
        tramos.append(actual)

    recortados = []
    for tramo in tramos:
        if len(tramo) <= largo_max + 1:
            recortados.append(tramo)
            continue
        mejor, mejor_suma = None, -1
        for i in range(len(tramo) - largo_max + 1):
            trozo = tramo[i:i + largo_max]
            suma = sum(x["puntaje"] for x in trozo)
            if suma > mejor_suma:
                mejor, mejor_suma = trozo, suma
        recortados.append(mejor)

    salida = []
    for tramo in recortados:
        mejor = max(tramo, key=lambda x: x["puntaje"])
        salida.append({
            "inicio": tramo[0]["t"],
            "fin": _fin_exclusivo(tramo[-1]["t"]),
            "horas": len(tramo),
            "puntaje": mejor["puntaje"],
            "etiqueta": mejor["etiqueta"],
            "motivo": [f["nombre"] + ": " + f["texto"]
                       for f in mejor["factores"][:3] if f["aporte"] > 0],
        })
    salida.sort(key=lambda v: v["puntaje"], reverse=True)
    return salida[:maximo]