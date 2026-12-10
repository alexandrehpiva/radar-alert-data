#!/usr/bin/env python3
"""Pipeline de dados do Radar Alert (CA-09).

Le o CSV "Dados dos Radares" da ANTT (ISO-8859-1, ';', decimal com virgula) e
gera radars.json + manifest.json de forma deterministica. Somente stdlib.
Opcionalmente soma os radares do DER-SP (--dersp XLSX), da CET-SP (--cetsp CSV), das prefeituras
com dados abertos (--pbh CSV, --recife CSV, --eptc DBF) e do OpenStreetMap (--osm JSON, de tools/fetch_osm.py).
Prioridade: ANTT > DER-SP > CET-SP > prefeituras > OSM. Alem do radars.json (contrato do app 0.7.0), grava
um arquivo por UF (radars-<UF>.json) e o manifest.json com a lista de UFs, contagem e hash de cada uma.
Uso: python3 -I tools/build_dataset.py --input CSV --out-dir DIR --version X.Y.Z
     [--dersp radares.xlsx] [--cetsp locais.csv] [--pbh pbh.csv] [--recife recife.csv] [--eptc eptc.dbf]
     [--osm osm.json]
"""
import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cetsp_radars  # noqa: E402
import dersp_radars  # noqa: E402
import eptc_radars  # noqa: E402
import osm_radars  # noqa: E402
import pbh_radars  # noqa: E402
import recife_radars  # noqa: E402
import uf_lookup  # noqa: E402

ENCODING = "iso-8859-1"
DEDUP_METERS = 30.0
# Radar do OSM a menos de 40 m de um da ANTT (e sem sentido contrario conhecido) e o mesmo ponto.
CROSS_SOURCE_METERS = 40.0
# Fontes oficiais somadas a ANTT. Prioridade na ordem: ANTT > DER-SP > CET-SP > prefeituras (cidades distintas).
OFFICIAL_SOURCES = ("antt", "dersp", "cetsp", "pbh", "recife", "eptc")
# Fontes municipais (modulo com convert/new_stats/SOURCE), na ordem de uniao.
MUNICIPAL = (("pbh", pbh_radars), ("recife", recife_radars), ("eptc", eptc_radars))
# Quanto tempo uma linha vale sem nova verificacao, por fonte (dias), contado de `verified_at`. Pelo ritmo
# de atualizacao da fonte: ANTT/DER-SP irregulares (ate ~4-6 meses), CET-SP semestral, BHTrans mensal,
# Recife anual, EPTC irregular, OSM muda todo dia (voluntarios), por isso a janela mais curta.
VALIDITY_DAYS = {"antt": 120, "dersp": 180, "cetsp": 200, "pbh": 60, "recife": 400, "eptc": 180, "osm": 45}
# Campos acrescentados ao radars.json (aditivos; o app 0.7.0 ignora chaves desconhecidas).
CONTENT_FIELDS = ("uf", "confidence", "bearing_source")
VOLATILE_FIELDS = ("verified_at", "valid_until")
# Oficial a menos disto de outro oficial de maior prioridade e o mesmo ponto (a de maior prioridade vence).
OFFICIAL_CROSS_METERS = 40.0
# Duplicata dentro da mesma fonte oficial (o sentido da CET-SP/DER-SP e desconhecido, entao sem filtro de pista).
OFFICIAL_SAME_SOURCE_METERS = 10.0
# Raio em que o radar do OSM e o mesmo ponto de um oficial, por fonte. A CET-SP tem coordenada de
# uma pista so e avenidas largas, por isso raio menor (perder um radar custa mais que avisar duas vezes).
OSM_MATCH_METERS = {"antt": 40.0, "dersp": 40.0, "cetsp": 25.0, "pbh": 25.0, "recife": 25.0, "eptc": 25.0}
# Oficial de um unico sentido: raio menor (a outra pista pode ter radar proprio) e so ele herda o sentido do OSM.
SINGLE_DIRECTION_MATCH_METERS = 20.0
OPPOSITE_DEG = 90.0
# Caixa delimitadora do Brasil (inclui ilhas oceanicas proximas ao continente).
BRAZIL_LAT = (-33.75, 5.28)
BRAZIL_LON = (-73.99, -34.79)
EARTH_RADIUS_M = 6371008.8
# Estimativa de azimute: vizinhos na mesma rodovia a ate 8 km (em km) e
# com razao distancia_geodesica/diferenca_km entre 0,5 e 1,2. Diferenca minima
# de 0,2 km evita usar o radar do sentido oposto (mesmo km, pista ao lado), cujo
# vetor seria so ruido de coordenada.
BEARING_MAX_KM_GAP = 8.0
BEARING_MIN_KM_GAP = 0.2
BEARING_RATIO = (0.5, 1.2)

