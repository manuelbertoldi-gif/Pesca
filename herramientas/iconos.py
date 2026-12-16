#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Genera los íconos de la app (PNG) en docs/iconos/.

Se corre una sola vez con un Python que tenga Pillow:
    python3 herramientas/iconos.py

La app en sí no necesita Pillow: los PNG quedan versionados en el repo.
"""

import math
import os

from PIL import Image, ImageDraw

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SALIDA = os.path.join(RAIZ, "docs", "iconos")
ESCALA = 4  # supersampling para bordes suaves

FONDO_ARRIBA = (7, 19, 32)
FONDO_ABAJO = (16, 51, 74)
Pez = (63, 184, 224)
PEZ_CLARO = (160, 224, 245)
LUNA = (232, 241, 248)
OJO = (7, 19, 32)


def _fondo(lado):
    """Degradado vertical con un resplandor arriba a la derecha."""
    img = Image.new("RGB", (lado, lado), FONDO_ARRIBA)
    px = img.load()
    for y in range(lado):
        t = y / max(1, lado - 1)
        t = t ** 0.85
        r = int(FONDO_ARRIBA[0] + (FONDO_ABAJO[0] - FONDO_ARRIBA[0]) * t)
        g = int(FONDO_ARRIBA[1] + (FONDO_ABAJO[1] - FONDO_ARRIBA[1]) * t)
        b = int(FONDO_ARRIBA[2] + (FONDO_ABAJO[2] - FONDO_ARRIBA[2]) * t)
        for x in range(lado):
            px[x, y] = (r, g, b)

    brillo = Image.new("L", (lado, lado), 0)
    db = ImageDraw.Draw(brillo)
    radio = lado * 0.75
    db.ellipse([lado * 0.55 - radio, -radio * 0.75,
                lado * 0.55 + radio, radio * 0.62], fill=70)
    brillo = brillo.filter(__import__("PIL.ImageFilter").ImageFilter.GaussianBlur(lado * 0.12))
    capa = Image.new("RGB", (lado, lado), (40, 110, 150))
    img = Image.composite(capa, img, brillo.point(lambda v: v))
    return img


def _pez(d, lado, escala=1.0, dx=0.0, dy=0.0):
    """Silueta de pez apuntando a la derecha, centrada."""
    R = lado * 0.205 * escala
    # La cola llega más lejos que la cabeza: corro el centro a la derecha
    # para que la silueta quede centrada y no se corte contra el borde.
    c = lado / 2 + dx + R * 0.30
    y0 = lado / 2 + dy

    cuerpo = []
    for i in range(61):
        t = -1 + 2 * i / 60
        x = c + t * R * 1.55
        alto = R * 0.92 * math.sqrt(max(0.0, 1 - t * t)) * (1 - 0.12 * max(0.0, t))
        cuerpo.append((x, y0 - alto))
    for i in range(61):
        t = 1 - 2 * i / 60
        x = c + t * R * 1.55
        alto = R * 0.92 * math.sqrt(max(0.0, 1 - t * t)) * (1 - 0.12 * max(0.0, t))
        cuerpo.append((x, y0 + alto))

    cola = [
        (c - R * 1.5, y0),
        (c - R * 2.15, y0 - R * 0.78),
        (c - R * 1.95, y0),
        (c - R * 2.15, y0 + R * 0.78),
    ]
    d.polygon(cola, fill=Pez)
    d.polygon(cuerpo, fill=Pez)

    # Lomo más claro, para que no quede chato
    lomo = [(x, y) for (x, y) in cuerpo[:61]]
    d.line(lomo, fill=PEZ_CLARO, width=max(2, int(lado * 0.012 * escala)))

    # Ojo
    ojo = (c + R * 0.72, y0 - R * 0.18)
    r_ojo = R * 0.13
    d.ellipse([ojo[0] - r_ojo, ojo[1] - r_ojo,
               ojo[0] + r_ojo, ojo[1] + r_ojo], fill=OJO)


def _luna(d, lado, escala=1.0):
    r = lado * 0.13 * escala
    cx, cy = lado * 0.745, lado * 0.245
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=LUNA)


def _ondas(d, lado, escala=1.0, dy=0.0):
    ancho = max(2, int(lado * 0.016 * escala))
    for fila, color in enumerate((PEZ_CLARO, Pez)):
        base = lado * (0.775 + fila * 0.075) + dy
        puntos = []
        for i in range(81):
            t = i / 80
            x = lado * 0.14 + t * lado * 0.72
            y = base + math.sin(t * math.pi * 3 + fila) * lado * 0.028
            puntos.append((x, y))
        d.line(puntos, fill=color, width=ancho, joint="curve")


def dibujar(lado, maskable=False):
    lado_s = lado * ESCALA
    img = _fondo(lado_s).convert("RGBA")
    d = ImageDraw.Draw(img)
    # En maskable el contenido va más chico: los bordes se recortan en círculo
    escala = 0.78 if maskable else 1.0
    _luna(d, lado_s, escala)
    _pez(d, lado_s, escala, dy=lado_s * 0.02)
    _ondas(d, lado_s, escala, dy=lado_s * 0.02)
    return img.resize((lado, lado), Image.LANCZOS)


def main():
    os.makedirs(SALIDA, exist_ok=True)
    salidas = [
        ("icono-192.png", 192, False),
        ("icono-512.png", 512, False),
        ("icono-maskable-512.png", 512, True),
        ("apple-touch-icon-180.png", 180, False),
        ("favicon-32.png", 32, False),
    ]
    for nombre, lado, maskable in salidas:
        img = dibujar(lado, maskable)
        if nombre.startswith("apple"):
            # iOS no respeta transparencia: fondo opaco
            plano = Image.new("RGB", img.size, FONDO_ARRIBA)
            plano.paste(img, mask=img.split()[3])
            img = plano
        img.save(os.path.join(SALIDA, nombre), optimize=True)
        print("  %-28s %dx%d" % (nombre, lado, lado))


if __name__ == "__main__":
    main()
