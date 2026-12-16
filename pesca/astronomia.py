# -*- coding: utf-8 -*-
"""Astronomía de la luna y el sol.

- Fase lunar (edad, iluminación, nombre) con series de Meeus.
- Salida y puesta de luna y sol, tránsito y paso por el nadir.
- Períodos solunares (mayores y menores) al estilo Alden Knight.

Precisión esperada: fase < 0.5 %, horas de salida/puesta ±3 minutos.
No hace falta más para decidir una salida de pesca.
"""

import math
from datetime import datetime, timedelta, timezone

from .util import a_grad, a_rad, norm360

# ---------------------------------------------------------------------------
# Tiempo
# ---------------------------------------------------------------------------

def juliano(dt_utc):
    """Día juliano a partir de un datetime (si tiene zona, se pasa a UTC)."""
    if dt_utc.tzinfo is not None:
        dt_utc = dt_utc.astimezone(timezone.utc)
    y, m = dt_utc.year, dt_utc.month
    d = (dt_utc.day + dt_utc.hour / 24.0 + dt_utc.minute / 1440.0
         + dt_utc.second / 86400.0 + dt_utc.microsecond / 86400e6)
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return (math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1))
            + d + b - 1524.5)


def siglos(jd):
    return (jd - 2451545.0) / 36525.0


# ---------------------------------------------------------------------------
# Posiciones
# ---------------------------------------------------------------------------

def _oblicuidad(T):
    return 23.439291 - 0.0130042 * T - 1.64e-7 * T * T + 5.04e-7 * T ** 3


# Términos principales de la longitud y la distancia (Meeus, tabla 47.A).
# (D, M, M', F, coef_l * 1e-6 grados, coef_r * 1e-3 km)
_TERMINOS_LR = [
    (0, 0, 1, 0, 6288774, -20905355),
    (2, 0, -1, 0, 1274027, -3699111),
    (2, 0, 0, 0, 658314, -2955968),
    (0, 0, 2, 0, 213618, -569925),
    (0, 1, 0, 0, -185116, 48888),
    (0, 0, 0, 2, -114332, -3149),
    (2, 0, -2, 0, 58793, 246158),
    (2, -1, -1, 0, 57066, -152138),
    (2, 0, 1, 0, 53322, -170733),
    (2, -1, 0, 0, 45758, -204586),
    (0, 1, -1, 0, -40923, -129620),
    (1, 0, 0, 0, -34720, 108743),
    (0, 1, 1, 0, -30383, 104755),
    (2, 0, 0, -2, 15327, 10321),
    (0, 0, 1, 2, -12528, 0),
    (0, 0, 1, -2, 10980, 79661),
    (4, 0, -1, 0, 10675, -34782),
    (0, 0, 3, 0, 10034, -23210),
    (4, 0, -2, 0, 8548, -21636),
    (2, 1, -1, 0, -7888, 24208),
    (2, 1, 0, 0, -6766, 30824),
    (1, 0, -1, 0, -5163, -8379),
    (1, 1, 0, 0, 4987, -16675),
    (2, -1, 1, 0, 4036, -12831),
    (2, 0, 2, 0, 3994, -10445),
    (4, 0, 0, 0, 3861, -11650),
    (2, 0, -3, 0, 3665, 14403),
    (0, 1, 2, 0, -2689, -7003),
    (2, 0, -1, 2, -2602, 0),
    (2, -1, -2, 0, 2390, 10056),
    (1, 0, 1, 0, -2348, 6322),
    (2, -2, 0, 0, 2236, -9884),
    (0, 1, -2, 0, -2120, 5751),
    (0, 2, 0, 0, -2069, 0),
    (2, -2, -1, 0, 2048, -4950),
    (2, 0, 1, -2, -1773, 4130),
    (2, 0, 0, 2, -1595, 0),
    (4, -1, -1, 0, 1215, -3958),
    (0, 0, 2, 2, -1110, 0),
    (3, 0, -1, 0, -892, 3258),
    (2, 1, 1, 0, -810, 2616),
    (4, -1, -2, 0, 759, -1897),
    (0, 2, -1, 0, -713, -2117),
    (2, 2, -1, 0, -700, 2354),
    (2, 1, -2, 0, 691, 0),
    (2, -1, 0, -2, 596, 0),
    (4, 0, 1, 0, 549, -1423),
    (0, 0, 4, 0, 537, -1117),
    (4, -1, 0, 0, 520, -1571),
    (1, 0, -2, 0, -487, -1739),
    (2, 1, 0, -2, -399, 0),
    (0, 0, 2, -2, -381, -4421),
    (1, 1, 1, 0, 351, 0),
    (3, 0, -2, 0, -340, 0),
    (4, 0, -3, 0, 330, 0),
    (2, -1, 2, 0, 327, 0),
    (0, 2, 1, 0, -323, 1165),
    (1, 1, -1, 0, 299, 0),
    (2, 0, 3, 0, 294, 0),
]

