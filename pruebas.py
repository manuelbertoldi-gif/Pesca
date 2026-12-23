#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas de sanidad. Se corren con: python3 pruebas.py

No necesitan internet: usan datos sintéticos y, para el modo publicado,
los archivos que dejó la última ejecución de herramientas/construir_datos.py.
"""

import json
import os
import re
import struct
import sys
from datetime import datetime, timedelta

from pesca import (astronomia, config, laguna, lugares, mareas, notas, pique,
                   rio, util)

fallas = []


def chequear(nombre, condicion, detalle=""):
    if condicion:
        print("  ok   %s" % nombre)
    else:
        print("  FALLA %s %s" % (nombre, detalle))
        fallas.append(nombre)


def casi(a, b, tolerancia, nombre):
    ok = a is not None and abs(a - b) <= tolerancia
    chequear(nombre, ok, "(%.4f vs %.4f)" % (a or 0, b))


# ---------------------------------------------------------------------------
# Los cuatro lugares
# ---------------------------------------------------------------------------

def prueba_lugares():
    print("Lugares: los cuatro puntos y sus metadatos")
    chequear("hay cuatro lugares", len(lugares.ORDEN) == 4,
             str(lugares.ORDEN))
    chequear("el orden coincide con el diccionario",
             set(lugares.ORDEN) == set(lugares.LUGARES))
    chequear("ids esperados",
             lugares.ORDEN == ["berisso", "gualeguaychu", "hinojo",
                               "agustina"])

    claves = ("id", "nombre", "corto", "menu", "detalle", "descripcion",
              "tipo", "rio", "lat", "lon", "tz", "mapa", "seccion",
              "noticias", "enlaces", "windy")
    for lid in lugares.ORDEN:
        lugar = lugares.obtener(lid)
        print("  -- %s" % lid)
        chequear("%s: id coherente" % lid, lugar["id"] == lid)
        for clave in claves:
            chequear("%s: tiene %s" % (lid, clave), clave in lugar)
        chequear("%s: tipo válido" % lid, lugar["tipo"] in config.MODOS,
                 lugar["tipo"])
        chequear("%s: coordenadas en Argentina" % lid,
                 -40 < lugar["lat"] < -22 and -74 < lugar["lon"] < -52,
                 "%s,%s" % (lugar["lat"], lugar["lon"]))
        tz = util.zona(lugar["tz"])
        chequear("%s: zona horaria -03" % lid,
                 tz.utcoffset(datetime(2026, 1, 15)) == timedelta(hours=-3),
                 lugar["tz"])
        chequear("%s: sección completa" % lid,
                 all(k in lugar["seccion"] for k in
                     ("titulo", "nav", "grafico", "leyenda")))

        especies = lugar["especies"]
        chequear("%s: tiene especies" % lid, len(especies) >= 2)
        chequear("%s: la especie por defecto existe" % lid,
                 lugar["especie_por_defecto"] in especies,
                 lugar["especie_por_defecto"])
        chequear("%s: todas las especies del catálogo" % lid,
                 all(e in config.ESPECIES for e in especies))

        factores = [c for c, _ in lugares.factores(lugar)]
        chequear("%s: factores del modo" % lid,
                 factores == [c for c, _ in config.FACTORES[lugar["tipo"]]])
        chequear("%s: pesos base para todos los factores" % lid,
                 set(config.PESOS_BASE[lugar["tipo"]]) == set(factores))

        if lugar["tipo"] == "marea":
            chequear("%s: datos de la estación" % lid,
                     bool(lugar["marea"].get("estacion"))
                     and bool(lugar["marea"].get("url")))
        elif lugar["tipo"] == "rio":
            chequear("%s: metadatos del caudal" % lid,
                     bool(lugar.get("rio_meta")))
            chequear("%s: tiene inercia térmica" % lid,
                     lugar.get("agua_tau_h", 0) > 0)
        else:
            chequear("%s: metadatos de la laguna" % lid,
                     bool(lugar.get("laguna_meta")))
            chequear("%s: tiene inercia térmica" % lid,
                     lugar.get("agua_tau_h", 0) > 0)
        chequear("%s: rumbo del agua definido" % lid,
                 0 <= lugar["rumbo_agua"] <= 360)

    publico = lugares.publico(lugares.obtener("hinojo"))
    chequear("lo público no filtra reglas de noticias", "noticias" not in publico)
    chequear("lo público trae el mapa de viento", "windy" in publico)
    chequear("lo público trae la sección", "seccion" in publico)

    chequear("un lugar inexistente no se inventa",
             not lugares.existe("mar-del-plata"))
    try:
        lugares.obtener("mar-del-plata")
        chequear("obtener uno inexistente falla", False)
    except KeyError:
        chequear("obtener uno inexistente falla", True)


# ---------------------------------------------------------------------------
# Configuración del modelo
# ---------------------------------------------------------------------------

def prueba_config():
    print("Modelo: factores y pesos por tipo de agua")
    for modo in config.MODOS:
        factores = config.FACTORES[modo]
        claves = [c for c, _ in factores]
        print("  -- %s" % modo)
        chequear("%s: once factores" % modo, len(factores) == 11)
        chequear("%s: sin claves repetidas" % modo,
                 len(set(claves)) == len(claves))
        chequear("%s: factores con nombre" % modo,
                 all(n.strip() for _, n in factores))
        pesos = config.PESOS_BASE[modo]
        chequear("%s: pesos para cada factor" % modo,
                 set(pesos) == set(claves))
        casi(sum(pesos.values()), 1.0, 0.001, "%s: los pesos suman 1" % modo)
        chequear("%s: factores positivos" % modo,
                 all(0 < v <= 0.5 for v in pesos.values()))

    for modo in config.MODOS:
        claves = dict(config.FACTORES[modo])
        chequear("%s: tiene temporada" % modo, "temporada" in claves)
        chequear("%s: tiene claridad" % modo, "claridad" in claves)
    chequear("la marea usa el factor marea",
             "marea" in dict(config.FACTORES["marea"]))
    chequear("el río usa el factor corriente",
             "corriente" in dict(config.FACTORES["rio"]))
    chequear("la laguna usa el factor nivel",
             "nivel" in dict(config.FACTORES["laguna"]))

    umbrales = [u for u, _, _ in config.ESCALA]
    chequear("la escala va de mayor a menor",
             umbrales == sorted(umbrales, reverse=True))
    chequear("la escala cubre el cero", umbrales[-1] == 0)


def prueba_especies():
    print("Especies: perfiles completos")
    esperadas = ("mixto", "pejerrey", "corvina", "bagre", "sabalo", "boga",
                 "dorado", "pati", "surubi", "tararira", "carpa", "mojarra")
    todas = set()
    for modo in config.MODOS:
        todas |= set(c for c, _ in config.FACTORES[modo])
    for clave in esperadas:
        chequear("existe el perfil %s" % clave, clave in config.ESPECIES)
    for clave, perfil in config.ESPECIES.items():
        chequear("%s tiene nombre, agua y pesos" % clave,
                 bool(perfil.get("nombre")) and "agua_opt" in perfil
                 and isinstance(perfil.get("pesos"), dict))
        lo, hi = perfil["agua_opt"]
        chequear("%s: rango de agua coherente" % clave, lo < hi)
        chequear("%s: solo pesos de factores conocidos" % clave,
                 set(perfil["pesos"]) <= todas,
                 str(set(perfil["pesos"]) - todas))
        chequear("%s: actividad válida" % clave,
                 perfil.get("actividad") in config.ACTIVIDAD_TEXTO,
                 str(perfil.get("actividad")))
        chequear("%s: turbidez entre 0 y 1" % clave,
                 0 <= perfil.get("turbidez", -1) <= 1,
                 str(perfil.get("turbidez")))
        lo, hi = perfil.get("viento_opt", (0, 0))
        chequear("%s: ventana de viento coherente" % clave, lo < hi)
        chequear("%s: tiene una nota para la guía" % clave,
                 bool(perfil.get("nota")))
        meses = perfil.get("temporada")
        chequear("%s: temporada con meses válidos" % clave,
                 isinstance(meses, tuple)
                 and all(1 <= m <= 12 for m in meses), str(meses))
        if meses:
            chequear("%s: temporada con fuerza" % clave,
                     0 < perfil.get("temporada_fuerza", 0) <= 1)
        desove = perfil.get("desove")
        chequear("%s: desove con meses válidos" % clave,
                 isinstance(desove, tuple)
                 and all(1 <= m <= 12 for m in desove), str(desove))
    chequear("bagre, patí, surubí y tararira son nocturnos",
             all(config.ESPECIES[k]["actividad"] == "nocturno"
                 for k in ("bagre", "pati", "surubi", "tararira")))
    chequear("pejerrey y corvina son crepusculares",
             config.ESPECIES["pejerrey"]["actividad"] == "crepuscular"
             and config.ESPECIES["corvina"]["actividad"] == "crepuscular")
    chequear("la temporada se resume en Alta, Media o Baja",
             config.estado_temporada(config.ESPECIES["pejerrey"], 5) == "Alta"
             and config.estado_temporada(config.ESPECIES["pejerrey"], 1)
             == "Baja"
             and config.estado_temporada(config.ESPECIES["mixto"], 1)
             == "Todo el año")
    chequear("el mixto no tiene temporada",
             config.ESPECIES["mixto"]["temporada"] == ())
    chequear("el dorado no se pesca en la veda",
             11 not in config.ESPECIES["dorado"]["temporada"]
             and 3 in config.ESPECIES["dorado"]["temporada"])
    chequear("la tararira tiene temporada bimodal",
             10 in config.ESPECIES["tararira"]["temporada"]
             and 4 in config.ESPECIES["tararira"]["temporada"])


# ---------------------------------------------------------------------------
# Astronomía y mareas
# ---------------------------------------------------------------------------

def prueba_astronomia():
    print("Astronomía (referencia: USNO, 16/12/2026, Berisso)")
    lugar = lugares.obtener("berisso")
    tz = util.zona(lugar["tz"])
    jd = astronomia.juliano(datetime(2026, 12, 16, 12, 0, tzinfo=tz))
    f = astronomia.fase(jd)
    casi(f["iluminacion"] * 100, 44.0, 2.0, "iluminación ~44 %")
    chequear("fase nombrada", f["nombre"] in
             ("Cuarto creciente", "Gibosa creciente", "Luna creciente"),
             f["nombre"])

    ev = astronomia.eventos(datetime(2026, 12, 16, 0, 0, tzinfo=tz), tz,
                            lugar["lat"], lugar["lon"], 1)[0]
    casi(ev["salida_luna"].hour * 60 + ev["salida_luna"].minute,
         12 * 60 + 14, 6, "salida de la luna 12:14 ±6 min")
    casi(ev["puesta_luna"].hour * 60 + ev["puesta_luna"].minute,
         0 * 60 + 17, 6, "puesta de la luna 00:17 ±6 min")
    casi(ev["salida_sol"].hour * 60 + ev["salida_sol"].minute,
         5 * 60 + 32, 4, "salida del sol 05:32 ±4 min")

    prox = astronomia.proximas_fases(astronomia.juliano(
        datetime(2026, 12, 16, 12, 0, tzinfo=tz)), 2)
    cuando = datetime(2026, 12, 16, 12, 0, tzinfo=tz) + timedelta(
        days=prox[0]["jd"] - astronomia.juliano(
            datetime(2026, 12, 16, 12, 0, tzinfo=tz)))
    casi(cuando.hour * 60 + cuando.minute, 2 * 60 + 42, 8,
         "cuarto creciente 02:42 ±8 min")
    chequear("nombre de la próxima fase",
             prox[0]["tipo"] == "Cuarto creciente", prox[0]["tipo"])


def prueba_mareas():
    print("Mareas: forma de la curva")
    tz = util.zona()
    base = datetime(2026, 12, 16, 0, 0, tzinfo=tz)
    eventos = [
        {"t": base + timedelta(hours=4), "tipo": "bajamar", "altura": 0.80},
        {"t": base + timedelta(hours=10), "tipo": "pleamar", "altura": 1.40},
        {"t": base + timedelta(hours=16), "tipo": "bajamar", "altura": 0.50},
        {"t": base + timedelta(hours=22), "tipo": "pleamar", "altura": 1.30},
    ]
    h, dh = mareas.altura_en(eventos, base + timedelta(hours=4))
    casi(h, 0.80, 0.01, "altura en la bajamar = 0.80")
    casi(dh, 0.0, 0.001, "corriente nula en la parada")

    h, dh = mareas.altura_en(eventos, base + timedelta(hours=10))
    casi(h, 1.40, 0.01, "altura en la pleamar = 1.40")

    h, dh = mareas.altura_en(eventos, base + timedelta(hours=7))
    chequear("a media marea la corriente es fuerte", abs(dh) > 0.05,
             "dh=%.3f" % dh)
    chequear("sentido correcto al subir", mareas.sentido(dh) == "creciente")
    idx = mareas.correntada_indice(dh)
    chequear("índice de correntada entre 0 y 100", 0 <= idx <= 100, str(idx))

    h, dh = mareas.altura_en(eventos, base - timedelta(hours=5))
    chequear("extrapola antes del primer evento", h is not None)

    est = mareas.estado(eventos, base + timedelta(hours=7))
    chequear("el estado trae altura y próxima", est["altura"] is not None
             and est["proxima"] is not None, str(est))


# ---------------------------------------------------------------------------
# Río y laguna
# ---------------------------------------------------------------------------

def _serie_rio(tz, dias=40, subida=700):
    """Serie sintética: 30 días parejos y después una crecida."""
    inicio = datetime(2026, 12, 1, 12, 0, tzinfo=tz)
    filas = []
    for i in range(dias):
        caudal = 9000 if i < 30 else 9000 + (i - 29) * subida
        filas.append({
            "fecha": (inicio + timedelta(days=i)).date().isoformat(),
            "caudal": caudal, "max": caudal, "min": caudal,
            "ratio": round(caudal / 9000.0, 2),
            "nivel": "normal", "nivel_texto": "río normal",
        })
    datos = {"base": 9000, "hoy": filas[30]["fecha"], "dias": filas,
             "puntos": [[f["fecha"] + "T12:00:00", f["caudal"]]
                        for f in filas],
             "unidad": "m³/s", "fuente": "GloFAS"}
    return datos


def prueba_rio():
    print("Río: caudal, tendencia y corriente")
    lugar = lugares.obtener("gualeguaychu")
    tz = util.zona(lugar["tz"])
    datos = _serie_rio(tz)
    serie = rio.puntos(datos, tz)
    chequear("la serie tiene 40 puntos", len(serie) == 40)
    chequear("las marcas quedan con zona horaria",
             serie[0][0].tzinfo is not None)

    ahora = datetime(2026, 12, 20, 12, 0, tzinfo=tz)
    q = rio.caudal_en(serie, ahora)
    casi(q, 9000, 1, "caudal interpolado en la meseta")

    idx_normal = rio.indice(9000, 9000)
    idx_crecida = rio.indice(16200, 9000)
    chequear("índice de corriente en 0..100",
             0 <= idx_normal <= 100 and 0 <= idx_crecida <= 100,
             "%s / %s" % (idx_normal, idx_crecida))
    chequear("la crecida da más corriente", idx_crecida > idx_normal)
    chequear("el texto del índice no está vacío",
             bool(rio.indice_texto(idx_crecida)))

    tend = rio.tendencia(serie, datetime(2026, 12, 31, 12, 0, tzinfo=tz))
    chequear("la tendencia detecta la subida", tend is not None and tend > 0,
             str(tend))
    chequear("la tendencia se nombra",
             "sub" in rio.tendencia_texto(tend).lower(),
             rio.tendencia_texto(tend))

    est = rio.estado(datos, serie, ahora)
    chequear("el estado trae caudal y base",
             est["caudal"] is not None and est["base"] == 9000, str(est))
    chequear("el nivel es una palabra conocida",
             est["nivel"] in ("bajante-fuerte", "bajante", "normal",
                              "crecida", "crecida-grande"), est["nivel"])

    valor, texto = rio.factor_corriente(datos, serie, ahora)
    chequear("el factor corriente está en -1..1", -1 <= valor <= 1, str(valor))
    chequear("el factor corriente se explica", bool(texto))
    valor2, _ = rio.factor_corriente(
        datos, serie, datetime(2027, 1, 5, 12, 0, tzinfo=tz))
    chequear("con crecida el factor sube", valor2 > valor,
             "%.2f vs %.2f" % (valor2, valor))

    curva = rio.curva(datos, serie, ahora, ahora + timedelta(days=6))
    chequear("la curva del río tiene puntos", len(curva) > 20)
    dias = rio.por_dia(datos, tz, dias=7, desde=ahora)
    chequear("el resumen diario del río trae 7 días", len(dias) == 7)


def _clima_viento(tz, horas=96, viento=20, direccion=180):
    inicio = datetime(2026, 12, 16, 0, 0, tzinfo=tz)
    filas = []
    for i in range(horas):
        filas.append({
            "t": (inicio + timedelta(hours=i)).isoformat()[:16],
            "viento": viento, "dir": direccion, "rafaga": viento + 8,
            "lluvia": 0.0, "prob_lluvia": 10, "presion": 1015,
            "tendencia": 0.3, "nubes": 20, "temp": 22, "agua": 21.0,
        })
    return {"horas": filas, "diario": [], "acuerdo": None, "modelos": []}


def prueba_laguna():
    print("Laguna: nivel por viento y batido")
    lugar = lugares.obtener("hinojo")
    tz = util.zona(lugar["tz"])
    chequear("el rumbo del agua mira al sur",
             lugar["rumbo_agua"] == 180, str(lugar["rumbo_agua"]))

    # La costa está al norte y el agua al sur: el viento del sur arrima el
    # agua contra la costa y el del norte la retira.
    casi(laguna.esfuerzo(20, 180, 180), (20 / 25.0) ** 2, 1e-9,
         "viento del sur arrima agua a la costa norte")
    casi(laguna.esfuerzo(20, 0, 180), -((20 / 25.0) ** 2), 1e-9,
         "viento del norte retira el agua")

    clima = _clima_viento(tz, 96)
    serie = laguna.serie(clima, lugar)
    chequear("la serie tiene una entrada por hora", len(serie) == 96)
    chequear("las marcas coinciden con el clima",
             all(f["t"] in serie for f in clima["horas"]))
    valores = [v["nivel"] for v in serie.values()]
    chequear("el nivel queda en -100..100",
             all(-100 <= v <= 100 for v in valores))
    chequear("el viento del sur sube el nivel", valores[-1] > valores[0],
             "%s -> %s" % (valores[0], valores[-1]))
    chequear("el batido queda en 0..100",
             all(0 <= v["batido"] <= 100 for v in serie.values()))

    # Con viento del norte el nivel tiene que caer.
    norte = laguna.serie(_clima_viento(tz, 96, direccion=0), lugar)
    chequear("el viento del norte baja el nivel",
             list(norte.values())[-1]["nivel"] < 0,
             str(list(norte.values())[-1]["nivel"]))

    ahora = datetime(2026, 12, 18, 12, 0, tzinfo=tz)
    est = laguna.estado(serie, ahora)
    chequear("el estado no rompe con la hora con zona",
             est["nivel"] is not None and est["batido"] is not None)
    chequear("el estado trae texto", bool(est["nivel_texto"])
             and bool(est["batido_texto"]))
    chequear("estima el pico de batido", est["pico"] is not None)

    curva = laguna.curva(serie, ahora, ahora + timedelta(days=2))
    chequear("la curva de la laguna tiene puntos", len(curva) > 20)
    dias = laguna.por_dia(serie, tz, dias=3,
                          desde=datetime(2026, 12, 17, 12, 0, tzinfo=tz))
    chequear("el resumen diario trae 3 días", len(dias) == 3, str(len(dias)))

    perfil = {"nivel_opt": (0, 40), "nivel_tol": 45}
    dentro = laguna.factor_nivel({"x": {"nivel": 10, "batido": 20}}, "x",
                                 perfil)
    chequear("nivel dentro del rango suma", dentro[0] > 0.4, str(dentro[0]))
    bajo = laguna.factor_nivel(
        {"x": {"nivel": -90, "batido": 80}}, "x",
        {"nivel_opt": (0, 40), "nivel_tol": 45})
    chequear("nivel muy fuera del rango resta", bajo[0] < 0, str(bajo[0]))


# ---------------------------------------------------------------------------
# Pique
# ---------------------------------------------------------------------------

def _clima_pique(tz):
    """Dos días de clima sintético, uno bueno y uno feo."""
    inicio = datetime(2026, 12, 16, 0, 0, tzinfo=tz)
    filas = []
    for i in range(48):
        feo = i >= 24
        filas.append({
            "t": (inicio + timedelta(hours=i)).isoformat()[:16],
            "viento": 45 if feo else 12,
            "dir": 45 if feo else 225,
            "rafaga": 60 if feo else 20,
            "lluvia": 9.0 if feo else 0.0,
            "prob_lluvia": 90 if feo else 10,
            "presion": 999 if feo else 1018,
            "tendencia": -2.5 if feo else 0.4,
            "nubes": 90 if feo else 20,
            "temp": 20, "agua": 28.0 if feo else 17.0, "ola": 0.2,
        })
    diario = []
    for fecha in ("2026-12-16", "2026-12-17"):
        diario.append({
            "fecha": fecha,
            "amanecer": fecha + "T05:32", "atardecer": fecha + "T20:02",
            "lluvia_total": 0, "tmax": 25, "tmin": 15, "viento_max": 45,
        })
    return {"horas": filas, "diario": diario, "acuerdo": None,
            "modelos": ["ECMWF", "GFS"]}


def _eventos_marea(tz):
    base = datetime(2026, 12, 16, 0, 0, tzinfo=tz)
    return [
        {"t": base + timedelta(hours=4), "tipo": "bajamar", "altura": 0.80},
        {"t": base + timedelta(hours=10), "tipo": "pleamar", "altura": 1.40},
        {"t": base + timedelta(hours=16), "tipo": "bajamar", "altura": 0.50},
        {"t": base + timedelta(hours=22), "tipo": "pleamar", "altura": 1.30},
        {"t": base + timedelta(hours=28), "tipo": "bajamar", "altura": 0.75},
        {"t": base + timedelta(hours=34), "tipo": "pleamar", "altura": 1.35},
        {"t": base + timedelta(hours=40), "tipo": "bajamar", "altura": 0.55},
    ]


def prueba_pique():
    print("Pique: los tres modos de agua")
    tz = util.zona()
    clima = _clima_pique(tz)

    print("  -- marea (Berisso)")
    lugar = lugares.obtener("berisso")
    agua = {"eventos": _eventos_marea(tz)}
    r = pique.calcular(clima, agua, {}, {}, tz=tz, lugar=lugar)
    chequear("modo marea", r["modo"] == "marea")
    chequear("una hora por fila", len(r["horas"]) == 48)
    claves = set(f["clave"] for f in r["horas"][0]["factores"])
    chequear("factores del modo marea",
             claves == set(c for c, _ in config.FACTORES["marea"]), str(claves))
    p = r["horas"][0]["puntaje"]
    chequear("puntaje en 0..100", 0 <= p <= 100, str(p))
    suma = sum(f["aporte"] for f in r["horas"][0]["factores"])
    casi(50 + suma, p, 1.5, "puntaje = 50 + suma de aportes")
    chequear("el día feo puntúa menos",
             r["horas"][30]["puntaje"] < r["horas"][10]["puntaje"],
             "%d vs %d" % (r["horas"][30]["puntaje"],
                           r["horas"][10]["puntaje"]))
    pesos = [f["peso"] for f in r["horas"][0]["factores"]]
    casi(sum(pesos), 1.0, 0.01, "los pesos usados suman 1")
    r2 = pique.calcular(clima, agua, {}, {}, especie="inventada", tz=tz,
                        lugar=lugar)
    chequear("especie desconocida cae en la del lugar",
             r2["especie"] == lugar["especie_por_defecto"], r2["especie"])

    print("  -- río (Gualeguaychú)")
    lugar = lugares.obtener("gualeguaychu")
    datos = _serie_rio(tz)
    serie = rio.puntos(datos, tz)
    agua = {"datos": datos, "serie": serie}
    r = pique.calcular(clima, agua, {}, {}, especie="dorado", tz=tz,
                       lugar=lugar)
    chequear("modo río", r["modo"] == "rio")
    claves = set(f["clave"] for f in r["horas"][0]["factores"])
    chequear("factores del modo río",
             claves == set(c for c, _ in config.FACTORES["rio"]), str(claves))
    chequear("el río respeta la especie pedida", r["especie"] == "dorado")

    print("  -- laguna (Hinojo)")
    lugar = lugares.obtener("hinojo")
    agua = {"serie": laguna.serie(clima, lugar)}
    r = pique.calcular(clima, agua, {}, {}, tz=tz, lugar=lugar)
    chequear("modo laguna", r["modo"] == "laguna")
    claves = set(f["clave"] for f in r["horas"][0]["factores"])
    chequear("factores del modo laguna",
             claves == set(c for c, _ in config.FACTORES["laguna"]), str(claves))
    r2 = pique.calcular(clima, agua, {}, {}, especie="dorado", tz=tz,
                        lugar=lugar)
    chequear("especie que no hay en la laguna cae en pejerrey",
             r2["especie"] == "pejerrey", r2["especie"])

    # Pesos a mano: solo cuentan los factores del modo.
    r3 = pique.calcular(clima, {"serie": {}}, {}, {}, pesos={
        "viento": 0.6, "nivel": 0.4, "inventado": 5}, tz=tz,
        lugar=lugares.obtener("hinojo"))
    claves = set(f["clave"] for f in r3["horas"][0]["factores"])
    chequear("los pesos de otro modo se ignoran",
             "marea" not in claves and "corriente" not in claves)
    casi(sum(f["peso"] for f in r3["horas"][0]["factores"]), 1.0, 0.01,
         "normaliza los pesos pedidos")

    print("  -- sin datos")
    r = pique.calcular({"horas": [], "diario": []}, {}, {}, {}, tz=tz,
                       lugar=lugares.obtener("berisso"))
    chequear("calcular sin datos no rompe", r["horas"] == [])
    r = pique.calcular(clima, {}, {}, {}, tz=tz)  # lugar por defecto
    chequear("sin lugar usa Berisso", r["modo"] == "marea")


def prueba_comportamiento():
    print("Comportamiento: temporada, horario, viento y turbidez")
    tz = util.zona()
    clima = _clima_pique(tz)
    hinojo = lugares.obtener("hinojo")
    berisso = lugares.obtener("berisso")
    guale = lugares.obtener("gualeguaychu")

    def ctx(especie, lugar):
        return pique.Contexto(clima, {}, {}, {}, especie=especie, tz=tz,
                              lugar=lugar)

    # Época del año
    pej = ctx("pejerrey", hinojo)
    mayo = datetime(2026, 5, 15, 12, tzinfo=tz)
    enero = datetime(2026, 1, 15, 12, tzinfo=tz)
    chequear("pejerrey: mayo mejor que enero",
             pej.f_temporada(mayo, {})[0] > pej.f_temporada(enero, {})[0])
    mixto = ctx("mixto", hinojo)
    chequear("mixto: la temporada no influye",
             mixto.f_temporada(mayo, {})[0] == 0.0)
    dorado = ctx("dorado", guale)
    marzo = datetime(2026, 3, 15, 12, tzinfo=tz)
    noviembre = datetime(2026, 11, 15, 12, tzinfo=tz)
    chequear("dorado: marzo mejor que noviembre (veda)",
             dorado.f_temporada(marzo, {})[0]
             > dorado.f_temporada(noviembre, {})[0])

    # Horario
    amanecer = datetime(2026, 12, 16, 6, 0, tzinfo=tz)
    mediodia = datetime(2026, 12, 16, 13, 0, tzinfo=tz)
    noche = datetime(2026, 12, 16, 23, 0, tzinfo=tz)
    chequear("pejerrey: amanecer mejor que mediodía",
             pej.f_hora(amanecer, {})[0] > pej.f_hora(mediodia, {})[0])
    bagre = ctx("bagre", hinojo)
    chequear("bagre: noche mejor que mediodía",
             bagre.f_hora(noche, {})[0] > bagre.f_hora(mediodia, {})[0])
    tararira = ctx("tararira", hinojo)
    chequear("tararira: noche mejor que mediodía",
             tararira.f_hora(noche, {})[0]
             > tararira.f_hora(mediodia, {})[0])
    mojarra = ctx("mojarra", hinojo)
    chequear("mojarra: mediodía mejor que noche",
             mojarra.f_hora(mediodia, {})[0] > mojarra.f_hora(noche, {})[0])

    # Viento según especie
    tarde = datetime(2026, 12, 16, 15, 0, tzinfo=tz)
    chequear("tararira: prefiere calma",
             tararira.f_viento(tarde, {"viento": 5})[0]
             > tararira.f_viento(tarde, {"viento": 30})[0])
    corvina = ctx("corvina", berisso)
    chequear("corvina: aguanta más viento que la tararira",
             corvina.f_viento(tarde, {"viento": 25})[0]
             > tararira.f_viento(tarde, {"viento": 25})[0])

    # Turbidez estimada
    seco = datetime(2026, 12, 16, 12, 0, tzinfo=tz)
    claro = pej.f_claridad(seco, {"viento": 3})[0]
    turbio = pej.f_claridad(seco, {"viento": 35})[0]
    chequear("pejerrey: agua clara mejor que chocolate", claro > turbio)
    bagre_claro = bagre.f_claridad(seco, {"viento": 3})[0]
    bagre_turbio = bagre.f_claridad(seco, {"viento": 35})[0]
    chequear("bagre: agua turbia mejor que clara",
             bagre_turbio > bagre_claro)
    chequear("la claridad se explica en el texto",
             "agua" in pej.f_claridad(seco, {"viento": 3})[1])


def prueba_dias():
    print("Pronóstico por día: ventanas y horas restantes")
    tz = util.zona()
    filas = []
    base = datetime(2026, 12, 16, 0, 0, tzinfo=tz)
    for i in range(24):
        p = 40 + (10 if 11 <= i <= 14 else 0) - (5 if i < 6 else 0)
        filas.append({"t": (base + timedelta(hours=i)).isoformat()[:16],
                      "puntaje": p, "etiqueta": "Regular",
                      "consejo": "", "factores": []})
    ventana = pique._mejor_tramo(filas)
    chequear("hay ventana", ventana is not None)
    chequear("la ventana cae en el pico",
             ventana["inicio"][11:13] in ("10", "11"), ventana["inicio"])
    chequear("el fin es exclusivo (4 horas)",
             ventana["fin"][11:13] == str(int(ventana["inicio"][11:13]) + 4)
             .zfill(2), ventana["fin"])

    clima = {"diario": [{"fecha": "2026-12-16", "lluvia_total": 0}],
             "horas": filas}
    completo = pique._resumen_diario(filas, clima)
    recortado = pique._resumen_diario(filas, clima, desde="2026-12-16T15:00")
    chequear("el día recortado no puede puntuar más que el completo",
             recortado[0]["maximo"] <= completo[0]["maximo"],
             "%s vs %s" % (recortado[0]["maximo"], completo[0]["maximo"]))
    chequear("el día en curso mira solo lo que falta",
             recortado[0]["ventana"]["inicio"] >= "2026-12-16T15:00",
             recortado[0]["ventana"]["inicio"])


# ---------------------------------------------------------------------------
# Notas y utilidades
# ---------------------------------------------------------------------------

def prueba_notas():
    print("Notas: filtro de relevancia por lugar")
    berisso = lugares.obtener("berisso")
    hinojo = lugares.obtener("hinojo")
    agustina = lugares.obtener("agustina")
    casos = [
        (berisso, "Pesca de corvinas en Berisso", "", "Perfil", True),
        (berisso, "Malecones de Berisso: arrancó la temporada", "", "Perfil",
         True),
        (berisso, "Cristian Medina: en Berisso hay 55 mil personas "
                  "endeudadas", "", "Berisso Ciudad", False),
        (berisso, "Partido de fútbol en La Plata", "", "El Día", False),
        (berisso, "Crónica Pesca: el pique de la semana", "", "Crónica", True),
        (berisso, "Pesca en México: récord de corvinas", "", "Perfil", False),
        (hinojo, "Buena pesca de pejerrey en la laguna Hinojo Grande", "",
         "La Opinión", True),
        (hinojo, "Sequía en Córdoba: baja el nivel de las lagunas", "",
         "La Voz", False),
        (hinojo, "Pesca de pejerrey en Trenque Lauquen", "", "Desconocido",
         True),
        (hinojo, "Pesca en Mar Chiquita, Córdoba", "", "La Voz", False),
        (agustina, "Pesca de pejerrey en la laguna de Rojas", "",
         "Semanario de Rojas", True),
        (agustina, "Pesca en Santa Fe: récord de surubíes", "", "El Litoral",
         False),
    ]
    for lugar, titulo, desc, medio, esperado in casos:
        obtenido = notas._es_de_pesca(titulo, desc, medio, lugar)
        chequear('"%s"' % titulo[:46], obtenido == esperado,
                 "esperaba %s" % esperado)


def prueba_util():
    print("Utilidades")
    chequear("rumbo 0 = N", util.rumbo(0) == "N")
    chequear("rumbo 90 = E", util.rumbo(90) == "E")
    chequear("rumbo 270 = O", util.rumbo(270) == "O")
    berisso = lugares.obtener("berisso")
    casi(util.direccion_relativa(45, berisso["rumbo_agua"]), 1, 1e-6,
         "dirección relativa: viento del agua = +1")
    casi(util.direccion_relativa(225, berisso["rumbo_agua"]), -1, 1e-6,
         "dirección relativa: viento de la costa = -1")
    chequear("limitar recorta", util.limitar(5, -1, 1) == 1)


# ---------------------------------------------------------------------------
# App instalable y modo publicado
# ---------------------------------------------------------------------------

def _tamano_png(ruta):
    """Lee ancho y alto de un PNG sin dependencias (bloque IHDR)."""
    with open(ruta, "rb") as f:
        cabecera = f.read(24)
    if cabecera[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", cabecera[16:24])


def prueba_pwa():
    print("App instalable: manifest, íconos y service worker")
    web = config.DIR_WEB

    ruta_manifest = os.path.join(web, "manifest.webmanifest")
    chequear("existe el manifest", os.path.isfile(ruta_manifest))
    with open(ruta_manifest, encoding="utf-8") as f:
        manifiesto = json.load(f)

    for campo in ("name", "short_name", "start_url", "display", "icons",
                  "theme_color", "background_color"):
        chequear("el manifest declara %s" % campo, campo in manifiesto)
    chequear("se abre en modo app", manifiesto.get("display") == "standalone")
    chequear("idioma es-AR", manifiesto.get("lang") == "es-AR")
    chequear("el nombre no es de un solo lugar",
             "Berisso" not in manifiesto.get("name", "")
             and "Berisso" not in manifiesto.get("short_name", ""))

    iconos = manifiesto.get("icons", [])
    chequear("declara ícono de 192", any(i["sizes"] == "192x192" for i in iconos))
    chequear("declara ícono de 512", any(i["sizes"] == "512x512" for i in iconos))
    chequear("declara ícono maskable",
             any(i.get("purpose") == "maskable" for i in iconos))

    for icono in iconos:
        relativa = icono["src"].lstrip("/")
        ruta = os.path.join(web, relativa)
        chequear("existe %s" % relativa, os.path.isfile(ruta))
        if not os.path.isfile(ruta):
            continue
        medido = _tamano_png(ruta)
        ancho, alto = icono["sizes"].split("x")
        chequear("%s mide lo que declara" % relativa,
                 medido == (int(ancho), int(alto)), str(medido))

    apple = os.path.join(web, "iconos", "apple-touch-icon-180.png")
    chequear("hay ícono para iOS", os.path.isfile(apple) and
             _tamano_png(apple) == (180, 180))

    with open(os.path.join(web, "index.html"), encoding="utf-8") as f:
        html = f.read()
    chequear("el HTML enlaza el manifest",
             'rel="manifest"' in html and "manifest.webmanifest" in html)
    chequear("el HTML declara theme-color", 'name="theme-color"' in html)
    chequear("el HTML tiene el ícono de iOS", "apple-touch-icon" in html)
    chequear("el HTML tiene botón de compartir", 'id="compartir"' in html)
    chequear("el HTML tiene botón de instalar", 'id="instalar"' in html)
    tabs = re.findall(r'data-lugar="([a-z]+)"', html)
    chequear("el menú tiene las cuatro pestañas",
             tabs == lugares.ORDEN, str(tabs))
    chequear("el HTML tiene la sección de agua genérica",
             'id="agua"' in html and 'id="agua-tabla"' in html
             and 'id="nav-agua"' in html)
    chequear("el HTML tiene selector de especie", 'id="especie"' in html)
    chequear("el HTML versiona los archivos de la app",
             "app.js?v=12" in html and "estilos.css?v=12" in html)
    chequear("el pie muestra la versión de la app",
             'id="version-app"' in html and "Versión 12" in html)
    chequear("el pie ofrece actualizar la app",
             'id="actualizar-app"' in html and "Actualizar app" in html)
    chequear("la portada arranca solo con Ahora y Próximos días",
             'id="ahora"' in html and 'id="dias"' in html
             and 'class="tarjeta oculto" id="pique"' in html
             and 'class="tarjeta oculto" id="pesos-seccion"' in html)
    chequear("el HTML tiene el cálculo personal al lado del sistema",
             'id="ahora-personal"' in html
             and 'id="personal-puntaje"' in html)
    chequear("el HTML tiene el botón Calcular",
             'id="aplicar-pesos"' in html and ">Calcular<" in html)

    with open(os.path.join(web, "sw.js"), encoding="utf-8") as f:
        sw = f.read()
    chequear("existe el service worker", bool(sw.strip()))
    chequear("el service worker resuelve su base", "location.href" in sw)
    chequear("el service worker conoce los datos por lugar",
             "datos/" in sw and "api/datos" in sw)
    chequear("el service worker precarga los cuatro",
             all('"%s"' % lid in sw for lid in lugares.ORDEN))
    chequear("el service worker subió de versión", "pesca-v12" in sw)
    chequear("el service worker guarda los datos sin el ?v=",
             "claveDeDatos" in sw)
    chequear("el service worker recarga las pestañas al actualizar",
             "clients.matchAll" in sw and "ventana.navigate" in sw)


def prueba_mareas_guardadas():
    """La tabla oficial guardada es lo que salva la marea en GitHub Pages.

    GitHub no puede leer tide-forecast, así que la app publicada usa la tabla
    que dejamos en pesca/oficiales/. Si se vence, la marea pasa a ser
    estimada: conviene refrescarla cada dos o tres semanas.
    """
    print("Tabla de mareas guardada")
    from pesca import lugares, mareas, util

    aviso = False
    for lugar_id in lugares.ORDEN:
        lugar = lugares.obtener(lugar_id)
        if not lugar.get("marea"):
            continue
        ruta = mareas.ruta_oficial(lugar)
        chequear("%s: hay tabla oficial guardada" % lugar["corto"],
                 os.path.isfile(ruta))
        if not os.path.isfile(ruta):
            continue
        tz = util.zona(lugar["tz"])
        eventos = mareas._desde_archivo(lugar, tz)
        chequear("%s: la tabla cubre la fecha de hoy" % lugar["corto"],
                 bool(eventos))
        if not eventos:
            aviso = True
            continue
        dias = (eventos[-1]["t"] - datetime.now(tz)).days
        chequear("%s: todavía le quedan días por delante" % lugar["corto"],
                 dias >= 3, "le quedan %d días" % dias)
        if dias < 7:
            aviso = True
    if aviso:
        print("     ojo: conviene correr herramientas/traer_mareas.py")


def prueba_estatico():
    """La app tiene que andar también publicada como sitio estático.

    GitHub Pages la sirve en una subcarpeta (/Pesca/), así que ninguna ruta
    puede ser absoluta y los datos salen de datos/<id>.json.
    """
    print("Modo publicado (GitHub Pages)")
    web = config.DIR_WEB

    with open(os.path.join(web, "manifest.webmanifest"), encoding="utf-8") as f:
        manifiesto = json.load(f)
    chequear("el manifest usa start_url relativo",
             manifiesto.get("start_url") in (".", "./"))
    chequear("el manifest usa scope relativo",
             manifiesto.get("scope") in (".", "./"))
    chequear("los íconos del manifest son relativos",
             all(not i["src"].startswith("/")
                 for i in manifiesto.get("icons", [])))

    with open(os.path.join(web, "index.html"), encoding="utf-8") as f:
        html = f.read()
    absolutas = re.findall(r'(?:href|src)="(/[^"]*)"', html)
    chequear("el HTML no tiene rutas absolutas", not absolutas,
             ", ".join(absolutas))
    ids = re.findall(r'id="([^"]+)"', html)
    repetidos = sorted(set(i for i in ids if ids.count(i) > 1))
    chequear("el HTML no tiene id repetidos", not repetidos,
             ", ".join(repetidos))
    chequear("las notas no son una sección del tablero",
             '<section class="tarjeta" id="notas">' not in html)
    chequear("las notas van a una página aparte",
             'href="notas.html?lugar=berisso"' in html and
             'id="nav-notas"' in html)
    chequear("el índice no lleva el panel de notas",
             'id="panel-notas"' not in html)

    ruta_notas = os.path.join(web, "notas.html")
    chequear("existe la página de notas", os.path.isfile(ruta_notas))
    if os.path.isfile(ruta_notas):
        with open(ruta_notas, encoding="utf-8") as f:
            notas_html = f.read()
        chequear("la página de notas tiene la lista y el volver",
                 'id="lista-notas"' in notas_html and
                 'id="volver"' in notas_html)
        chequear("la página de notas usa su propio script",
                 'src="notas.js' in notas_html)

    ruta_notas_js = os.path.join(web, "notas.js")
    chequear("existe notas.js", os.path.isfile(ruta_notas_js))
    if os.path.isfile(ruta_notas_js):
        with open(ruta_notas_js, encoding="utf-8") as f:
            notas_js = f.read()
        chequear("notas.js lee el lugar de la URL",
                 "?lugar=" in notas_js and "lugarDeUrl" in notas_js)
        chequear("notas.js pide el JSON publicado sin caché",
                 "ES_GITHUB" in notas_js and ".json?v=" in notas_js)

    chequear("la sección de cálculo muestra fórmula y simulador",
             all(x in html for x in (
                 'id="pesos-calculo"', 'id="pesos-preview"',
                 'id="pesos-actual"', 'id="reset-pesos"')))

    with open(os.path.join(web, "estilos.css"), encoding="utf-8") as f:
        css = f.read()
    chequear("la grilla del tablero no se estira con la tira horaria",
             "grid-template-columns: minmax(0, 1fr)" in css)

    with open(os.path.join(web, "app.js"), encoding="utf-8") as f:
        js = f.read()
    chequear("la app pide los datos con ruta relativa",
             '"api/datos?"' in js)
    chequear("la app sabe caer en datos/<id>.json", '"datos/"' in js)
    chequear("la app guarda una copia local", "localStorage" in js)
    chequear("la app lee el lugar de la URL", "?lugar=" in js)
    chequear("la app permite cambiar de especie en modo estático",
             "variantesEspecies" in js and "-especies.json" in js)
    chequear("la app pide el JSON publicado sin caché",
             "ES_GITHUB" in js and ".json?v=" in js)
    chequear("la app busca actualizaciones y recarga sola",
             "updateViaCache" in js and "controllerchange" in js)
    chequear("la app compara su versión con la publicada",
             "VERSION_APP" in js and "mostrarVersion" in js)
    chequear("la app refresca los datos al volver",
             "visibilitychange" in js and "refrescarDatosSiHaceFalta" in js)
    chequear("la app puede forzar la actualización",
             "actualizarApp" in js and "caches.delete" in js)
    chequear("la app muestra una sección por pestaña",
             "VISTAS" in js and "mostrarVista" in js)
    chequear("la app calcula y guarda tu propio puntaje",
             "calcularPuntajePersonal" in js
             and "pesca.pesos-personales." in js
             and "aplicar-pesos" in js)
    chequear("el simulador arranca con los pesos efectivos",
             "pesosEfectivos" in js and "pesos-preview" in js)

    ruta_workflow = os.path.join(config.RAIZ, ".github", "workflows",
                                 "datos.yml")
    chequear("existe la tarea automática", os.path.isfile(ruta_workflow))
    if os.path.isfile(ruta_workflow):
        with open(ruta_workflow, encoding="utf-8") as f:
            flujo = f.read()
        chequear("la tarea corre cada 30 minutos", "*/30 * * * *" in flujo)
        chequear("la tarea arma los datos", "construir_datos.py" in flujo)
        chequear("la tarea publica docs/datos", "docs/datos" in flujo)
        chequear("la tarea puede escribir en el repo", "contents: write" in flujo)

    ruta_gen = os.path.join(config.RAIZ, "herramientas", "construir_datos.py")
    chequear("existe el generador de datos", os.path.isfile(ruta_gen))
    if os.path.isfile(ruta_gen):
        with open(ruta_gen, encoding="utf-8") as f:
            generador = f.read()
        chequear("el generador arma las variantes por especie",
                 "variantes=True" in generador and
                 "-especies.json" in generador)

    chequear("ya no queda el datos.json viejo",
             not os.path.isfile(os.path.join(web, "datos.json")))

    carpeta = os.path.join(web, "datos")
    for lid in lugares.ORDEN:
        ruta = os.path.join(carpeta, "%s.json" % lid)
        chequear("hay datos publicados de %s" % lid, os.path.isfile(ruta))
        if not os.path.isfile(ruta):
            continue
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
        chequear("%s: marcado como estático" % lid, datos.get("_estatico"))
        chequear("%s: el lugar coincide" % lid,
                 (datos.get("lugar") or {}).get("id") == lid)
        for clave in ("ahora", "clima", "agua", "luna", "pique", "notas",
                      "generado"):
            chequear("%s: los datos traen %s" % (lid, clave), clave in datos)
        agua = datos.get("agua") or {}
        chequear("%s: el agua es del tipo del lugar" % lid,
                 agua.get("tipo") == lugares.obtener(lid)["tipo"],
                 str(agua.get("tipo")))
        chequear("%s: trae curva y tabla" % lid,
                 bool(agua.get("curva")) and bool(agua.get("dias")))
        chequear("%s: la especie es la del lugar" % lid,
                 (datos.get("pique") or {}).get("especie")
                 == lugares.obtener(lid)["especie_por_defecto"])
        pique_lugar = datos.get("pique") or {}
        guia = pique_lugar.get("guia") or []
        chequear("%s: trae la guía de todas las especies" % lid,
                 len(guia) == len(lugares.obtener(lid)["especies"]),
                 "%d de %d" % (len(guia),
                               len(lugares.obtener(lid)["especies"])))
        chequear("%s: la guía trae temporada y actividad" % lid,
                 all(g.get("temporada_texto") and g.get("actividad_texto")
                     for g in guia))
        info = pique_lugar.get("especie_info") or {}
        chequear("%s: trae la ficha de la especie elegida" % lid,
                 bool(info.get("nota")) and info.get("clave")
                 == pique_lugar.get("especie"))

        ruta_var = os.path.join(carpeta, "%s-especies.json" % lid)
        chequear("%s: hay variantes por especie" % lid,
                 os.path.isfile(ruta_var))
        if os.path.isfile(ruta_var):
            with open(ruta_var, encoding="utf-8") as f:
                variantes = json.load(f)
            chequear("%s: las variantes son estáticas" % lid,
                     variantes.get("_estatico"))
            mapa = variantes.get("especies") or {}
            esperadas = lugares.obtener(lid)["especies"]
            chequear("%s: están todas las especies" % lid,
                     set(mapa) == set(esperadas),
                     "%s / %s" % (sorted(mapa), sorted(esperadas)))
            for clave in esperadas:
                p = mapa.get(clave) or {}
                chequear("%s: pique de %s" % (lid, clave),
                         p.get("especie") == clave and
                         bool(p.get("ahora")) and bool(p.get("detalle")))


def main():
    print("Pruebas del tablero de pesca (cuatro puntos)\n")
    prueba_lugares()
    prueba_config()
    prueba_especies()
    prueba_astronomia()
    prueba_mareas()
    prueba_rio()
    prueba_laguna()
    prueba_pique()
    prueba_comportamiento()
    prueba_dias()
    prueba_notas()
    prueba_util()
    prueba_pwa()
    prueba_estatico()
    prueba_mareas_guardadas()
    print("")
    if fallas:
        print("%d falla(s): %s" % (len(fallas), ", ".join(fallas)))
        return 1
    print("Todo en orden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())