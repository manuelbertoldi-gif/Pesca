#!/bin/sh
# Arranca el tablero de pesca y abre el navegador.
# Queda escuchando en toda la red, así también se abre desde el celular.
cd "$(dirname "$0")" || exit 1
exec python3 servidor.py --abrir "$@"