# Términos de la latitud (tabla 47.B).
_TERMINOS_B = [
    (0, 0, 0, 1, 5128122),
    (0, 0, 1, 1, 280602),
    (0, 0, 1, -1, 277693),
    (2, 0, 0, -1, 173237),
    (2, 0, -1, 1, 55413),
    (2, 0, -1, -1, 46271),
    (2, 0, 0, 1, 32573),
    (0, 0, 2, 1, 17198),
    (2, 0, 1, -1, 9266),
    (0, 0, 2, -1, 8822),
    (2, -1, 0, -1, 8216),
    (2, 0, -2, -1, 4324),
    (2, 0, 1, 1, 4200),
    (2, 1, 0, -1, -3359),
    (2, -1, -1, 1, 2463),
    (2, -1, 0, 1, 2211),
    (2, -1, -1, -1, 2065),
    (0, 1, -1, -1, -1870),
    (4, 0, -1, -1, 1828),
    (0, 1, 0, 1, -1794),
    (0, 0, 0, 3, -1749),
    (0, 1, -1, 1, -1565),
    (1, 0, 0, 1, -1491),
    (0, 1, 1, 1, -1475),
    (0, 1, 1, -1, -1410),
    (0, 1, 0, -1, -1344),
    (1, 0, 0, -1, -1335),
    (0, 0, 3, 1, 1107),
    (4, 0, 0, -1, 1021),
    (4, 0, -1, 1, 833),
    (0, 0, 1, -3, 777),
    (4, 0, -2, 1, 671),
    (2, 0, 0, -3, 607),
    (2, 0, 2, -1, 596),
    (2, -1, 1, -1, 491),
    (2, 0, -2, 1, -451),
    (0, 0, 3, -1, 439),
    (2, 0, 2, 1, 422),
    (2, 0, -3, -1, 421),
    (2, 1, -1, 1, -366),
    (2, 1, 0, 1, -351),
    (4, 0, 0, 1, 331),
    (2, -1, 1, 1, 315),
    (2, -2, 0, -1, 302),
    (0, 0, 1, 3, -283),
    (2, 1, 1, -1, -229),
    (1, 1, 0, -1, 223),
    (1, 1, 0, 1, 223),
    (0, 1, -2, -1, -220),
    (2, 1, -1, -1, -220),
    (1, 0, 1, 1, -185),
    (2, -1, -2, -1, 181),
    (0, 1, 2, 1, -177),
    (4, 0, -2, -1, 176),
    (4, -1, -1, -1, 166),
    (1, 0, 1, -1, -164),
    (4, 0, 1, -1, 132),
    (1, 0, -1, -1, -119),
    (4, -1, 0, -1, 115),
    (2, -2, 0, 1, 107),
]


