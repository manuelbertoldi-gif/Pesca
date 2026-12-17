# -*- coding: utf-8 -*-
"""Arma los datos estáticos de los cuatro puntos en docs/datos/.

El archivo <id>.json trae el tablero completo con la especie por defecto.
El archivo <id>-especies.json trae el pique de todas las especies del punto,
para que el selector de arriba funcione sin servidor.

Lo usa la tarea automática de GitHub (cada 30 minutos) para publicar los datos
como archivos estáticos, sin necesidad de tener un servidor corriendo.

Uso:
    python3 herramientas/construir_datos.py            # los cuatro puntos
    python3 herramientas/construir_datos.py --lugar hinojo
    python3 herramientas/construir_datos.py --sin-forzar   # usa la caché
"""

import argparse
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from pesca import lugares, servicio  # noqa: E402


def _resumen(lugar, datos):
    agua = datos.get("agua") or {}
    estado = agua.get("estado") or {}
    if lugar["tipo"] == "marea":
        detalle = "marea %s m" % estado.get("altura")
    elif lugar["tipo"] == "rio":
        detalle = "caudal %s m³/s" % round(estado.get("caudal") or 0)
    else:
        detalle = "nivel %s%% · batido %s%%" % (estado.get("nivel"),
                                                estado.get("batido"))
    pique = (datos.get("pique") or {}).get("ahora") or {}
    return "%s · pique %s/100 · %d notas · %s" % (
        lugar["tipo"], pique.get("puntaje"), len((datos.get("notas") or {})
                                                .get("notas") or []), detalle)


def main():
    ap = argparse.ArgumentParser(
        description="Armar los datos estáticos de los puntos de pesca")
    ap.add_argument("--lugar", help="un solo lugar (id), por defecto todos")
    ap.add_argument("--sin-forzar", action="store_true",
                    help="usar la caché en vez de pedir todo de nuevo")
    args = ap.parse_args()

    if args.lugar and not lugares.existe(args.lugar):
        print("No existe el lugar %r. Los que hay: %s"
              % (args.lugar, ", ".join(lugares.ORDEN)))
        return 2

    elegidos = ([lugares.obtener(args.lugar)] if args.lugar
                else lugares.lista())
    destino_base = os.path.join(RAIZ, "docs", "datos")
    os.makedirs(destino_base, exist_ok=True)

    fallas = 0
    for lugar in elegidos:
        try:
            datos = servicio.construir(
                lugar["id"], forzar=not args.sin_forzar, variantes=True)
            piques = datos.pop("piques_especies", {})
        except Exception as e:  # noqa: BLE001 - un punto no debe tumbar al resto
            print("%-12s FALLA: %s" % (lugar["corto"], e))
            fallas += 1
            continue

        # El archivo principal queda con la especie por defecto; el de
        # variantes trae el pique de todas las especies del lugar para que el
        # selector funcione también en GitHub Pages.
        datos["_estatico"] = True
        destino = os.path.join(destino_base, "%s.json" % lugar["id"])
        with open(destino, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))
        tam = os.path.getsize(destino) / 1024.0

        destino_var = os.path.join(destino_base,
                                   "%s-especies.json" % lugar["id"])
        with open(destino_var, "w", encoding="utf-8") as f:
            json.dump({
                "_estatico": True,
                "generado": datos.get("generado"),
                "especies": piques,
            }, f, ensure_ascii=False, separators=(",", ":"))
        tam_var = os.path.getsize(destino_var) / 1024.0

        print("%-12s %5.0f KB + %4.0f KB (%d especies)  %s"
              % (lugar["corto"], tam, tam_var, len(piques),
                 _resumen(lugar, datos)))
        if datos.get("errores"):
            print("             avisos: %s"
                  % "; ".join(datos["errores"])[:300])

    # Si falló más de la mitad es un problema de fondo (no de una fuente).
    if fallas and fallas * 2 > len(elegidos):
        print("Fallaron %d de %d puntos" % (fallas, len(elegidos)))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())