SOURCE = {
    "name": "ANTT - Dados dos Radares",
    "license": "CC BY",
    "url": "https://dados.antt.gov.br/dataset/radar",
}

# Regra explicita de mapeamento do campo tipo_de_radar (valores reais no CSV de
# 2026-10: "Controlador" e "Redutor"). Chaves normalizadas (sem acento, minusculas).
#  - controlador -> speed_controller: controlador eletronico de velocidade
#  - redutor     -> speed_bump: redutor eletronico de velocidade (lombada
#                   eletronica); a ANTT nao detalha mais que isso (premissa
#                   documentada no README).
# Valores desconhecidos viram "other" e sao contados no relatorio.
TYPE_RULES = {
    "controlador": "speed_controller",
    "redutor": "speed_bump",
    "fixo": "fixed",
    "radar fixo": "fixed",
    "inicio de trecho": "section_start",
    "fim de trecho": "section_end",
    "semaforo": "traffic_light",
}
TYPES = ("fixed", "speed_controller", "section_start", "section_end",
         "traffic_light", "speed_bump", "other")
DIRECTIONS = {"crescente": "increasing", "decrescente": "decreasing",
              "crescente/decrescente": "both"}

REQUIRED_COLUMNS = ("tipo_de_radar", "rodovia", "km_m", "sentido", "situacao",
                    "latitude", "longitude", "velocidade_leve", "velocidade_pesado")


def norm(text):
    text = unicodedata.normalize("NFKD", (text or "").strip())
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def parse_decimal(text):
    """Converte '-21,713412' em float; None se vazio/invalido/nao finito."""
    text = (text or "").strip().replace(",", ".")
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def parse_limit(text):
    value = parse_decimal(text)
    if value is None or value <= 0:
        return None
    return int(round(value))


def in_brazil(lat, lon):
    return BRAZIL_LAT[0] <= lat <= BRAZIL_LAT[1] and BRAZIL_LON[0] <= lon <= BRAZIL_LON[1]


def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def initial_bearing_deg(lat1, lon1, lat2, lon2):
    """Azimute inicial (graus, 0=norte, sentido horario) de ponto 1 para ponto 2."""
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.atan2(y, x)) % 360.0


def road_key(radar):
    """Chave da rodovia: o campo `rodovia` da ANTT e ambiguo (ver README), entao
    agrupa por (rodovia, uf, concessionaria, tipo_de_pista)."""
    return (radar["highway"], radar["_uf"], radar["_conc"], radar["_pista"])


def _side_vector(radar, other):
    """'ok' se a razao geodesica/diferenca_km do vizinho e coerente; senao 'incoherent'."""
    gap = abs(other["km"] - radar["km"])
    dist_km = haversine_m(radar["lat"], radar["lon"], other["lat"], other["lon"]) / 1000.0
    if BEARING_RATIO[0] <= dist_km / gap <= BEARING_RATIO[1]:
        return "ok"
    return "incoherent"