def posicion_luna(jd):
    """Longitud y latitud eclípticas (grados) y distancia (km)."""
    T = siglos(jd)
    lp = norm360(218.3164477 + 481267.88123421 * T - 0.0015786 * T ** 2
                 + T ** 3 / 538841.0 - T ** 4 / 65194000.0)
    d = norm360(297.8501921 + 445267.1114034 * T - 0.0018819 * T ** 2
                + T ** 3 / 545868.0 - T ** 4 / 113065000.0)
    m = norm360(357.5291092 + 35999.0502909 * T - 0.0001536 * T ** 2
                + T ** 3 / 24490000.0)
    mp = norm360(134.9633964 + 477198.8675055 * T + 0.0087414 * T ** 2
                 + T ** 3 / 69699.0 - T ** 4 / 14712000.0)
    f = norm360(93.2720950 + 483202.0175233 * T - 0.0036539 * T ** 2
                - T ** 3 / 3526000.0 + T ** 4 / 863310000.0)
    a1 = norm360(119.75 + 131.849 * T)
    a2 = norm360(53.09 + 479264.290 * T)
    a3 = norm360(313.45 + 481266.484 * T)
    e = 1.0 - 0.002516 * T - 0.0000074 * T ** 2

    sl = sr = sb = 0.0
    for (dd, mm, mmp, ff, cl, cr) in _TERMINOS_LR:
        arg = a_rad(dd * d + mm * m + mmp * mp + ff * f)
        ecc = e ** abs(mm)
        sl += cl * ecc * math.sin(arg)
        sr += cr * ecc * math.cos(arg)
    for (dd, mm, mmp, ff, cb) in _TERMINOS_B:
        arg = a_rad(dd * d + mm * m + mmp * mp + ff * f)
        ecc = e ** abs(mm)
        sb += cb * ecc * math.sin(arg)

    sl += 3958.0 * math.sin(a_rad(a1)) + 1962.0 * math.sin(a_rad(lp - f)) \
        + 318.0 * math.sin(a_rad(a2))
    sb += (-2235.0 * math.sin(a_rad(lp)) + 382.0 * math.sin(a_rad(a3))
           + 175.0 * math.sin(a_rad(a1 - f)) + 175.0 * math.sin(a_rad(a1 + f))
           + 127.0 * math.sin(a_rad(lp - mp))
           - 115.0 * math.sin(a_rad(lp + mp)))

    lon = norm360(lp + sl / 1e6)
    lat = sb / 1e6
    dist = 385000.56 + sr / 1000.0
    return lon, lat, dist


def posicion_sol(jd):
    """Longitud eclíptica aparente (grados) y distancia (UA)."""
    T = siglos(jd)
    l0 = norm360(280.46646 + 36000.76983 * T + 0.0003032 * T ** 2)
    m = norm360(357.52911 + 35999.05029 * T - 0.0001537 * T ** 2)
    e = 0.016708634 - 0.000042037 * T - 0.0000001267 * T ** 2
    c = ((1.914602 - 0.004817 * T - 0.000014 * T ** 2) * math.sin(a_rad(m))
         + (0.019993 - 0.000101 * T) * math.sin(a_rad(2 * m))
         + 0.000289 * math.sin(a_rad(3 * m)))
    v = l0 + c
    omega = 125.04 - 1934.136 * T
    aparente = v - 0.00569 - 0.00478 * math.sin(a_rad(omega))
    r = 1.000001018 * (1 - e * e) / (1 + e * math.cos(a_rad(v - 102.93735)))
    return norm360(aparente), r


def _ecliptica_a_ecuatorial(lon, lat, jd):
    T = siglos(jd)
    eps = a_rad(_oblicuidad(T))
    lam = a_rad(lon)
    bet = a_rad(lat)
    ra = math.atan2(math.sin(lam) * math.cos(eps) - math.tan(bet) * math.sin(eps),
                    math.cos(lam))
    dec = math.asin(math.sin(bet) * math.cos(eps)
                    + math.cos(bet) * math.sin(eps) * math.sin(lam))
    return norm360(a_grad(ra)), a_grad(dec)


def _tiempo_sideral(jd, lon_grados):
    T = siglos(jd)
    g = (280.46061837 + 360.98564736629 * (jd - 2451545.0)
         + 0.000387933 * T ** 2 - T ** 3 / 38710000.0)
    return norm360(g + lon_grados)


