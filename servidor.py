#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Servidor del tablero de pesca (los cuatro puntos).

Uso:
    python3 servidor.py                 # http://127.0.0.1:8765
    python3 servidor.py --host 0.0.0.0  # accesible desde el celular en la LAN
    python3 servidor.py --puerto 9000
"""

import argparse
import errno
import gzip
import json
import mimetypes
import os
import socket
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pesca import config, lugares, servicio

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("image/png", ".png")

# Archivos que no se cachean fuerte: si cambian, se ven al toque
SIN_CACHE = ("/sw.js", "/index.html", "/", "/api/")
CACHE_LARGO = (".png", ".ico", ".woff2")

_CACHE = {}
_CACHE_LOCK = threading.Lock()
_TTL = 120  # segundos


def datos(lugar_id, especie, forzar):
    clave = (lugar_id, especie, _huella_pesos(lugar_id), forzar)
    ahora = time.time()
    with _CACHE_LOCK:
        guardado = _CACHE.get(clave)
        if guardado and ahora - guardado[0] < _TTL:
            return guardado[1], guardado[2]

    pesos = servicio.leer_pesos(lugar_id)
    resultado = servicio.construir(lugar_id=lugar_id, forzar=forzar,
                                   especie=especie, pesos=pesos)

    with _CACHE_LOCK:
        _CACHE.clear()
        _CACHE[clave] = (ahora, resultado, "red")
    return resultado, "red"


def _huella_pesos(lugar_id):
    try:
        return json.dumps(servicio.leer_pesos(lugar_id), sort_keys=True)
    except Exception:  # noqa: BLE001
        return "{}"


class Manejador(BaseHTTPRequestHandler):
    server_version = "TableroPesca/2.0"

    def log_message(self, formato, *args):
        if args and str(args[1]) not in ("200", "304"):
            sys.stderr.write("%s - %s\n" % (self.address_string(),
                                            formato % args))

    # -- respuestas --------------------------------------------------------

    def _comprimir(self, cuerpo, tipo):
        """gzip si el cliente lo acepta y el archivo es de texto."""
        if "gzip" not in (self.headers.get("Accept-Encoding") or ""):
            return cuerpo, False
        if not (tipo.startswith("text/") or "json" in tipo or
                "javascript" in tipo or tipo == "image/svg+xml"):
            return cuerpo, False
        if len(cuerpo) < 1024:
            return cuerpo, False
        return gzip.compress(cuerpo, 6), True

    def _responder(self, cuerpo, tipo, codigo=200, cache="no-cache",
                   extra=None):
        cuerpo, comprimido = self._comprimir(cuerpo, tipo)
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", cache)
        self.send_header("Vary", "Accept-Encoding")
        if comprimido:
            self.send_header("Content-Encoding", "gzip")
        for clave, valor in (extra or {}).items():
            self.send_header(clave, valor)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(cuerpo)

    def _json(self, objeto, codigo=200):
        cuerpo = json.dumps(objeto, ensure_ascii=False).encode("utf-8")
        self._responder(cuerpo, "application/json; charset=utf-8", codigo,
                        cache="no-store")

    def _error(self, codigo, mensaje):
        self._json({"error": mensaje}, codigo)

    def _lugar(self, consulta):
        """Lugar pedido en la URL (o el primero). Devuelve (lugar, respuesta)."""
        pedido = (consulta.get("lugar") or [None])[0]
        if pedido and not lugares.existe(pedido):
            self._error(404, "no existe el lugar %r; los que hay: %s"
                        % (pedido, ", ".join(lugares.ORDEN)))
            return None, False
        try:
            return lugares.obtener(pedido), True
        except KeyError as e:
            self._error(404, str(e))
            return None, False

    def _archivo(self, ruta):
        base = os.path.realpath(config.DIR_WEB)
        destino = os.path.realpath(os.path.join(base, ruta.lstrip("/")))
        if not destino.startswith(base + os.sep) and destino != base:
            return self._error(403, "fuera de lugar")
        if os.path.isdir(destino):
            destino = os.path.join(destino, "index.html")
        if not os.path.isfile(destino):
            return self._error(404, "no existe")
        tipo = mimetypes.guess_type(destino)[0] or "application/octet-stream"
        if tipo.startswith("text/"):
            tipo += "; charset=utf-8"
        with open(destino, "rb") as f:
            cuerpo = f.read()

        ruta_publica = "/" + os.path.relpath(destino, base).replace(os.sep, "/")
        if ruta_publica.endswith(CACHE_LARGO):
            cache = "public, max-age=604800"
        else:
            cache = "no-cache"

        extra = {}
        if ruta_publica == "/sw.js":
            extra["Service-Worker-Allowed"] = "/"
        self._responder(cuerpo, tipo, cache=cache, extra=extra)

    # -- rutas -------------------------------------------------------------

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        partes = urllib.parse.urlparse(self.path)
        ruta = urllib.parse.unquote(partes.path)
        consulta = urllib.parse.parse_qs(partes.query)

        if ruta in ("/", "/index.html"):
            return self._archivo("index.html")

        if ruta == "/api/lugares":
            return self._json({"lugares": [
                {"id": l["id"], "nombre": l["nombre"], "corto": l["corto"],
                 "menu": l["menu"], "detalle": l["detalle"],
                 "tipo": l["tipo"], "lat": l["lat"], "lon": l["lon"]}
                for l in lugares.lista()]})

        if ruta == "/api/datos":
            lugar, ok = self._lugar(consulta)
            if not ok:
                return
            especie = (consulta.get("especie") or [None])[0]
            forzar = (consulta.get("forzar") or ["0"])[0] in ("1", "true", "si")
            try:
                paquete, origen = datos(lugar["id"], especie, forzar)
            except Exception as e:  # noqa: BLE001
                return self._error(500, "No se pudo armar el tablero: %s" % e)
            paquete["_origen"] = origen
            return self._json(paquete)

        if ruta == "/api/pesos":
            lugar, ok = self._lugar(consulta)
            if not ok:
                return
            return self._json({
                "lugar": lugar["id"],
                "pesos": servicio.pesos_ordenados(
                    lugar, servicio.leer_pesos(lugar["id"])),
                "base": config.PESOS_BASE[lugar["tipo"]],
                "factores": [{"clave": c, "nombre": n}
                             for c, n in lugares.factores(lugar)],
            })

        if ruta == "/api/salud":
            return self._json({"ok": True, "hora": time.time(),
                               "lugares": len(lugares.ORDEN)})

        return self._archivo(ruta)

    def do_POST(self):
        partes = urllib.parse.urlparse(self.path)
        consulta = urllib.parse.parse_qs(partes.query)
        if partes.path != "/api/pesos":
            return self._error(404, "no existe")
        lugar, ok = self._lugar(consulta)
        if not ok:
            return
        try:
            largo = int(self.headers.get("Content-Length") or 0)
            cuerpo = self.rfile.read(min(largo, 65536)).decode("utf-8")
            datos_nuevos = json.loads(cuerpo or "{}")
        except (ValueError, TypeError) as e:
            return self._error(400, "JSON inválido: %s" % e)

        pesos = servicio.guardar_pesos(
            datos_nuevos.get("pesos", datos_nuevos), lugar["id"])
        with _CACHE_LOCK:
            _CACHE.clear()
        return self._json({"ok": True, "lugar": lugar["id"], "pesos": pesos})


def _ip_local():
    """IP de esta computadora en la red local (para abrir desde el celular)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser(description="Tablero de pesca — 4 puntos")
    puerto_env = os.environ.get("PORT")
    ap.add_argument("--puerto", type=int,
                    default=int(puerto_env) if puerto_env else 8765)
    # Escuchamos en toda la red por defecto: si no, el celular no puede
    # conectarse y la app instalada se queda con datos viejos en caché.
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--abrir", action="store_true", help="abrir el navegador")
    args = ap.parse_args()

    try:
        servidor = ThreadingHTTPServer((args.host, args.puerto), Manejador)
    except OSError as e:
        if e.errno == errno.EADDRINUSE:
            print("El puerto %d ya está ocupado por otro servidor."
                  % args.puerto, flush=True)
            print("Cerrá el proceso viejo con:  pkill -f servidor.py",
                  flush=True)
            print("O arrancá en otro puerto:    python3 servidor.py "
                  "--puerto %d" % (args.puerto + 1), flush=True)
            raise SystemExit(1)
        raise
    servidor.daemon_threads = True
    url = "http://%s:%d" % ("127.0.0.1" if args.host in ("0.0.0.0", "")
                            else args.host, args.puerto)
    print("Tablero de pesca — Berisso, Gualeguaychú, Hinojo Grande, Agustina",
          flush=True)
    print("  %s" % url, flush=True)
    if args.host == "0.0.0.0":
        ip = _ip_local()
        if ip:
            print("  en el celular (misma red): http://%s:%d"
                  % (ip, args.puerto), flush=True)
    print("  Ctrl+C para cortar")
    if args.abrir:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nChau")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()