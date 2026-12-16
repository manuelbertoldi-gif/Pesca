#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas de sanidad. Se corren con: python3 pruebas.py

No necesitan internet salvo el bloque de caché de mareas, que se saltea si no
hay datos guardados.
"""

import json
import os
import re
import struct
import sys
from datetime import datetime, timedelta, timezone

from pesca import astronomia, config, mareas, notas, pique, util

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


def prueba_astronomia():
    print("Astronomía (referencia: USNO, 16/12/2026, Berisso)")
    tz = util.zona()
    jd = astronomia.juliano(datetime(2026, 12, 16, 12, 0, tzinfo=tz))
    f = astronomia.fase(jd)
    casi(f["iluminacion"] * 100, 44.0, 2.0, "iluminación ~44 %")
    chequear("fase nombrada", f["nombre"] in
             ("Cuarto creciente", "Gibosa creciente", "Luna creciente"),
             f["nombre"])

    ev = astronomia.eventos(datetime(2026, 12, 16, 0, 0, tzinfo=tz), tz,
                            config.LUGAR["lat"], config.LUGAR["lon"], 1)[0]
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

    # A media marea la corriente es máxima
    h, dh = mareas.altura_en(eventos, base + timedelta(hours=7))
    chequear("a media marea la corriente es fuerte", abs(dh) > 0.05,
             "dh=%.3f" % dh)
    chequear("sentido correcto al subir", mareas.sentido(dh) == "creciente")
    idx = mareas.correntada_indice(dh)
    chequear("índice de correntada entre 0 y 100", 0 <= idx <= 100, str(idx))

    # Fuera de la serie no debe romper
    h, dh = mareas.altura_en(eventos, base - timedelta(hours=5))
    chequear("extrapola antes del primer evento", h is not None)


def prueba_pique():
    print("Pique: coherencia del modelo")
    perfil = config.ESPECIES["pejerrey"]
    chequear("perfil de especie completo",
             "agua_opt" in perfil and "pesos" in perfil)

    # Un contexto mínimo: sin datos no debe romper ni salir de rango
    clima = {"horas": [], "diario": []}
    r = pique.calcular(clima, [], {}, {}, "pejerrey")
    chequear("calcular sin datos no rompe", r["horas"] == [])

    fila = {"t": "2026-12-16T10:00", "viento": 12, "dir": 225, "rafaga": 20,
            "lluvia": 0.0, "prob_lluvia": 10, "presion": 1015, "tendencia": 0.3,
            "nubes": 20, "temp": 20, "agua": 18.0, "ola": 0.2}
    clima = {"horas": [fila],
             "diario": [{"fecha": "2026-12-16", "amanecer": "2026-12-16T05:32",
                         "atardecer": "2026-12-16T20:02", "lluvia_total": 0,
                         "tmax": 25, "tmin": 15, "viento_max": 15}]}
    tz = util.zona()
    r = pique.calcular(clima, [], {}, {}, "pejerrey", tz=tz)
    chequear("una hora produce un registro", len(r["horas"]) == 1)
    p = r["horas"][0]["puntaje"]
    chequear("puntaje en 0..100", 0 <= p <= 100, str(p))
    suma = sum(f["aporte"] for f in r["horas"][0]["factores"])
    casi(50 + suma, p, 1.5, "puntaje = 50 + suma de aportes")

    # Viento ideal + agua en rango debería superar a temporal + agua fuera
    bueno = dict(fila, viento=12, agua=17.0, lluvia=0.0, presion=1018,
                 tendencia=0.4)
    malo = dict(fila, viento=45, agua=28.0, lluvia=9.0, presion=999,
                tendencia=-2.5, dir=45)
    clima = {"horas": [bueno, malo],
             "diario": [{"fecha": "2026-12-16", "amanecer": "2026-12-16T05:32",
                         "atardecer": "2026-12-16T20:02", "lluvia_total": 0,
                         "tmax": 25, "tmin": 15, "viento_max": 15}]}
    r = pique.calcular(clima, [], {}, {}, "pejerrey", tz=tz)
    chequear("buen clima puntúa más que temporal",
             r["horas"][0]["puntaje"] > r["horas"][1]["puntaje"],
             "%d vs %d" % (r["horas"][0]["puntaje"],
                           r["horas"][1]["puntaje"]))


def prueba_especies():
    print("Especies: perfiles completos")
    esperadas = ("mixto", "pejerrey", "corvina", "bagre", "sabalo", "boga",
                 "dorado", "pati")
    for clave in esperadas:
        chequear("existe el perfil %s" % clave, clave in config.ESPECIES)
    for clave, perfil in config.ESPECIES.items():
        chequear("%s tiene nombre, agua y pesos" % clave,
                 bool(perfil.get("nombre")) and "agua_opt" in perfil
                 and isinstance(perfil.get("pesos"), dict))
        lo, hi = perfil["agua_opt"]
        chequear("%s: rango de agua coherente" % clave, lo < hi)
    chequear("bagre y patí son nocturnos",
             config.ESPECIES["bagre"].get("nocturno")
             and config.ESPECIES["pati"].get("nocturno"))
    chequear("pejerrey no es nocturno",
             not config.ESPECIES["pejerrey"].get("nocturno"))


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
                 medido == (int(ancho), int(alto)),
                 str(medido))

    apple = os.path.join(web, "iconos", "apple-touch-icon-180.png")
    chequear("hay ícono para iOS", os.path.isfile(apple) and
             _tamano_png(apple) == (180, 180))

    chequear("existe el service worker",
             os.path.isfile(os.path.join(web, "sw.js")))

    with open(os.path.join(web, "index.html"), encoding="utf-8") as f:
        html = f.read()
    chequear("el HTML enlaza el manifest",
             'rel="manifest"' in html and "manifest.webmanifest" in html)
    chequear("el HTML declara theme-color", 'name="theme-color"' in html)
    chequear("el HTML tiene el ícono de iOS", "apple-touch-icon" in html)
    chequear("el HTML tiene botón de compartir", 'id="compartir"' in html)
    chequear("el HTML tiene botón de instalar", 'id="instalar"' in html)

    with open(os.path.join(web, "app.js"), encoding="utf-8") as f:
        js = f.read()
    chequear("el JS registra el service worker", "sw.js" in js)
    chequear("el JS sabe compartir por WhatsApp", "wa.me" in js)


def prueba_notas():
    print("Notas: filtro de relevancia")
    casos = [
        ("Pesca de corvinas en Berisso", "", "Perfil", True),
        ("Malecones de Berisso: arrancó la temporada", "", "Perfil", True),
        ("Ensenada, epicentro de violencia contra sector pesquero", "", "N+",
         False),
        ("Cristian Medina: en Berisso hay 55 mil personas endeudadas", "",
         "Berisso Ciudad", False),
        ("Desfile de luces de embarcaciones en Ensenada, BC", "", "N+", False),
        ("Crónica Pesca: el pique de la semana", "", "Crónica", True),
        ("Partido de fútbol en La Plata", "", "El Día", False),
    ]
    for titulo, desc, medio, esperado in casos:
        obtenido = notas._es_de_pesca(titulo, desc, medio)
        chequear('"%s"' % titulo[:44], obtenido == esperado,
                 "esperaba %s" % esperado)


def prueba_util():
    print("Utilidades")
    chequear("rumbo 0 = N", util.rumbo(0) == "N")
    chequear("rumbo 90 = E", util.rumbo(90) == "E")
    chequear("rumbo 270 = O", util.rumbo(270) == "O")
    chequear("dirección relativa: viento del agua = +1",
             abs(util.direccion_relativa(45, config.RUMBO_AGUA) - 1) < 1e-6)
    chequear("dirección relativa: viento de la costa = -1",
             abs(util.direccion_relativa(225, config.RUMBO_AGUA) + 1) < 1e-6)


def prueba_estatico():
    """La app tiene que andar también publicada como sitio estático.

    GitHub Pages la sirve en una subcarpeta (/Pesca/), así que ninguna ruta
    puede ser absoluta y los datos salen de datos.json, no de /api/datos.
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
             all(not i["src"].startswith("/") for i in manifiesto.get("icons", [])))

    with open(os.path.join(web, "index.html"), encoding="utf-8") as f:
        html = f.read()
    absolutas = re.findall(r'(?:href|src)="(/[^"]*)"', html)
    chequear("el HTML no tiene rutas absolutas", not absolutas, ", ".join(absolutas))

    with open(os.path.join(web, "app.js"), encoding="utf-8") as f:
        js = f.read()
    chequear("la app pide los datos con ruta relativa",
             'fetch("api/datos"' in js)
    chequear("la app sabe caer en datos.json", '"datos.json"' in js)
    chequear("la app guarda una copia local", "localStorage" in js)

    with open(os.path.join(web, "sw.js"), encoding="utf-8") as f:
        sw = f.read()
    chequear("el service worker resuelve su base", "location.href" in sw)
    chequear("el service worker conoce datos.json", "datos.json" in sw)

    ruta_workflow = os.path.join(config.RAIZ, ".github", "workflows", "datos.yml")
    chequear("existe la tarea automática", os.path.isfile(ruta_workflow))
    if os.path.isfile(ruta_workflow):
        with open(ruta_workflow, encoding="utf-8") as f:
            flujo = f.read()
        chequear("la tarea corre cada 30 minutos", "*/30 * * * *" in flujo)
        chequear("la tarea arma datos.json", "construir_datos.py" in flujo)
        chequear("la tarea puede escribir en el repo", "contents: write" in flujo)

    chequear("existe el generador de datos",
             os.path.isfile(os.path.join(config.RAIZ, "herramientas",
                                         "construir_datos.py")))

    ruta_datos = os.path.join(web, "datos.json")
    chequear("hay datos publicados", os.path.isfile(ruta_datos))
    if os.path.isfile(ruta_datos):
        with open(ruta_datos, encoding="utf-8") as f:
            datos = json.load(f)
        for clave in ("ahora", "clima", "marea", "luna", "pique", "notas",
                      "generado"):
            chequear("los datos traen %s" % clave, clave in datos)
        chequear("los datos traen días de marea",
                 bool((datos.get("marea") or {}).get("dias")))


def main():
    print("Pruebas del tablero de pesca\n")
    prueba_astronomia()
    prueba_mareas()
    prueba_pique()
    prueba_especies()
    prueba_dias()
    prueba_pwa()
    prueba_estatico()
    prueba_notas()
    prueba_util()
    print("")
    if fallas:
        print("%d falla(s): %s" % (len(fallas), ", ".join(fallas)))
        return 1
    print("Todo en orden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())