def estimate_bearings(radars, stats):
    """Preenche `bearing` (sentido fiscalizado) onde ha evidencia; senao None.

    Azimute do sentido de km CRESCENTE = vetor entre o vizinho de km imediatamente
    anterior e o de km imediatamente posterior (ou radar->vizinho se so ha um
    lado); `decreasing` soma 180. `both` e km ausente ficam null.
    """
    groups = {}
    for r in radars:
        if r["km"] is not None:
            groups.setdefault(road_key(r), []).append(r)
    for g in groups.values():
        g.sort(key=lambda r: (r["km"], r["lat"], r["lon"], r["direction"], r["type"]))
    reasons = {"both_direction": 0, "no_km": 0, "no_neighbor_within_8km": 0,
               "incoherent_geodesic_ratio": 0}
    estimated = 0
    for r in radars:
        r["bearing"] = None
        if r["direction"] == "both":
            reasons["both_direction"] += 1
            continue
        if r["km"] is None:
            reasons["no_km"] += 1
            continue
        group = groups[road_key(r)]
        idx = group.index(r)
        prev = next((o for o in reversed(group[:idx])
                     if r["km"] - o["km"] >= BEARING_MIN_KM_GAP), None)
        nxt = next((o for o in group[idx + 1:]
                    if o["km"] - r["km"] >= BEARING_MIN_KM_GAP), None)
        sides, saw_incoherent = {}, False
        for name, o in (("prev", prev), ("next", nxt)):
            if o is None or abs(o["km"] - r["km"]) > BEARING_MAX_KM_GAP:
                continue
            if _side_vector(r, o) == "ok":
                sides[name] = o
            else:
                saw_incoherent = True
        if "prev" in sides and "next" in sides:
            a, b = sides["prev"], sides["next"]
        elif "next" in sides:
            a, b = r, sides["next"]
        elif "prev" in sides:
            a, b = sides["prev"], r
        else:
            reasons["incoherent_geodesic_ratio" if saw_incoherent
                    else "no_neighbor_within_8km"] += 1
            continue
        value = initial_bearing_deg(a["lat"], a["lon"], b["lat"], b["lon"])
        if r["direction"] == "decreasing":
            value += 180.0
        r["bearing"] = round(value % 360.0, 1) % 360.0
        r["bearing_source"] = "antt_neighbors"
        estimated += 1
    stats["bearing_estimated"] = estimated
    stats["bearing_null_reasons"] = reasons
    stats["bearing_null_total"] = sum(reasons.values())


def map_type(raw):
    return TYPE_RULES.get(norm(raw), "other")


def make_id(radar):
    key = "|".join(str(radar[k]) for k in
                   ("lat", "lon", "type", "direction", "highway", "km"))
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def read_rows(path):
    with open(path, "r", encoding=ENCODING, newline="") as fh:
        reader = csv.DictReader(fh, delimiter=";")
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError("colunas ausentes no CSV: " + ", ".join(missing))
        return list(reader)


def dedup(radars, meters=DEDUP_METERS):
    """Remove pontos a < meters do ja mantido, no mesmo sentido (guloso, ordem ja deterministica)."""
    kept, by_dir, dropped = [], {}, 0
    for r in radars:
        group = by_dir.setdefault(r["direction"], [])
        if any(haversine_m(r["lat"], r["lon"], k["lat"], k["lon"]) < meters for k in group):
            dropped += 1
            continue
        group.append(r)
        kept.append(r)
    return kept, dropped


class PointIndex:
    """Grade de ~110 m para achar vizinhos a poucas dezenas de metros sem comparar todos os pares."""

    CELL = 0.001

    def __init__(self):
        self.cells = {}

    def _key(self, lat, lon):
        return (math.floor(lat / self.CELL), math.floor(lon / self.CELL))

    def near(self, lat, lon):
        ky, kx = self._key(lat, lon)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                yield from self.cells.get((ky + dy, kx + dx), ())

    def add(self, item):
        self.cells.setdefault(self._key(item["lat"], item["lon"]), []).append(item)


def _opposite(a, b):
    """True so quando os dois sentidos sao conhecidos e apontam para lados opostos."""
    if a["bearing"] is None or b["bearing"] is None:
        return False
    return osm_radars.angle_diff(a["bearing"], b["bearing"]) > OPPOSITE_DEG


def merge_official(base, incoming, source, stats):
    """Soma radares de uma fonte oficial (dersp, cetsp) a `base`; a fonte ja presente vence.

    Descarta o que cai a menos de OFFICIAL_CROSS_METERS de um radar de outra fonte oficial e a menos
    de OFFICIAL_SAME_SOURCE_METERS de outro da mesma fonte.
    """
    index = PointIndex()
    for r in base:
        index.add(r)
    kept = []
    for r in sorted(incoming, key=lambda r: r["id"]):
        near = [(k, haversine_m(r["lat"], r["lon"], k["lat"], k["lon"]))
                for k in index.near(r["lat"], r["lon"])]
        if any(k["source"] != source and d < OFFICIAL_CROSS_METERS for k, d in near):
            stats[source + "_discarded_near_official"] += 1
            continue
        if any(k["source"] == source and d < OFFICIAL_SAME_SOURCE_METERS for k, d in near):
            stats[source + "_discarded_duplicates"] += 1
            continue
        index.add(r)
        kept.append(r)
    kept.sort(key=lambda r: (r["lat"], r["lon"], r["id"]))
    return base + kept


