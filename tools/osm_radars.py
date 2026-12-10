"""Converte nos de fiscalizacao do OpenStreetMap em radares do esquema do radars.json.

Entrada: o JSON gerado por tools/fetch_osm.py (nos + vias que os contem, com geometria).
Somente stdlib. Funcoes puras: sem rede, sem relogio.

Dados (c) colaboradores do OpenStreetMap, licenca ODbL 1.0 (https://www.openstreetmap.org/copyright).
"""
import math
import re

SOURCE = {
    "name": "OpenStreetMap",
    "license": "ODbL 1.0",
    "url": "https://www.openstreetmap.org/copyright",
    "attribution": "© colaboradores do OpenStreetMap",
}

# Valores de `enforcement` que indicam fiscalizacao de velocidade ou de semaforo.
ENFORCEMENT_SPEED = {"maxspeed", "speed_camera"}
ENFORCEMENT_RED_LIGHT = {"traffic_signals", "red_light_camera"}
ENFORCEMENT_SECTION = {"average_speed"}
ENFORCEMENT_ACCEPTED = ENFORCEMENT_SPEED | ENFORCEMENT_RED_LIGHT | ENFORCEMENT_SECTION

# Vias por onde um carro anda; calcadas, ciclovias e trilhas nao dizem o sentido do trafego.
DRIVABLE = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link",
            "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified",
            "residential", "living_street", "service", "road"}
IMPLICIT_ONEWAY = {"motorway", "motorway_link"}

LIMIT_RANGE = (5, 130)
BEARING_AGREE_DEG = 30.0
CARDINALS = {"N": 0.0, "NNE": 22.5, "NE": 45.0, "ENE": 67.5, "E": 90.0, "ESE": 112.5,
             "SE": 135.0, "SSE": 157.5, "S": 180.0, "SSW": 202.5, "SW": 225.0,
             "WSW": 247.5, "W": 270.0, "WNW": 292.5, "NW": 315.0, "NNW": 337.5}
LIMIT_RE = re.compile(r"^\s*(\d{1,3})\s*(?:km/?h)?\s*$", re.IGNORECASE)


def _tokens(value):
    return {t.strip().lower() for t in (value or "").split(";") if t.strip()}


def classify(tags):
    """Tipo do radar (enum do app) ou None se o no nao e fiscalizacao de transito."""
    enforcement = _tokens(tags.get("enforcement"))
    is_camera = tags.get("highway") == "speed_camera"
    if not is_camera and not (enforcement & ENFORCEMENT_ACCEPTED):
        return None
    if enforcement & ENFORCEMENT_RED_LIGHT and not enforcement & ENFORCEMENT_SPEED:
        return "traffic_light"
    if tags.get("traffic_calming"):
        return "speed_bump"
    if enforcement & ENFORCEMENT_SECTION:
        return "other"
    return "fixed"


def parse_limit(text):
    """'60', '40kmh', '50 km/h' -> int; qualquer outra coisa (BR:urban, mph, 50;60) -> None."""
    match = LIMIT_RE.match(text or "")
    if not match:
        return None
    value = int(match.group(1))
    return value if LIMIT_RANGE[0] <= value <= LIMIT_RANGE[1] else None


def angle_diff(a, b):
    return abs((a - b + 180.0) % 360.0 - 180.0)


def circular_mean(values):
    x = sum(math.cos(math.radians(v)) for v in values)
    y = sum(math.sin(math.radians(v)) for v in values)
    return math.degrees(math.atan2(y, x)) % 360.0


def segment_bearing(a, b):
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dl = math.radians(b["lon"] - a["lon"])
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.atan2(y, x)) % 360.0


def _way_oneway(tags):
    """+1 mao unica no sentido dos vertices, -1 invertida, 0 mao dupla/desconhecida."""
    value = (tags.get("oneway") or "").lower()
    if value in ("yes", "true", "1"):
        return 1
    if value == "-1":
        return -1
    if value in ("no", "false", "0"):
        return 0
    if tags.get("junction") == "roundabout" or tags.get("highway") in IMPLICIT_ONEWAY:
        return 1
    return 0


def _vertex_bearing(way, index):
    """Azimute do sentido de desenho da via no vertice `index` (None se so ha 1 ponto)."""
    geometry = way["geometry"]
    if len(geometry) < 2:
        return None
    a = geometry[max(index - 1, 0)]
    b = geometry[min(index + 1, len(geometry) - 1)]
    return segment_bearing(a, b)


