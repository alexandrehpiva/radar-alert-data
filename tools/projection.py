"""Projecao Transversa de Mercator (inversa e direta) em stdlib, para fontes que publicam UTM em metros.

Serie de Kruger (4a ordem em n; erro de milimetros no Brasil). Elipsoide GRS80/WGS84 (SIRGAS 2000 e
WGS84 diferem menos de 1 m no Brasil, desprezivel para aviso de radar). Funcoes puras.
"""
import math

WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563


def utm_params(zone, south=True):
    """Parametros do fuso UTM (SIRGAS 2000 / UTM, EPSG:319xx no hemisferio sul)."""
    return {"k0": 0.9996, "lon0": -183.0 + 6.0 * zone, "fe": 500000.0, "fn": 10000000.0 if south else 0.0}


def _consts():
    n = WGS84_F / (2.0 - WGS84_F)
    a_hat = WGS84_A / (1.0 + n) * (1.0 + n ** 2 / 4.0 + n ** 4 / 64.0)
    alpha = (n / 2 - 2 * n ** 2 / 3 + 5 * n ** 3 / 16 + 41 * n ** 4 / 180,
             13 * n ** 2 / 48 - 3 * n ** 3 / 5 + 557 * n ** 4 / 1440,
             61 * n ** 3 / 240 - 103 * n ** 4 / 140,
             49561 * n ** 4 / 161280)
    beta = (n / 2 - 2 * n ** 2 / 3 + 37 * n ** 3 / 96 - n ** 4 / 360,
            n ** 2 / 48 + n ** 3 / 15 - 437 * n ** 4 / 1440,
            17 * n ** 3 / 480 - 37 * n ** 4 / 840,
            4397 * n ** 4 / 161280)
    delta = (2 * n - 2 * n ** 2 / 3 - 2 * n ** 3 + 116 * n ** 4 / 45,
             7 * n ** 2 / 3 - 8 * n ** 3 / 5 - 227 * n ** 4 / 45,
             56 * n ** 3 / 15 - 136 * n ** 4 / 35,
             4279 * n ** 4 / 630)
    return n, a_hat, alpha, beta, delta


def to_latlon(x, y, params):
    """(x, y) em metros -> (lat, lon) em graus."""
    n, a_hat, _alpha, beta, delta = _consts()
    xi = (y - params["fn"]) / (params["k0"] * a_hat)
    eta = (x - params["fe"]) / (params["k0"] * a_hat)
    xi_p = xi - sum(b * math.sin(2 * (j + 1) * xi) * math.cosh(2 * (j + 1) * eta) for j, b in enumerate(beta))
    eta_p = eta - sum(b * math.cos(2 * (j + 1) * xi) * math.sinh(2 * (j + 1) * eta) for j, b in enumerate(beta))
    chi = math.asin(math.sin(xi_p) / math.cosh(eta_p))
    lat = chi + sum(d * math.sin(2 * (j + 1) * chi) for j, d in enumerate(delta))
    lon = math.radians(params["lon0"]) + math.atan2(math.sinh(eta_p), math.cos(xi_p))
    return math.degrees(lat), math.degrees(lon)


def from_latlon(lat, lon, params):
    """(lat, lon) em graus -> (x, y) em metros (usada nos testes e para conferir a inversa)."""
    n, a_hat, alpha, _beta, _delta = _consts()
    phi, dlam = math.radians(lat), math.radians(lon - params["lon0"])
    c = 2.0 * math.sqrt(n) / (1.0 + n)
    t = math.sinh(math.atanh(math.sin(phi)) - c * math.atanh(c * math.sin(phi)))
    xi_p = math.atan2(t, math.cos(dlam))
    eta_p = math.atanh(math.sin(dlam) / math.sqrt(1.0 + t * t))
    x = params["fe"] + params["k0"] * a_hat * (
        eta_p + sum(a * math.cos(2 * (j + 1) * xi_p) * math.sinh(2 * (j + 1) * eta_p) for j, a in enumerate(alpha)))
    y = params["fn"] + params["k0"] * a_hat * (
        xi_p + sum(a * math.sin(2 * (j + 1) * xi_p) * math.cosh(2 * (j + 1) * eta_p) for j, a in enumerate(alpha)))
    return x, y