def _osm_match_meters(official):
    if official.get("_single"):
        return SINGLE_DIRECTION_MATCH_METERS
    return OSM_MATCH_METERS.get(official["source"], CROSS_SOURCE_METERS)


def _enrich_from_osm(official, osm_radar, distance, stats):
    """Completa o oficial com o que o OSM tem e ele nao (nunca sobrescreve): limite, rodovia e,
    so para oficial de um unico sentido a ate 20 m, o sentido."""
    if official["source"] == "antt":
        return
    if official["limit_light"] is None and osm_radar["limit_light"] is not None:
        official["limit_light"] = osm_radar["limit_light"]
        if official["limit_heavy"] is None:
            official["limit_heavy"] = osm_radar["limit_heavy"]
        stats["osm_enriched_limit"] += 1
    if official["highway"] is None and osm_radar["highway"] is not None:
        official["highway"] = osm_radar["highway"]
        stats["osm_enriched_highway"] += 1
    if (official["bearing"] is None and osm_radar["bearing"] is not None
            and official.get("_single") and distance <= SINGLE_DIRECTION_MATCH_METERS):
        official["bearing"] = osm_radar["bearing"]
        official["bearing_source"] = "osm_inherited"
        stats["osm_enriched_bearing"] += 1


def merge_osm(antt, osm, stats):
    """Soma radares do OSM aos oficiais (ANTT, DER-SP, CET-SP). O oficial sempre vence e pode ser
    completado pelo OSM (`_enrich_from_osm`); pistas opostas conhecidas nao sao duplicata."""
    index = PointIndex()
    for r in antt:
        index.add(r)
    kept = []
    # Quem tem sentido conhecido entra primeiro e vence a duplicata sem sentido.
    for r in sorted(osm, key=lambda r: (r["bearing"] is None, r["id"])):
        near = []
        for k in index.near(r["lat"], r["lon"]):
            d = haversine_m(r["lat"], r["lon"], k["lat"], k["lon"])
            limit = _osm_match_meters(k) if k["source"] in OFFICIAL_SOURCES else CROSS_SOURCE_METERS
            if not _opposite(r, k) and d < limit:
                near.append((k, d))
        official = [(k, d) for k, d in near if k["source"] in OFFICIAL_SOURCES]
        if official:
            k, d = min(official, key=lambda kd: kd[1])
            _enrich_from_osm(k, r, d, stats)
            stats["osm_discarded_near_" + k["source"]] += 1
            continue
        if any(d < DEDUP_METERS for _, d in near):
            stats["osm_discarded_duplicates"] += 1
            continue
        index.add(r)
        kept.append(r)
    kept.sort(key=lambda r: (r["lat"], r["lon"], r["id"]))
    return antt + kept


def confidence_of(radar):
    """high: oficial com limite (ANTT sempre); medium: oficial sem limite ou OSM com limite; low: OSM sem limite."""
    if radar["source"] == "antt":
        return "high"
    if radar["source"] == "osm":
        return "medium" if radar["limit_light"] is not None else "low"
    return "high" if radar["limit_light"] is not None else "medium"


def annotate(radars, lookup, stats):
    """Acrescenta uf, confidence e bearing_source (campos aditivos) na ordem fixa; UF ausente vem da malha."""
    stats["uf_counts"], stats["uf_from_lookup"], stats["uf_unassigned"] = {}, 0, 0
    out = []
    for r in radars:
        uf = r.get("uf") if r.get("uf") in uf_lookup.UFS else None
        if uf is None and lookup is not None:
            uf = lookup.uf_of(r["lat"], r["lon"])
            stats["uf_from_lookup"] += uf is not None
        if uf is None:
            stats["uf_unassigned"] += 1
        else:
            stats["uf_counts"][uf] = stats["uf_counts"].get(uf, 0) + 1
        item = {k: r[k] for k in BASE_FIELDS}
        item["uf"] = uf
        item["confidence"] = confidence_of(r)
        item["bearing_source"] = r.get("bearing_source") if r["bearing"] is not None else None
        out.append(item)
    return out


