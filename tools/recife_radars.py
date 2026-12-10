"""Converte "Equipamentos de Monitoramento e Fiscalizacao de Transito" de Recife (CTTU) em radares do radars.json.

Fonte: portal de dados abertos da Prefeitura do Recife
(https://dados.recife.pe.gov.br/dataset/equipamentos-de-monitoramento-e-fiscalizacao-de-transito),
licenca Open Data Commons Open Database License (ODbL, `odc-odbl` na API CKAN); CSV com ';'. Somente stdlib.
Funcoes puras: sem rede, sem relogio.

Regras (cada uma tem teste):
- so equipamento FIXO com velocidade fiscalizada informada vira radar `fixed`; MOVEL (o dicionario cita, o
  CSV de 2026-03 so tem FIXO) e linha sem velocidade sao descartados e contados;
- latitude/longitude decimais com ponto (datum nao declarado: tratado como WGS84, premissa documentada);
- velocidade_fiscalizada e texto ("60 Km/h", "40 km/h e 60 Km/h"): maior valor = leve, menor = pesado,
  mesma premissa da CET-SP;
- sentido_fiscalizacao traz bairro/direcao ("DOIS SENTIDOS", "SUBURBIO"): `direction` sempre "both",
  `bearing` nulo; um sentido so (`_single`) quando nao e "DOIS SENTIDOS" nem "-" nem vazio.
- o CSV tem acentos corrompidos na origem (ex.: "JOS ESTELITA"); o endereco nao entra no radars.json.
"""
import hashlib
import re
import unicodedata

import cetsp_radars

SOURCE = {
    "name": "CTTU - Equipamentos de Monitoramento e Fiscalizacao de Transito (Recife)",
    "license": "ODbL 1.0",
    "url": "https://dados.recife.pe.gov.br/dataset/equipamentos-de-monitoramento-e-fiscalizacao-de-transito",
    "attribution": "Prefeitura do Recife / CTTU",
}
UF = "PE"
REQUIRED_COLUMNS = ("tipo_equipamento", "numero_serie_fabricante", "identificacao_equipamento",
                    "sentido_fiscalizacao", "latitude", "longitude", "velocidade_fiscalizada")


def norm(text):
    text = unicodedata.normalize("NFKD", (text or "").strip())
    return "".join(c for c in text if not unicodedata.combining(c)).upper()


def make_id(row):
    key = "|".join((row.get(k) or "").strip() for k in (
        "identificacao_equipamento", "numero_serie_fabricante", "latitude", "longitude"))
    return "recife-" + hashlib.sha256(("recife|" + key).encode("utf-8")).hexdigest()[:10]


def single_direction(text):
    return norm(text) not in ("", "-", "DOIS SENTIDOS")


def new_stats():
    return {k: 0 for k in (
        "recife_rows", "recife_discarded_not_fixed", "recife_discarded_no_speed",
        "recife_discarded_invalid_coordinates", "recife_discarded_out_of_brazil",
        "recife_discarded_near_official", "recife_discarded_duplicates", "recife_single_direction")}


def validate_header(fieldnames):
    missing = [c for c in REQUIRED_COLUMNS if c not in (fieldnames or [])]
    if missing:
        raise ValueError("colunas ausentes no CSV de Recife: " + ", ".join(missing))


def convert(rows, in_brazil, stats):
    radars = []
    for row in rows:
        stats["recife_rows"] += 1
        if norm(row.get("tipo_equipamento")) != "FIXO":
            stats["recife_discarded_not_fixed"] += 1
            continue
        light, heavy = cetsp_radars.parse_speed(row.get("velocidade_fiscalizada"))
        if light is None:
            stats["recife_discarded_no_speed"] += 1
            continue
        lat, lon = cetsp_radars.parse_float(row.get("latitude")), cetsp_radars.parse_float(row.get("longitude"))
        if lat is None or lon is None:
            stats["recife_discarded_invalid_coordinates"] += 1
            continue
        if not in_brazil(lat, lon):
            stats["recife_discarded_out_of_brazil"] += 1
            continue
        single = single_direction(row.get("sentido_fiscalizacao"))
        stats["recife_single_direction"] += single
        radars.append({
            "id": make_id(row),
            "lat": round(lat, 6), "lon": round(lon, 6), "type": "fixed",
            "direction": "both", "bearing": None,
            "limit_light": light, "limit_heavy": heavy,
            "source": "recife", "highway": None, "km": None, "uf": UF,
            "_single": single,
        })
    return radars
