"""UF (sigla) de um ponto, pela malha estadual do IBGE guardada em data/ibge-malha-uf.geojson.

Usada so quando a fonte nao diz a UF (radar do OpenStreetMap sem a UF da consulta). Ponto dentro de um
poligono (ray casting); fora de todos (mar, malha simplificada demais perto da divisa) = None, nunca chute.
Malha: IBGE, qualidade "intermediaria" (simplificada; divisas com erro de alguns km). Somente stdlib.
"""
import json
import os

UF_BY_CODE = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
    "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL", "28": "SE", "29": "BA",
    "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR", "42": "SC", "43": "RS",
    "50": "MS", "51": "MT", "52": "GO", "53": "DF",
}
UFS = tuple(sorted(UF_BY_CODE.values()))
DEFAULT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "ibge-malha-uf.geojson")


def _ring_contains(ring, lon, lat):
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


class UfLookup:
    def __init__(self, geojson):
        self.areas = []  # (uf, bbox, [poligonos]) ; poligono = [anel_externo, *buracos]
        for feature in geojson["features"]:
            uf = UF_BY_CODE[feature["properties"]["codarea"]]
            geometry = feature["geometry"]
            polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
            xs = [p[0] for poly in polygons for p in poly[0]]
            ys = [p[1] for poly in polygons for p in poly[0]]
            self.areas.append((uf, (min(xs), min(ys), max(xs), max(ys)), polygons))

    @classmethod
    def load(cls, path=DEFAULT_PATH):
        with open(path, encoding="utf-8") as handle:
            return cls(json.load(handle))

    def uf_of(self, lat, lon):
        for uf, (x0, y0, x1, y1), polygons in self.areas:
            if not (x0 <= lon <= x1 and y0 <= lat <= y1):
                continue
            for poly in polygons:
                if _ring_contains(poly[0], lon, lat) and not any(_ring_contains(h, lon, lat) for h in poly[1:]):
                    return uf
        return None