BASE_FIELDS = ("id", "lat", "lon", "type", "direction", "bearing", "limit_light", "limit_heavy",
               "source", "highway", "km")


def build(rows, osm_elements=None, cetsp_rows=None, dersp_rows=None, municipal_rows=None, lookup=None):
    """Retorna (radars, stats). Nada e descartado sem ser contado.

    `municipal_rows`: {"pbh": linhas, "recife": linhas, "eptc": linhas} (so as fontes presentes).
    `lookup`: UfLookup para achar a UF de radar cuja fonte nao a diz (OSM).
    """
    stats = {"total_rows": len(rows), "discarded_inactive": 0,
             "discarded_invalid_coordinates": 0, "discarded_out_of_brazil": 0,
             "discarded_unknown_direction": 0, "discarded_duplicates": 0,
             "type_other": 0, "type_counts": {}, "raw_types": {}, "source_counts": {}}
    radars = []
    for row in rows:
        if norm(row.get("situacao")) != "ativo":
            stats["discarded_inactive"] += 1
            continue
        lat, lon = parse_decimal(row.get("latitude")), parse_decimal(row.get("longitude"))
        if lat is None or lon is None:
            stats["discarded_invalid_coordinates"] += 1
            continue
        if not in_brazil(lat, lon):
            stats["discarded_out_of_brazil"] += 1
            continue
        direction = DIRECTIONS.get(norm(row.get("sentido")))
        if direction is None:
            stats["discarded_unknown_direction"] += 1
            continue
        raw_type = (row.get("tipo_de_radar") or "").strip()
        stats["raw_types"][raw_type] = stats["raw_types"].get(raw_type, 0) + 1
        rtype = map_type(raw_type)
        if rtype == "other":
            stats["type_other"] += 1
        km = parse_decimal(row.get("km_m"))
        radar = {
            "lat": round(lat, 6), "lon": round(lon, 6), "type": rtype,
            "direction": direction, "bearing": None,
            "limit_light": parse_limit(row.get("velocidade_leve")),
            "limit_heavy": parse_limit(row.get("velocidade_pesado")),
            "source": "antt", "highway": (row.get("rodovia") or "").strip(),
            "km": None if km is None else round(km, 3),
            "_uf": (row.get("uf") or "").strip(),
            "_conc": (row.get("concessionaria") or "").strip(),
            "_pista": (row.get("tipo_de_pista") or "").strip(),
        }
        radars.append(radar)
    radars.sort(key=lambda r: (r["highway"], -1 if r["km"] is None else r["km"],
                               r["direction"], r["lat"], r["lon"], r["type"],
                               -1 if r["limit_light"] is None else r["limit_light"],
                               -1 if r["limit_heavy"] is None else r["limit_heavy"]))
    radars, stats["discarded_duplicates"] = dedup(radars)
    estimate_bearings(radars, stats)
    out = []
    for r in radars:
        item = {"id": make_id(r)}
        item.update({k: v for k, v in r.items() if not k.startswith("_")})
        uf = (r["_uf"] or "").strip().upper()
        item["uf"] = uf if uf in uf_lookup.UFS else None
        out.append(item)
    if dersp_rows is not None:
        stats.update(dersp_radars.new_stats())
        found = dersp_radars.convert(dersp_rows, in_brazil, stats)
        out = merge_official(out, found, "dersp", stats)
    if cetsp_rows is not None:
        stats.update(cetsp_radars.new_stats())
        found = cetsp_radars.convert(cetsp_rows, in_brazil, stats)
        out = merge_official(out, found, "cetsp", stats)
    for name, module in MUNICIPAL:
        if municipal_rows and name in municipal_rows:
            stats.update(module.new_stats())
            found = module.convert(municipal_rows[name], in_brazil, stats)
            out = merge_official(out, found, name, stats)
    if osm_elements is not None:
        stats.update(osm_radars.new_stats())
        found = osm_radars.convert(osm_elements, in_brazil, stats)
        stats["osm_candidates"] = len(found)
        out = merge_osm(out, found, stats)
    for r in out:
        r.pop("_single", None)
    out = annotate(out, lookup, stats)
    ids = [r["id"] for r in out]
    if len(ids) != len(set(ids)):
        raise ValueError("colisao de id estavel entre radares distintos")
    for r in out:
        stats["type_counts"][r["type"]] = stats["type_counts"].get(r["type"], 0) + 1
        stats["source_counts"][r["source"]] = stats["source_counts"].get(r["source"], 0) + 1
    stats["count"] = len(out)
    return out, stats