def altura_objeto(ra, dec, jd, lat_obs, lon_obs):
    """Altura sobre el horizonte (grados)."""
    h = norm360(_tiempo_sideral(jd, lon_obs) - ra)
    return a_grad(math.asin(
        math.sin(a_rad(lat_obs)) * math.sin(a_rad(dec))
        + math.cos(a_rad(lat_obs)) * math.cos(a_rad(dec)) * math.cos(a_rad(h))))


def _ra_dec_luna(jd):
    lon, lat, dist = posicion_luna(jd)
    ra, dec = _ecliptica_a_ecuatorial(lon, lat, jd)
    return ra, dec, dist


def _ra_dec_sol(jd):
    lon, _ = posicion_sol(jd)
    ra, dec = _ecliptica_a_ecuatorial(lon, 0.0, jd)
    return ra, dec


def altura_luna(jd, lat_obs, lon_obs):
    ra, dec, dist = _ra_dec_luna(jd)
    return altura_objeto(ra, dec, jd, lat_obs, lon_obs), dist


def altura_sol(jd, lat_obs, lon_obs):
    ra, dec = _ra_dec_sol(jd)
    return altura_objeto(ra, dec, jd, lat_obs, lon_obs)


# ---------------------------------------------------------------------------
# Fase
# ---------------------------------------------------------------------------

_NOMBRES_FASE = [
    (0.0, "Luna nueva"),
    (22.5, "Luna creciente"),
    (67.5, "Cuarto creciente"),
    (112.5, "Gibosa creciente"),
    (157.5, "Luna llena"),
    (202.5, "Gibosa menguante"),
    (247.5, "Cuarto menguante"),
    (292.5, "Luna menguante"),
    (337.5, "Luna nueva"),
]


def fase(jd):
    """Fase lunar completa en un instante juliano."""
    lon_m, lat_m, dist = posicion_luna(jd)
    lon_s, r_sol = posicion_sol(jd)

    elong = norm360(lon_m - lon_s)          # 0 = nueva, 180 = llena
    # Ángulo de fase (Meeus 48.2) para la iluminación real.
    psi = math.acos(limitar_cos(
        math.cos(a_rad(lat_m)) * math.cos(a_rad(elong))))
    r = r_sol * 149597870.7
    i = math.atan2(r * math.sin(psi), dist - r * math.cos(psi))
    ilum = (1 + math.cos(i)) / 2.0

    nombre = "Luna nueva"
    for corte, etiqueta in _NOMBRES_FASE:
        if elong >= corte:
            nombre = etiqueta
    edad = elong / 360.0 * 29.530588853
    # +1 en luna nueva o llena (máximo movimiento), -1 en cuartos.
    fuerza = abs(math.cos(a_rad(elong)))

    return {
        "angulo": elong,
        "edad_dias": edad,
        "iluminacion": ilum,
        "nombre": nombre,
        "fuerza": fuerza,
        "creciente": elong < 180.0,
        "distancia_km": dist,
    }


def limitar_cos(x):
    return max(-1.0, min(1.0, x))


# ---------------------------------------------------------------------------
# Eventos del día
# ---------------------------------------------------------------------------

_ALTURA_LUNA = 0.125      # refracción + paralaje medio
_ALTURA_SOL = -0.833      # refracción + semidiámetro


def _buscar_cruces(func, jd0, horas, paso_min=10.0, objetivo=0.0):
    """Busca cruces de func(jd) - objetivo escaneando y bisecando."""
    cruces = []
    n = int(horas * 60 / paso_min)
    jd_prev = jd0
    f_prev = func(jd_prev) - objetivo
    for k in range(1, n + 1):
        jd_cur = jd0 + k * paso_min / 1440.0
        f_cur = func(jd_cur) - objetivo
        if f_prev == 0:
            cruces.append((jd_prev, f_prev, f_cur))
        elif f_prev * f_cur < 0:
            a, b, fa = jd_prev, jd_cur, f_prev
            for _ in range(40):
                mid = (a + b) / 2.0
                fm = func(mid) - objetivo
                if fa * fm <= 0:
                    b = mid
                else:
                    a, fa = mid, fm
            cruces.append(((a + b) / 2.0, f_prev, f_cur))
        jd_prev, f_prev = jd_cur, f_cur
    return cruces


