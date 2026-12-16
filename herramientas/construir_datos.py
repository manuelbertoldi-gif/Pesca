# -*- coding: utf-8 -*-
"""Arma docs/datos.json con el estado del tablero.

Lo usa la tarea automática de GitHub (cada 30 minutos) para publicar los datos
como archivo estático, sin necesidad de tener un servidor corriendo.

Uso:
    python3 herramientas/construir_datos.py
"""

import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from pesca import servicio  # noqa: E402


def main():
    datos = servicio.construir(forzar=True)
    destino = os.path.join(RAIZ, "docs", "datos.json")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))

    m = datos.get("marea", {})
    print("datos.json escrito: %d días de marea (%s), pique %s, %d notas"
          % (len(m.get("dias") or {}), m.get("origen"),
             datos["pique"]["ahora"]["puntaje"], len(datos["notas"]["notas"])))
    if datos.get("errores"):
        print("avisos: %s" % "; ".join(datos["errores"]))


if __name__ == "__main__":
    main()