def serialize(radars):
    return (json.dumps(radars, ensure_ascii=False, separators=(",", ":"),
                       sort_keys=False) + "\n").encode("utf-8")


def _content_view(radars):
    """Registros sem os campos que mudam a cada geracao (verified_at, valid_until): base do content_sha256."""
    return [{k: v for k, v in r.items() if k not in VOLATILE_FIELDS} for r in radars]


def stamp_validity(radars, generated_at):
    """Acrescenta verified_at (dia da geracao) e valid_until (verified_at + janela da fonte) a cada registro."""
    verified = generated_at[:10]
    base = date.fromisoformat(verified)
    out = []
    for r in radars:
        item = dict(r)
        item["verified_at"] = verified
        item["valid_until"] = (base + timedelta(days=VALIDITY_DAYS[r["source"]])).isoformat()
        out.append(item)
    return out


def write_outputs(radars, out_dir, version, generated_at, sources=None):
    """Grava radars.json (contrato do app), radars-<UF>.json e manifest.json. Devolve o manifesto."""
    os.makedirs(out_dir, exist_ok=True)
    for name in os.listdir(out_dir):
        if re.fullmatch(r"radars-[A-Z]{2}\.json", name):
            os.remove(os.path.join(out_dir, name))
    radars = stamp_validity(radars, generated_at)
    payload = serialize(radars)
    ufs = {}
    for uf in sorted({r["uf"] for r in radars if r["uf"]}):
        subset = [r for r in radars if r["uf"] == uf]
        raw = serialize(subset)
        name = "radars-%s.json" % uf
        with open(os.path.join(out_dir, name), "wb") as fh:
            fh.write(raw)
        ufs[uf] = {"file": name, "count": len(subset), "sha256": hashlib.sha256(raw).hexdigest(),
                   "content_sha256": hashlib.sha256(serialize(_content_view(subset))).hexdigest()}
    manifest = {
        "version": version,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "generated_at": generated_at,
        "count": len(radars),
        "sources": sources or [SOURCE],
        "content_sha256": hashlib.sha256(serialize(_content_view(radars))).hexdigest(),
        "unassigned_uf": sum(1 for r in radars if not r["uf"]),
        "ufs": ufs,
    }
    with open(os.path.join(out_dir, "radars.json"), "wb") as fh:
        fh.write(payload)
    with open(os.path.join(out_dir, "manifest.json"), "wb") as fh:
        fh.write((json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return manifest


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def report(stats, manifest):
    lines = ["linhas lidas: %d" % stats["total_rows"],
             "tipos originais: " + json.dumps(stats["raw_types"], ensure_ascii=False, sort_keys=True),
             "descartadas (inativo): %d" % stats["discarded_inactive"],
             "descartadas (coordenada ausente/invalida): %d" % stats["discarded_invalid_coordinates"],
             "descartadas (fora do Brasil): %d" % stats["discarded_out_of_brazil"],
             "descartadas (sentido desconhecido): %d" % stats["discarded_unknown_direction"],
             "descartadas (duplicata < %d m, mesmo sentido): %d" % (DEDUP_METERS, stats["discarded_duplicates"]),
             "tipos mapeados: " + json.dumps(stats["type_counts"], sort_keys=True),
             "tipos nao reconhecidos (viraram other): %d" % stats["type_other"],
             "radares gravados: %d" % stats["count"],
             "bearing estimado: %d | bearing null: %d" % (stats["bearing_estimated"], stats["bearing_null_total"]),
             "motivos dos null: " + json.dumps(stats["bearing_null_reasons"], sort_keys=True),
             ]
    if "dersp_rows" in stats:
        lines += ["dersp: linhas %d | vazias %d | canceladas %d | tipo desconhecido %d | sem coordenada %d | fora do Brasil %d"
                  % (stats["dersp_rows"], stats["dersp_discarded_empty"], stats["dersp_discarded_cancelled"],
                     stats["dersp_discarded_unknown_type"], stats["dersp_discarded_invalid_coordinates"],
                     stats["dersp_discarded_out_of_brazil"]),
                  "dersp: descartados perto da ANTT (< %d m): %d | duplicatas (< %d m): %d | um sentido so: %d"
                  % (OFFICIAL_CROSS_METERS, stats["dersp_discarded_near_official"],
                     OFFICIAL_SAME_SOURCE_METERS, stats["dersp_discarded_duplicates"],
                     stats["dersp_single_direction"])]
    if "cetsp_rows" in stats:
        lines += ["cetsp: linhas %d | inativas %d | sem velocidade nem sinal %d | sem coordenada %d | fora do Brasil %d"
                  % (stats["cetsp_rows"], stats["cetsp_discarded_inactive"],
                     stats["cetsp_discarded_not_speed_or_light"], stats["cetsp_discarded_invalid_coordinates"],
                     stats["cetsp_discarded_out_of_brazil"]),
                  "cetsp: descartados perto de ANTT/DER-SP (< %d m): %d | duplicatas (< %d m): %d | "
                  "um sentido so: %d | sem limite: %d"
                  % (OFFICIAL_CROSS_METERS, stats["cetsp_discarded_near_official"],
                     OFFICIAL_SAME_SOURCE_METERS, stats["cetsp_discarded_duplicates"],
                     stats["cetsp_single_direction"], stats["cetsp_limit_null"])]
    for name, module in MUNICIPAL:
        if name + "_rows" in stats:
            lines.append("%s: linhas %d | " % (name, stats[name + "_rows"]) + " | ".join(
                "%s %d" % (k[len(name) + 1:].replace("_", " "), v) for k, v in stats.items()
                if k.startswith(name + "_") and k != name + "_rows"))
    if "osm_candidates" in stats:
        lines += ["osm: candidatos %d | descartados perto da ANTT (< %d m): %d | duplicatas (< %d m): %d"
                  % (stats["osm_candidates"], CROSS_SOURCE_METERS, stats["osm_discarded_near_antt"],
                     DEDUP_METERS, stats["osm_discarded_duplicates"]),
                  "osm: descartados perto de DER-SP: %d | perto de CET-SP (< %d m): %d | oficiais completados: limite %d, rodovia %d, sentido %d"
                  % (stats["osm_discarded_near_dersp"], OSM_MATCH_METERS["cetsp"], stats["osm_discarded_near_cetsp"],
                     stats["osm_enriched_limit"], stats["osm_enriched_highway"], stats["osm_enriched_bearing"]),
                  "osm: descartados (nao e fiscalizacao): %d | (fora do Brasil): %d"
                  % (stats["osm_discarded_not_enforcement"], stats["osm_discarded_out_of_brazil"]),
                  "osm: sentido pela via de mao unica: %d | pela tag direction: %d | sem sentido: %d"
                  % (stats["osm_bearing_from_oneway"], stats["osm_bearing_from_tag"], stats["osm_bearing_null"]),
                  "osm: limite pela via: %d | sem limite: %d"
                  % (stats["osm_limit_from_way"], stats["osm_limit_null"]),
                  "radares por fonte: " + json.dumps(stats["source_counts"], sort_keys=True)]
    lines += ["UF: %s | UF pela malha do IBGE: %d | sem UF: %d"
              % (json.dumps(stats["uf_counts"], sort_keys=True), stats["uf_from_lookup"], stats["uf_unassigned"])]
    lines += ["versao: %s sha256: %s" % (manifest["version"], manifest["sha256"])]
    return "\n".join(lines)


def source_date(path):
    """Data (AAAA-MM-DD) da publicacao da fonte, lida do `<arquivo>.sha256` ao lado (`last_modified` ou
    `metadata_modified`); None se nao ha o que ler (nunca inventa)."""
    try:
        with open(path + ".sha256", encoding="utf-8") as handle:
            for line in handle:
                match = re.match(r"#\s*(?:last_modified|metadata_modified):\s*(\d{4}-\d\d-\d\d)", line)
                if match:
                    return match.group(1)
    except OSError:
        pass
    return None


def describe_source(source, name, path):
    """Fonte do manifesto + data da fonte e janela de validade dos registros dela."""
    item = dict(source)
    item["date"] = source_date(path) if path else None
    item["valid_days"] = VALIDITY_DAYS[name]
    return item


def main(argv=None):
    ap = argparse.ArgumentParser(description="Gera radars.json, radars-<UF>.json e manifest.json a partir do CSV da ANTT.")
    ap.add_argument("--input", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--osm", default=None,
                    help="JSON gerado por tools/fetch_osm.py; soma os radares do OpenStreetMap")
    ap.add_argument("--cetsp", default=None,
                    help="CSV 'Locais Fiscalizados' da CET-SP (UTF-8, ','); soma os radares da capital paulista")
    ap.add_argument("--dersp", default=None,
                    help="planilha .xlsx 'Radar' do DER-SP; soma os radares das rodovias estaduais")
    ap.add_argument("--pbh", default=None, help="CSV 'Fiscalizacao Eletronica' da BHTrans (Belo Horizonte)")
    ap.add_argument("--recife", default=None, help="CSV de equipamentos de fiscalizacao do Recife (CTTU)")
    ap.add_argument("--eptc", default=None, help=".dbf da EPTC (Porto Alegre, ObservaMOB)")
    ap.add_argument("--uf-mesh", default=uf_lookup.DEFAULT_PATH,
                    help="malha estadual do IBGE (GeoJSON) para achar a UF de radar sem UF na fonte")
    ap.add_argument("--generated-at", default=None,
                    help="ISO UTC (ex.: 2026-12-09T00:00:00Z); padrao: agora")
    args = ap.parse_args(argv)
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        ap.error("--version deve ser X.Y.Z")
    generated_at = args.generated_at or utc_now()
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", generated_at):
        ap.error("--generated-at deve ser ISO UTC no formato AAAA-MM-DDTHH:MM:SSZ")
    osm_elements = None
    if args.osm:
        with open(args.osm, encoding="utf-8") as fh:
            osm_elements = json.load(fh)["elements"]
    cetsp_rows = dersp_rows = None
    if args.cetsp:
        with open(args.cetsp, encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            cetsp_radars.validate_header(reader.fieldnames)
            cetsp_rows = list(reader)
    if args.dersp:
        dersp_rows = dersp_radars.read_xlsx(args.dersp)
    municipal_rows, municipal_paths = {}, {}
    for name, path, validate in (("pbh", args.pbh, pbh_radars.validate_header),
                                 ("recife", args.recife, recife_radars.validate_header)):
        if path:
            with open(path, encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh, delimiter=";")
                validate(reader.fieldnames)
                municipal_rows[name] = list(reader)
            municipal_paths[name] = path
    if args.eptc:
        municipal_rows["eptc"] = eptc_radars.read_dbf(args.eptc)
        municipal_paths["eptc"] = args.eptc
    lookup = uf_lookup.UfLookup.load(args.uf_mesh) if os.path.exists(args.uf_mesh) else None
    radars, stats = build(read_rows(args.input), osm_elements, cetsp_rows, dersp_rows, municipal_rows, lookup)
    sources = [describe_source(SOURCE, "antt", args.input)]
    if dersp_rows is not None:
        sources.append(describe_source(dersp_radars.SOURCE, "dersp", args.dersp))
    if cetsp_rows is not None:
        sources.append(describe_source(cetsp_radars.SOURCE, "cetsp", args.cetsp))
    for name, module in MUNICIPAL:
        if name in municipal_rows:
            sources.append(describe_source(module.SOURCE, name, municipal_paths[name]))
    if osm_elements is not None:
        sources.append(describe_source(osm_radars.SOURCE, "osm", args.osm))
    manifest = write_outputs(radars, args.out_dir, args.version, generated_at, sources)
    print(report(stats, manifest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
