# -*- coding: utf-8 -*-
"""Trae la tabla oficial de mareas y la deja guardada en el proyecto.

Una descarga trae ~30 días de pleamares y bajamares. Guardarla sirve para que
la versión publicada siga mostrando la tabla del puerto aunque la tarea
automática no pueda leer la fuente desde Internet.

Conviene correrlo cada dos o tres semanas, desde una conexión común:

    python3 herramientas/traer_mareas.py
"""

import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from pesca import lugares, mareas, util  # noqa: E402


def main():
    alcanzados = 0
    for lugar_id in lugares.ORDEN:
        lugar = lugares.obtener(lugar_id)
        if not lugar.get("marea"):
            continue
        tz = util.zona(lugar["tz"])
        estacion = lugar["marea"]["estacion"]
        print("Bajando la tabla de mareas de %s…" % estacion)
        try:
            html = util.http_get(lugar["marea"]["url"], timeout=30)
            eventos = mareas.parsear(html, tz)
        except Exception as e:  # noqa: BLE001
            print("  no se pudo: %s" % e)
            continue
        ruta = mareas.guardar_oficial(lugar, eventos)
        primero, ultimo = eventos[0]["t"], eventos[-1]["t"]
        print("  %d extremos: del %s al %s"
              % (len(eventos), primero.strftime("%d/%m %H:%M"),
                 ultimo.strftime("%d/%m %H:%M")))
        print("  archivo: %s" % os.path.relpath(ruta, RAIZ))
        alcanzados += 1

    if not alcanzados:
        print("No se pudo traer ninguna tabla.")
        return 1
    return 0


if __name__ == "__main__":
    main()