def parse_direction_tag(text, way_bearing):
    """Interpreta a tag `direction` do no: graus, ponto cardeal ou forward/backward.

    Segundo a wiki do OSM, `direction` e o sentido para onde a camera aponta, nao
    necessariamente o do trafego fiscalizado; por isso so serve quando a via nao da o sentido.
    """
    value = (text or "").strip()
    if not value:
        return None
    if value.lower() in ("forward", "backward"):
        if way_bearing is None:
            return None
        return way_bearing if value.lower() == "forward" else (way_bearing + 180.0) % 360.0
    if value.upper() in CARDINALS:
        return CARDINALS[value.upper()]
    try:
        number = float(value)
    except ValueError:
        return None
    return number % 360.0 if math.isfinite(number) and 0 <= number <= 360 else None


class Elements:
    """Indice de nos e das vias que os contem, a partir do JSON do fetch."""

    def __init__(self, elements):
        self.nodes = {}
        self.ways_by_node = {}
        for element in elements:
            if element.get("type") == "node":
                self.nodes[element["id"]] = element
            elif element.get("type") == "way" and element.get("geometry"):
                if element.get("tags", {}).get("highway") not in DRIVABLE:
                    continue
                for index, node_id in enumerate(element["nodes"]):
                    self.ways_by_node.setdefault(node_id, []).append((element, index))


def road_context(ways):
    """(bearing, limite, rodovia) deduzidos das vias drivable que contem o no.

    bearing so existe se TODAS as vias sao de mao unica e concordam (ate 30 graus);
    em duvida, None (o app trata como "qualquer sentido" em vez de errar o lado).
    """
    bearings, all_oneway = [], bool(ways)
    limits, refs, way_dirs = set(), [], []
    for way, index in ways:
        tags = way.get("tags", {})
        direction = _way_oneway(tags)
        raw = _vertex_bearing(way, index)
        way_dirs.append(raw)
        if direction == 0 or raw is None:
            all_oneway = False
        else:
            bearings.append(raw if direction == 1 else (raw + 180.0) % 360.0)
        limit = parse_limit(tags.get("maxspeed"))
        if limit is not None:
            limits.add(limit)
        ref = (tags.get("ref") or "").split(";")[0].strip()
        if ref:
            refs.append(ref)
    bearing = None
    if all_oneway and bearings:
        mean = circular_mean(bearings)
        if all(angle_diff(b, mean) <= BEARING_AGREE_DEG for b in bearings):
            bearing = round(mean, 1) % 360.0
    limit = next(iter(limits)) if len(limits) == 1 else None
    first_way_bearing = way_dirs[0] if len(ways) == 1 else None
    return bearing, limit, (refs[0] if refs else None), first_way_bearing


def convert(elements, in_brazil, stats):
    """Lista de radares (esquema do radars.json, sem ordenar) a partir dos elementos do OSM."""
    index = Elements(elements)
    radars = []
    for node_id in sorted(index.nodes):
        node = index.nodes[node_id]
        tags = node.get("tags", {})
        rtype = classify(tags)
        if rtype is None:
            stats["osm_discarded_not_enforcement"] += 1
            continue
        lat, lon = node.get("lat"), node.get("lon")
        if lat is None or lon is None or not in_brazil(lat, lon):
            stats["osm_discarded_out_of_brazil"] += 1
            continue
        ways = index.ways_by_node.get(node_id, [])
        bearing, way_limit, highway, single_way_bearing = road_context(ways)
        bearing_source = None
        if bearing is not None:
            stats["osm_bearing_from_oneway"] += 1
            bearing_source = "osm_oneway"
        else:
            tag_bearing = parse_direction_tag(tags.get("direction"), single_way_bearing)
            if tag_bearing is not None:
                bearing = round(tag_bearing, 1) % 360.0
                bearing_source = "osm_tag"
                stats["osm_bearing_from_tag"] += 1
            else:
                stats["osm_bearing_null"] += 1
        limit_light = parse_limit(tags.get("maxspeed"))
        if limit_light is None:
            if way_limit is not None:
                limit_light = way_limit
                stats["osm_limit_from_way"] += 1
            else:
                stats["osm_limit_null"] += 1
        radars.append({
            "id": "osm-%d" % node_id,
            "lat": round(lat, 6), "lon": round(lon, 6), "type": rtype,
            "direction": "both", "bearing": bearing,
            "limit_light": limit_light,
            "limit_heavy": parse_limit(tags.get("maxspeed:hgv")),
            "source": "osm", "highway": highway, "km": None,
            "uf": node.get("uf"), "bearing_source": bearing_source,
        })
    return radars


def new_stats():
    return {k: 0 for k in (
        "osm_discarded_not_enforcement", "osm_discarded_out_of_brazil",
        "osm_discarded_duplicates", "osm_discarded_near_antt",
        "osm_discarded_near_dersp", "osm_discarded_near_cetsp", "osm_discarded_near_pbh",
        "osm_discarded_near_recife", "osm_discarded_near_eptc",
        "osm_enriched_limit", "osm_enriched_highway", "osm_enriched_bearing",
        "osm_bearing_from_oneway", "osm_bearing_from_tag", "osm_bearing_null",
        "osm_limit_from_way", "osm_limit_null")}