def _extremo(func, jd0, horas, paso_min=4.0):
    """Máximo y mínimo aproximados en una ventana (búsqueda gruesa + fina)."""
    n = int(horas * 60 / paso_min)
    mejor = (None, -1e9)
    peor = (None, 1e9)
    for k in range(n + 1):
        jd = jd0 + k * paso_min / 1440.0
        v = func(jd)
        if v > mejor[1]:
            mejor = (jd, v)
        if v < peor[1]:
            peor = (jd, v)
    def refinar(jd_c, signo):
        a = jd_c - 6.0 / 1440.0
        b = jd_c + 6.0 / 1440.0
        for _ in range(60):
            m1 = a + (b - a) / 3.0
            m2 = b - (b - a) / 3.0
            if signo * func(m1) < signo * func(m2):
                a = m1
            else:
                b = m2
        jd_f = (a + b) / 2.0
        return jd_f, func(jd_f)
    return refinar(mejor[0], 1), refinar(peor[0], -1)


def eventos(media_noche_utc, tz, lat_obs, lon_obs, dias=1):
    """Salida/puesta de luna y sol, tránsito y nadir para N días.

    media_noche_utc: datetime UTC que corresponde a las 00:00 locales del
    primer día.
    """
    salida = []

    for dia in range(dias):
        jd0 = juliano(media_noche_utc + timedelta(days=dia))
        base_local = (media_noche_utc + timedelta(days=dia)).astimezone(tz)

        def a_local(dj):
            seg = (dj - jd0) * 86400.0
            return base_local + timedelta(seconds=seg)

        alt_l = lambda jd: altura_luna(jd, lat_obs, lon_obs)[0]   # noqa: E731
        alt_s = lambda jd: altura_sol(jd, lat_obs, lon_obs)       # noqa: E731

        cruces_l = _buscar_cruces(alt_l, jd0, 24.0, objetivo=_ALTURA_LUNA)
        cruces_s = _buscar_cruces(alt_s, jd0, 24.0, objetivo=_ALTURA_SOL)

        sube_l = [c for c in cruces_l if c[1] < 0 < c[2]]
        baja_l = [c for c in cruces_l if c[1] > 0 > c[2]]
        sube_s = [c for c in cruces_s if c[1] < 0 < c[2]]
        baja_s = [c for c in cruces_s if c[1] > 0 > c[2]]

        (jd_max, _), (jd_min, _) = _extremo(alt_l, jd0, 24.0)

        f = fase(jd0 + 0.5)

        salida.append({
            "fecha": base_local.date().isoformat(),
            "salida_luna": a_local(sube_l[0][0]) if sube_l else None,
            "puesta_luna": a_local(baja_l[0][0]) if baja_l else None,
            "transito_luna": a_local(jd_max),
            "nadir_luna": a_local(jd_min),
            "salida_sol": a_local(sube_s[0][0]) if sube_s else None,
            "puesta_sol": a_local(baja_s[0][0]) if baja_s else None,
            "fase": f,
        })
    return salida


# ---------------------------------------------------------------------------
# Períodos solunares
# ---------------------------------------------------------------------------

def diferencial(jd):
    """Elongación lunar (0 = nueva, 180 = llena)."""
    lon_m, _, _ = posicion_luna(jd)
    lon_s, _ = posicion_sol(jd)
    return norm360(lon_m - lon_s)


def _acum(jd_ini, jd_fin, paso=0.02):
    """Elongación acumulada entre dos instantes (grados, creciente)."""
    total = 0.0
    el_prev = diferencial(jd_ini)
    jd = jd_ini
    while jd < jd_fin - 1e-9:
        jd_sig = min(jd + paso, jd_fin)
        el = diferencial(jd_sig)
        d = el - el_prev
        if d < -180.0:
            d += 360.0
        elif d > 180.0:
            d -= 360.0
        total += d
        jd, el_prev = jd_sig, el
    return total


