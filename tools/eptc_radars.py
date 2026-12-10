"""Converte "Localizacao de Equipamentos de Fiscalizacao" da EPTC (Porto Alegre, ObservaMOB) em radares.

Fonte: Empresa Publica de Transporte e Circulacao (EPTC), pagina do ObservaMOB
(https://prefeitura.poa.br/eptc/projetos/observamob): "Os dados sao abertos, de uso livre, e permitida a
reproducao, distribuicao e adaptacao, desde que citada a fonte: Empresa Publica de Transporte e Circulacao - EPTC".
Nao ha licenca nomeada (CC etc.); o termo da pagina e a base de uso e esta registrado em docs/LICENCAS.md.
O arquivo e o .dbf do shapefile "MEV_AAAAMMDD" (atributos LATITUD/LONGITU em texto decimal, WGS84), lido aqui
por um leitor dBase III minimo (stdlib); a geometria do .shp nao e usada. Funcoes puras.

Regras (cada uma tem teste):
- CONTROL "Fixo Controlador (Pardal)" -> fixed; "Fixo Redutor (Lombada)" -> speed_bump; "DAS (...)" (dispositivo de
  avanco de sinal) -> traffic_light; "Medidor Portatil (Radar)" e ponto de uso eventual de radar movel: nao e
  equipamento fixo, e descartado e contado (nao se promete radar onde ele pode nao estar);
- so SITUACA "Ativo"; limite de LIMITEK ("40km/h_60km/h": maior = leve, menor = pesado);
- SENTIDO (NS, SN, BC, CB...) e um par de sentidos, nao azimute: `direction` "both", `bearing` nulo; um sentido
  so (`_single`) quando SENTIDO nao e "N/A", "Cruzamento" nem vazio.
"""
import hashlib
import struct
import unicodedata

import cetsp_radars

SOURCE = {
    "name": "EPTC - Localizacao de Equipamentos de Fiscalizacao (Porto Alegre, ObservaMOB)",
    "license": "dados abertos, uso livre com citacao da fonte",
    "url": "https://prefeitura.poa.br/eptc/projetos/observamob",
    "attribution": "Empresa Publica de Transporte e Circulacao (EPTC), Prefeitura de Porto Alegre",
}
UF = "RS"
REQUIRED_COLUMNS = ("IDLcMEV", "LATITUD", "LONGITU", "SENTIDO", "LIMITEK", "CONTROL", "SITUACA")


def norm(text):
    text = unicodedata.normalize("NFKD", (text or "").strip())
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def read_dbf(path):
    """Linhas do .dbf (dBase III) como dicts {campo: texto}; so campos de texto/numero/data (suficiente aqui)."""
    with open(path, "rb") as handle:
        data = handle.read()
    if len(data) < 33:
        raise ValueError("dbf da EPTC vazio ou truncado")
    count, header_len, record_len = struct.unpack("<IHH", data[4:12])
    fields, offset = [], 32
    while offset < header_len - 1 and data[offset] != 0x0D:
        name = data[offset:offset + 11].split(b"\0")[0].decode("ascii", "replace")
        fields.append((name, data[offset + 16]))
        offset += 32
    names = [n for n, _ in fields]
    missing = [c for c in REQUIRED_COLUMNS if c not in names]
    if missing:
        raise ValueError("colunas ausentes no dbf da EPTC: " + ", ".join(missing))
    rows = []
    for i in range(count):
        record = data[header_len + i * record_len: header_len + (i + 1) * record_len]
        if len(record) < record_len:
            raise ValueError("dbf da EPTC truncado")
        if record[:1] == b"*":  # registro apagado
            continue
        pos, row = 1, {}
        for name, length in fields:
            row[name] = record[pos:pos + length].decode("latin-1").strip()
            pos += length
        rows.append(row)
    return rows


def classify(text):
    value = norm(text)
    if "portatil" in value:
        return "portable"
    if "controlador" in value:
        return "fixed"
    if "redutor" in value or "lombada" in value:
        return "speed_bump"
    if value.startswith("das"):
        return "traffic_light"
    return None


def single_direction(text):
    return norm(text) not in ("", "n/a", "cruzamento")


def make_id(code):
    return "eptc-" + hashlib.sha256(("eptc|" + code.strip()).encode("utf-8")).hexdigest()[:10]


def new_stats():
    return {k: 0 for k in (
        "eptc_rows", "eptc_discarded_inactive", "eptc_discarded_portable", "eptc_discarded_unknown_type",
        "eptc_discarded_invalid_coordinates", "eptc_discarded_out_of_brazil",
        "eptc_discarded_near_official", "eptc_discarded_duplicates", "eptc_limit_null", "eptc_single_direction")}


def convert(rows, in_brazil, stats):
    radars = []
    for row in rows:
        stats["eptc_rows"] += 1
        if norm(row.get("SITUACA")) != "ativo":
            stats["eptc_discarded_inactive"] += 1
            continue
        rtype = classify(row.get("CONTROL"))
        if rtype == "portable":
            stats["eptc_discarded_portable"] += 1
            continue
        if rtype is None:
            stats["eptc_discarded_unknown_type"] += 1
            continue
        lat, lon = cetsp_radars.parse_float(row.get("LATITUD")), cetsp_radars.parse_float(row.get("LONGITU"))
        if lat is None or lon is None:
            stats["eptc_discarded_invalid_coordinates"] += 1
            continue
        if not in_brazil(lat, lon):
            stats["eptc_discarded_out_of_brazil"] += 1
            continue
        light, heavy = cetsp_radars.parse_speed((row.get("LIMITEK") or "").replace("_", "/"))
        if light is None:
            stats["eptc_limit_null"] += 1
        single = single_direction(row.get("SENTIDO"))
        stats["eptc_single_direction"] += single
        radars.append({
            "id": make_id(row.get("IDLcMEV") or ""),
            "lat": round(lat, 6), "lon": round(lon, 6), "type": rtype,
            "direction": "both", "bearing": None,
            "limit_light": light, "limit_heavy": heavy,
            "source": "eptc", "highway": None, "km": None, "uf": UF,
            "_single": single,
        })
    return radars
