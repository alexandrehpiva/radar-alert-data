"""Converte "Fiscalizacao Eletronica" da BHTrans (Prefeitura de Belo Horizonte) em radares do radars.json.

Fonte: portal de dados abertos da PBH (https://dados.pbh.gov.br/dataset/fiscalizacao-eletronica), licenca
Creative Commons Atribuicao (CC BY, `license_id: cc-by` na API CKAN), um CSV por mes. Somente stdlib.
Funcoes puras: sem rede, sem relogio.

Regras (cada uma tem teste):
- tipo por DESC_TIPO_CONTROLADOR_TRANSITO: "Controlador Eletronico de Velocidade" -> fixed;
  "Detector de Avanco de Semaforo" -> traffic_light; qualquer outro (conversao/retorno proibido,
  invasao de faixa exclusiva) nao e velocidade nem sinal e e descartado e contado;
- GEOMETRIA e `POINT (x y)` em metros, SIRGAS 2000 / UTM 23S (EPSG:31983, dito pela pagina do conjunto);
  e reprojetada para graus (tools/projection.py). Fora do Brasil depois da reprojecao = descartada;
- limite pela VELOCIDADE_REGULAMENTAR; fora de 5..130 (ha um 260, erro de digitacao na fonte) = nulo,
  nunca corrigido por chute;
- sentido: o texto traz so o par de bairros/vias; `direction` e sempre "both" e `bearing` nulo. SENTIDO_FISCALIZADO
  "Unico" marca equipamento de um sentido so (`_single`), usado para herdar o sentido do OpenStreetMap.
"""
import hashlib
import re
import unicodedata

import projection

SOURCE = {
    "name": "BHTrans - Fiscalizacao Eletronica (Belo Horizonte)",
    "license": "CC BY",
    "url": "https://dados.pbh.gov.br/dataset/fiscalizacao-eletronica",
    "attribution": "Prefeitura de Belo Horizonte / BHTrans",
}
UF = "MG"
REQUIRED_COLUMNS = ("ID_FISCALIZACAO_ELETRONICA", "DESC_TIPO_CONTROLADOR_TRANSITO", "VELOCIDADE_REGULAMENTAR",
                    "SENTIDO_FISCALIZADO", "GEOMETRIA")
LIMIT_RANGE = (5, 130)
POINT = re.compile(r"^\s*POINT\s*\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\)\s*$", re.IGNORECASE)
UTM_23S = projection.utm_params(23, south=True)


def norm(text):
    text = unicodedata.normalize("NFKD", (text or "").strip())
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def classify(text):
    value = norm(text)
    if "controlador" in value and "velocidade" in value:
        return "fixed"
    if "avanco" in value and "semaforo" in value:
        return "traffic_light"
    return None


def parse_point(text):
    """`POINT (605314.40 7799154.22)` (EPSG:31983) -> (lat, lon) ou (None, None)."""
    match = POINT.match(text or "")
    if not match:
        return None, None
    return projection.to_latlon(float(match.group(1)), float(match.group(2)), UTM_23S)


def parse_limit(text):
    try:
        value = int(float((text or "").strip().replace(",", ".")))
    except ValueError:
        return None
    return value if LIMIT_RANGE[0] <= value <= LIMIT_RANGE[1] else None


def make_id(code):
    return "pbh-" + hashlib.sha256(("pbh|" + code.strip()).encode("utf-8")).hexdigest()[:10]


def new_stats():
    return {k: 0 for k in (
        "pbh_rows", "pbh_discarded_not_speed_or_light", "pbh_discarded_invalid_coordinates",
        "pbh_discarded_out_of_brazil", "pbh_discarded_near_official", "pbh_discarded_duplicates",
        "pbh_limit_null", "pbh_single_direction")}


def validate_header(fieldnames):
    missing = [c for c in REQUIRED_COLUMNS if c not in (fieldnames or [])]
    if missing:
        raise ValueError("colunas ausentes no CSV da BHTrans: " + ", ".join(missing))


def convert(rows, in_brazil, stats):
    radars = []
    for row in rows:
        stats["pbh_rows"] += 1
        rtype = classify(row.get("DESC_TIPO_CONTROLADOR_TRANSITO"))
        if rtype is None:
            stats["pbh_discarded_not_speed_or_light"] += 1
            continue
        lat, lon = parse_point(row.get("GEOMETRIA"))
        if lat is None:
            stats["pbh_discarded_invalid_coordinates"] += 1
            continue
        if not in_brazil(lat, lon):
            stats["pbh_discarded_out_of_brazil"] += 1
            continue
        light = parse_limit(row.get("VELOCIDADE_REGULAMENTAR"))
        if light is None:
            stats["pbh_limit_null"] += 1
        single = norm(row.get("SENTIDO_FISCALIZADO")) in ("unico", "unica")
        stats["pbh_single_direction"] += single
        radars.append({
            "id": make_id(row.get("ID_FISCALIZACAO_ELETRONICA") or ""),
            "lat": round(lat, 6), "lon": round(lon, 6), "type": rtype,
            "direction": "both", "bearing": None,
            "limit_light": light, "limit_heavy": None,
            "source": "pbh", "highway": None, "km": None, "uf": UF,
            "_single": single,
        })
    return radars