def _nombre_fase_meta(meta):
    return {0.0: "Luna nueva", 90.0: "Cuarto creciente",
            180.0: "Luna llena", 270.0: "Cuarto menguante"}[meta % 360]


def proximas_fases(jd0, cantidad=4, dias_max=45):
    """Próximas fases principales por delante de jd0 (valores julianos)."""
    paso = 0.25
    muestras = [(jd0, 0.0)]
    el_prev = diferencial(jd0)
    jd = jd0
    while jd - jd0 < dias_max:
        jd += paso
        el = diferencial(jd)
        d = el - el_prev
        if d < -180.0:
            d += 360.0
        elif d > 180.0:
            d -= 360.0
        muestras.append((jd, muestras[-1][1] + d))
        el_prev = el

    # La acumulada arranca en 0, así que el primer objetivo es la distancia
    # hasta el próximo múltiplo de 90 de la elongación absoluta.
    el0 = diferencial(jd0)
    absoluto = (math.floor(el0 / 90.0) + 1) * 90.0
    objetivo = absoluto - el0

    salida = []
    i = 0
    while len(salida) < cantidad:
        while i < len(muestras) - 1 and muestras[i + 1][1] < objetivo:
            i += 1
        if i >= len(muestras) - 1:
            break
        ja, ca = muestras[i]
        a, b = ja, muestras[i + 1][0]
        for _ in range(40):
            m = (a + b) / 2.0
            if ca + _acum(ja, m) < objetivo:
                a = m
            else:
                b = m
        salida.append({"jd": (a + b) / 2.0,
                       "tipo": _nombre_fase_meta(absoluto)})
        objetivo += 90.0
        absoluto += 90.0
    return salida


def periodos_solunares(ev):
    """Períodos mayores (tránsito/nadir) y menores (salida/puesta) del día."""
    periodos = []
    for clave_tipo, etiqueta, dur_h in (
            ("transito_luna", "Período mayor", 2.0),
            ("nadir_luna", "Período mayor", 2.0),
            ("salida_luna", "Período menor", 1.0),
            ("puesta_luna", "Período menor", 1.0)):
        t = ev.get(clave_tipo)
        if t is None:
            continue
        media = timedelta(hours=dur_h / 2.0)
        periodos.append({
            "tipo": "mayor" if dur_h > 1 else "menor",
            "etiqueta": etiqueta,
            "centro": t,
            "inicio": t - media,
            "fin": t + media,
            "causa": {
                "transito_luna": "luna en el cenit",
                "nadir_luna": "luna bajo los pies",
                "salida_luna": "salida de la luna",
                "puesta_luna": "puesta de la luna",
            }[clave_tipo],
        })
    periodos.sort(key=lambda p: p["inicio"])
    return periodos


def fuerza_solunar(instante, periodos):
    """0..1 según si el instante cae en un período mayor o menor."""
    mejor = 0.0
    for p in periodos:
        if p["inicio"] <= instante <= p["fin"]:
            centro = p["centro"]
            ancho = (p["fin"] - p["inicio"]).total_seconds() or 1.0
            cerca = 1.0 - abs((instante - centro).total_seconds()) / (ancho / 2.0)
            base = 1.0 if p["tipo"] == "mayor" else 0.6
            mejor = max(mejor, base * (0.55 + 0.45 * max(0.0, cerca)))
    return mejor


if __name__ == "__main__":
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("America/Argentina/Buenos_Aires")
    ahora = datetime.now(tz)
    jd = juliano(ahora)
    print("JD", jd, "fase", fase(jd))
    evs = eventos(ahora.replace(hour=0, minute=0, second=0, microsecond=0),
                  tz, -34.861, -57.8725, 2)
    for e in evs:
        print(e["fecha"], e["salida_luna"], e["puesta_luna"],
              e["salida_sol"], e["puesta_sol"])