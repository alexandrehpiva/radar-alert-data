#!/usr/bin/env python3
"""Mede, por UF, quanto das vias do OpenStreetMap tem limite de velocidade explicito e quantos radares ha.

Roda sobre extratos .osm.pbf (Geofabrik, por regiao) com o `osmium` (brew/apt install osmium-tool); nao usa a
Overpass (o servidor publico bloqueia/instavel). Somente stdlib.

Uso: python3 -I tools/osm_coverage.py --pbf norte.osm.pbf --pbf sul.osm.pbf --out cobertura-osm.json [--work DIR]

Por UF e por classe de via (motorway, trunk, primary, secondary, tertiary, unclassified, residential; os `_link`
entram na classe da via): quilometros, e quanto tem `maxspeed` numerico ("explicit"), valor implicito marcado
("BR:urban"/"BR:rural", `tagged_implicit`) ou nada ("none"). Contagem de nos `highway=speed_camera` ou
`enforcement=maxspeed|speed_camera|traffic_signals|red_light_camera|average_speed` por UF. A UF de uma via vem do
primeiro ponto dela (malha do IBGE, tools/uf_lookup.py); a via de fronteira vai para uma UF so.
Dados (c) colaboradores do OpenStreetMap, ODbL 1.0.
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uf_lookup  # noqa: E402

CLASSES = ("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential")
KEEP_TAGS = ("highway", "maxspeed", "maxspeed:forward", "maxspeed:backward", "enforcement")
ENFORCEMENT = {"maxspeed", "speed_camera", "traffic_signals", "red_light_camera", "average_speed"}
NUMERIC = re.compile(r"^\s*\d{1,3}(\s*(km/h|kph|mph))?\s*(;\s*\d{1,3}(\s*(km/h|kph|mph))?\s*)*$", re.IGNORECASE)
IMPLICIT = {"br:urban", "br:rural", "urban", "rural"}
# Regioes do Geofabrik e as UFs de cada uma: uma via so conta na regiao do extrato que a UF pertence.
REGION_UFS = {
    "norte": {"AC", "AM", "AP", "PA", "RO", "RR", "TO"},
    "nordeste": {"AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"},
    "centro-oeste": {"DF", "GO", "MS", "MT"},
    "sudeste": {"ES", "MG", "RJ", "SP"},
    "sul": {"PR", "RS", "SC"},
}


def way_class(highway):
    base = highway[:-5] if (highway or "").endswith("_link") else highway
    return base if base in CLASSES else None


def speed_status(tags):
    """'explicit' (algum maxspeed numerico), 'tagged_implicit' (BR:urban etc.) ou 'none'."""
    values = [tags.get(k) for k in ("maxspeed", "maxspeed:forward", "maxspeed:backward") if tags.get(k)]
    if any(NUMERIC.match(v) for v in values):
        return "explicit"
    if any(v.strip().lower() in IMPLICIT for v in values):
        return "tagged_implicit"
    return "none"


def is_camera(tags):
    if tags.get("highway") == "speed_camera":
        return True
    return bool({t.strip().lower() for t in (tags.get("enforcement") or "").split(";")} & ENFORCEMENT)


def length_km(points):
    total = 0.0
    for (lon1, lat1), (lon2, lat2) in zip(points, points[1:]):
        dy = (lat2 - lat1) * 111.32
        dx = (lon2 - lon1) * 111.32 * math.cos(math.radians((lat1 + lat2) / 2))
        total += math.hypot(dx, dy)
    return total


class Stats:
    def __init__(self):
        self.km = {}       # (uf, classe, status) -> km
        self.ways = {}     # (uf, classe, status) -> vias
        self.cameras = {}  # uf -> nos

    def add_way(self, uf, cls, status, km):
        key = (uf, cls, status)
        self.km[key] = self.km.get(key, 0.0) + km
        self.ways[key] = self.ways.get(key, 0) + 1

    def add_camera(self, uf):
        self.cameras[uf] = self.cameras.get(uf, 0) + 1

    def summary(self):
        out = {}
        for uf in sorted({k[0] for k in self.km} | set(self.cameras)):
            classes = {}
            for cls in CLASSES:
                row = {s: round(self.km.get((uf, cls, s), 0.0), 1) for s in ("explicit", "tagged_implicit", "none")}
                total = sum(row.values())
                if total <= 0:
                    continue
                row["km"] = round(total, 1)
                row["ways"] = sum(self.ways.get((uf, cls, s), 0) for s in ("explicit", "tagged_implicit", "none"))
                row["pct_explicit"] = round(100.0 * row["explicit"] / total, 1)
                classes[cls] = row
            total_km = sum(c["km"] for c in classes.values())
            explicit_km = sum(c["explicit"] for c in classes.values())
            out[uf] = {"cameras": self.cameras.get(uf, 0), "km": round(total_km, 1),
                       "pct_explicit": round(100.0 * explicit_km / total_km, 1) if total_km else None,
                       "classes": classes}
        return out


def consume_ways(lines, lookup, allowed_ufs, stats):
    """lines: objetos GeoJSON (LineString) das vias. So conta a via cuja UF (1o ponto) esta em allowed_ufs."""
    for feature in lines:
        props = feature.get("properties") or {}
        cls = way_class(props.get("highway"))
        coords = (feature.get("geometry") or {}).get("coordinates") or []
        if cls is None or len(coords) < 2:
            continue
        uf = lookup.uf_of(coords[0][1], coords[0][0])
        if uf is None or (allowed_ufs and uf not in allowed_ufs):
            continue
        stats.add_way(uf, cls, speed_status(props), length_km(coords))


def consume_cameras(points, lookup, allowed_ufs, stats):
    for feature in points:
        props = feature.get("properties") or {}
        coords = (feature.get("geometry") or {}).get("coordinates") or []
        if len(coords) < 2 or not is_camera(props):
            continue
        uf = lookup.uf_of(coords[1], coords[0])
        if uf is not None and (not allowed_ufs or uf in allowed_ufs):
            stats.add_camera(uf)


def read_geojsonseq(path):
    with open(path, "rb") as handle:
        for line in handle:
            line = line.strip(b"\x1e \n\r")
            if line:
                yield json.loads(line)


def find_osmium():
    found = shutil.which("osmium", path=os.environ.get("PATH", "") + ":/opt/homebrew/bin:/usr/local/bin")
    if not found:
        raise RuntimeError("osmium nao encontrado (brew install osmium-tool / apt install osmium-tool)")
    return found


def export(pbf, work, expression, geometry, name):
    """osmium tags-filter + export (so as tags usadas) para `work/name.geojsonseq`."""
    osm = find_osmium()
    filtered = os.path.join(work, name + ".osm.pbf")
    out = os.path.join(work, name + ".geojsonseq")
    config = os.path.join(work, "export.json")
    with open(config, "w", encoding="utf-8") as handle:
        json.dump({"attributes": {"type": False, "id": False, "version": False, "changeset": False,
                                  "timestamp": False, "uid": False, "user": False, "way_nodes": False},
                   "include_tags": list(KEEP_TAGS), "linear_tags": True, "area_tags": False}, handle)
    subprocess.run([osm, "tags-filter", pbf] + expression + ["-o", filtered, "--overwrite"], check=True)
    subprocess.run([osm, "export", filtered, "-c", config, "-f", "geojsonseq", "--geometry-types=" + geometry,
                    "-o", out, "--overwrite"], check=True)
    os.remove(filtered)
    return out


def region_of(path):
    base = os.path.basename(path).lower()
    for name in REGION_UFS:
        if base.startswith(name):
            return name
    return None


def run(pbfs, work, lookup):
    stats = Stats()
    for pbf in pbfs:
        region = region_of(pbf)
        allowed = REGION_UFS.get(region)
        sub = tempfile.mkdtemp(prefix="cov-", dir=work)
        try:
            ways = export(pbf, sub, ["w/highway=" + ",".join(
                c + s for c in CLASSES for s in ("", "_link") if not (c in ("unclassified", "residential") and s))],
                "linestring", "ways")
            consume_ways(read_geojsonseq(ways), lookup, allowed, stats)
            os.remove(ways)
            cams = export(pbf, sub, ["n/highway=speed_camera", "n/enforcement"], "point", "cams")
            consume_cameras(read_geojsonseq(cams), lookup, allowed, stats)
        finally:
            shutil.rmtree(sub, ignore_errors=True)
        print("%s: ok" % os.path.basename(pbf), flush=True)
    return stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pbf", action="append", required=True,
                    help="extrato regional (nome comeca por norte, nordeste, centro-oeste, sudeste ou sul)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", default=None, help="pasta de temporarios (precisa de alguns GB livres)")
    ap.add_argument("--uf-mesh", default=uf_lookup.DEFAULT_PATH)
    args = ap.parse_args(argv)
    for pbf in args.pbf:
        if region_of(pbf) is None:
            ap.error("nome de extrato sem regiao conhecida: " + pbf)
    stats = run(args.pbf, args.work, uf_lookup.UfLookup.load(args.uf_mesh))
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(stats.summary(), handle, ensure_ascii=False, indent=1, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
