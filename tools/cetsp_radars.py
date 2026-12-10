"""Converte a lista "Fiscalizacao Eletronica - Locais Fiscalizados" da CET-SP em radares do radars.json.

Fonte: Companhia de Engenharia de Trafego (CET-SP), Prefeitura de Sao Paulo, portal de dados
abertos (https://dados.prefeitura.sp.gov.br/dataset/fiscalizacao-eletronica-do-transito),
licenca Creative Commons Atribuicao (CC BY). Somente stdlib. Funcoes puras: sem rede, sem relogio.

Regras (cada uma tem teste):
- ativo = coluna DESATIVACAO vazia;
- tipo pelo ENQUADRAMENTO: contem V (velocidade) -> fixed; sem V e com A (avanco de sinal) ou
  P (parada sobre a faixa) -> traffic_light; qualquer outro (rodizio, fretado, faixa exclusiva...)
  nao e fiscalizacao que o app avisa e e descartado e contado;
- limite pela coluna VELOCIDADE: "50 km/h" -> leve 50; "90/60 km/h" -> leve 90 e pesado 60
  (o maior e o menor; a CET nao define a ordem, premissa documentada em docs/FONTES.md);
- sentido: o texto da CET so traz "(BAIRRO/CENTRO)" (de/para por bairro ou via), que nao da um
  azimute sem geometria de via; por isso `direction` e sempre "both" e `bearing` e nulo. O campo
  interno `_single` marca descricao de um unico sentido (sem "OPOSTO" e com um unico par
  "(A/B)"), usado so para herdar o sentido do OpenStreetMap na mesclagem.
"""
import hashlib
import re
import unicodedata

SOURCE = {
    "name": "CET-SP - Fiscalizacao Eletronica, Locais Fiscalizados",
    "license": "CC BY",
    "url": "https://dados.prefeitura.sp.gov.br/dataset/fiscalizacao-eletronica-do-transito",
    "attribution": "Companhia de Engenharia de Trafego (CET), Prefeitura de Sao Paulo",
}

REQUIRED_COLUMNS = ("CÓDIGO LOCAL", "DESATIVAÇÃO", "DESCRIÇÃO DO LOCAL", "LATITUDE",
                    "LONGITUDE", "ENQUADRAMENTO", "VELOCIDADE")
LIMIT_RANGE = (5, 130)
DIRECTION_PAIR = re.compile(r"\(([^()/]+)/([^()/]+)\)")


def norm(text):
    text = unicodedata.normalize("NFKD", (text or "").strip())
    return "".join(c for c in text if not unicodedata.combining(c)).upper()


def parse_float(text):
    try:
        value = float((text or "").strip().replace(",", "."))
    except ValueError:
        return None
    return value if value == value and abs(value) != float("inf") else None


def enquadramento(text):
    return {t.strip().upper() for t in (text or "").split(";") if t.strip()}


def classify(text):
    """'fixed' (fiscaliza velocidade), 'traffic_light' (so sinal/faixa) ou None."""
    tokens = enquadramento(text)
    if "V" in tokens:
        return "fixed"
    if tokens & {"A", "P"}:
        return "traffic_light"
    return None


def parse_speed(text):
    """(limit_light, limit_heavy). '60/50 km/h' -> (60, 50); '50 km/h' -> (50, None)."""
    numbers = [int(n) for n in re.findall(r"\d+", text or "")]
    numbers = [n for n in numbers if LIMIT_RANGE[0] <= n <= LIMIT_RANGE[1]]
    if not numbers:
        return None, None
    high, low = max(numbers), min(numbers)
    return high, (low if low < high else None)


def single_direction(description):
    """True se a descricao fala de um unico sentido (um par '(A/B)', sem 'OPOSTO')."""
    text = norm(description)
    return "OPOSTO" not in text and len(DIRECTION_PAIR.findall(text)) == 1


def make_id(code):
    return "cetsp-" + hashlib.sha256(("cetsp|" + code.strip()).encode("utf-8")).hexdigest()[:10]


def new_stats():
    return {k: 0 for k in (
        "cetsp_rows", "cetsp_discarded_inactive", "cetsp_discarded_not_speed_or_light",
        "cetsp_discarded_invalid_coordinates", "cetsp_discarded_out_of_brazil",
        "cetsp_discarded_near_official", "cetsp_discarded_duplicates",
        "cetsp_limit_null", "cetsp_single_direction")}


def validate_header(fieldnames):
    missing = [c for c in REQUIRED_COLUMNS if c not in (fieldnames or [])]
    if missing:
        raise ValueError("colunas ausentes no CSV da CET-SP: " + ", ".join(missing))


def convert(rows, in_brazil, stats):
    """Lista de radares (esquema do radars.json, sem ordenar) a partir das linhas do CSV."""
    radars = []
    for row in rows:
        stats["cetsp_rows"] += 1
        if (row.get("DESATIVAÇÃO") or "").strip():
            stats["cetsp_discarded_inactive"] += 1
            continue
        rtype = classify(row.get("ENQUADRAMENTO"))
        if rtype is None:
            stats["cetsp_discarded_not_speed_or_light"] += 1
            continue
        lat, lon = parse_float(row.get("LATITUDE")), parse_float(row.get("LONGITUDE"))
        if lat is None or lon is None:
            stats["cetsp_discarded_invalid_coordinates"] += 1
            continue
        if not in_brazil(lat, lon):
            stats["cetsp_discarded_out_of_brazil"] += 1
            continue
        light, heavy = parse_speed(row.get("VELOCIDADE"))
        if light is None:
            stats["cetsp_limit_null"] += 1
        single = single_direction(row.get("DESCRIÇÃO DO LOCAL"))
        stats["cetsp_single_direction"] += single
        radars.append({
            "id": make_id(row.get("CÓDIGO LOCAL") or ""),
            "lat": round(lat, 6), "lon": round(lon, 6), "type": rtype,
            "direction": "both", "bearing": None,
            "limit_light": light, "limit_heavy": heavy,
            "source": "cetsp", "highway": None, "km": None, "uf": "SP",
            "_single": single,
        })
    return radars
