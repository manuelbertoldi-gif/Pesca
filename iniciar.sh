#!/bin/sh
# Arranca el tablero de pesca y abre el navegador.
cd "$(dirname "$0")" || exit 1
exec python3 servidor.py --abrir "$@"
