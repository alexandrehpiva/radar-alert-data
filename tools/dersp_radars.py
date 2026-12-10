"""Converte a planilha "Radar" do DER-SP (rodovias estaduais) em radares do radars.json.

Fonte: Departamento de Estradas de Rodagem do Estado de Sao Paulo (DER-SP), portal de dados abertos
do Estado (https://dadosabertos.sp.gov.br/dataset/radar), licenca CC BY 4.0. Somente stdlib
(le o .xlsx com zipfile + xml). Funcoes puras: sem rede, sem relogio.

Regras (cada uma tem teste):
- linha sem codigo (a planilha traz linhas vazias) e descartada e contada; Cancelamento
  preenchido = descartada;
- tipo pelo prefixo do codigo da coluna Tipo: C* (CEV, CEC) -> fixed; R* (REV, REC) -> speed_bump
  (redutor eletronico, mesma regra da ANTT). A legenda das siglas nao e publicada: [nao confirmado];
- a planilha nao traz limite de velocidade: limit_* nulos;
- `Faixas` lista as faixas por ponto cardeal (ex.: "N-1, S-1"). Dois sentidos -> direction "both";
  o azimute nunca e inventado a partir do ponto cardeal (a rodovia nem sempre corre no eixo), entao
  `bearing` e nulo. O campo interno `_single` marca equipamento de um unico sentido (so um ponto
  cardeal), usado so para herdar o sentido do OpenStreetMap na mesclagem.
"""
import hashlib
import re
import xml.etree.ElementTree as ET
import zipfile

SOURCE = {
    "name": "DER-SP - Radar (rodovias estaduais)",
    "license": "CC BY 4.0",
    "url": "https://dadosabertos.sp.gov.br/dataset/radar",
    "attribution": "Departamento de Estradas de Rodagem do Estado de Sao Paulo (DER-SP)",
}

HEADER = ("Tipo", "Código", "Rodovia", "Km", "Faixas", "Município", "Cancelamento", "Coordenadas")
MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
COORDS = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")


def read_xlsx(path):
    """Primeira planilha como lista de dicts {cabecalho: texto}. Valida o cabecalho."""
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(MAIN + "si"):
                shared.append("".join(t.text or "" for t in si.iter(MAIN + "t")))
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    table = []
    for row in sheet.iter(MAIN + "row"):
        cells = {}
        for c in row.findall(MAIN + "c"):
            col = re.match(r"[A-Z]+", c.get("r")).group()
            v = c.find(MAIN + "v")
            if c.get("t") == "inlineStr":
                cells[col] = "".join(t.text or "" for t in c.iter(MAIN + "t"))
            elif v is None:
                cells[col] = ""
            else:
                cells[col] = shared[int(v.text)] if c.get("t") == "s" else v.text
        table.append(cells)
    if not table:
        raise ValueError("planilha do DER-SP vazia")
    names = {col: (text or "").strip() for col, text in table[0].items()}
    missing = [h for h in HEADER if h not in names.values()]
    if missing:
        raise ValueError("colunas ausentes na planilha do DER-SP: " + ", ".join(missing))
    return [{names[col]: text for col, text in r.items() if col in names} for r in table[1:]]


def classify(tipo):
    prefix = (tipo or "").strip().upper()[:1]
    return {"C": "fixed", "R": "speed_bump"}.get(prefix)


def parse_coordinates(text):
    match = COORDS.match(text or "")
    return (float(match.group(1)), float(match.group(2))) if match else (None, None)


def cardinal_points(faixas):
    return {t.strip()[:1].upper() for t in (faixas or "").split(",") if t.strip()}


def single_direction(faixas):
    return len(cardinal_points(faixas)) == 1


def make_id(code):
    return "dersp-" + hashlib.sha256(("dersp|" + code.strip()).encode("utf-8")).hexdigest()[:10]


def new_stats():
    return {k: 0 for k in (
        "dersp_rows", "dersp_discarded_empty", "dersp_discarded_cancelled",
        "dersp_discarded_unknown_type", "dersp_discarded_invalid_coordinates",
        "dersp_discarded_out_of_brazil", "dersp_discarded_near_official",
        "dersp_discarded_duplicates", "dersp_single_direction")}


def convert(rows, in_brazil, stats):
    radars = []
    for row in rows:
        code = (row.get("Código") or "").strip()
        if not code:
            stats["dersp_discarded_empty"] += 1
            continue
        stats["dersp_rows"] += 1
        if (row.get("Cancelamento") or "").strip():
            stats["dersp_discarded_cancelled"] += 1
            continue
        rtype = classify(row.get("Tipo"))
        if rtype is None:
            stats["dersp_discarded_unknown_type"] += 1
            continue
        lat, lon = parse_coordinates(row.get("Coordenadas"))
        if lat is None:
            stats["dersp_discarded_invalid_coordinates"] += 1
            continue
        if not in_brazil(lat, lon):
            stats["dersp_discarded_out_of_brazil"] += 1
            continue
        try:
            km = round(float(row.get("Km")), 3)
        except (TypeError, ValueError):
            km = None
        single = single_direction(row.get("Faixas"))
        stats["dersp_single_direction"] += single
        radars.append({
            "id": make_id(code),
            "lat": round(lat, 6), "lon": round(lon, 6), "type": rtype,
            "direction": "both", "bearing": None,
            "limit_light": None, "limit_heavy": None,
            "source": "dersp", "highway": (row.get("Rodovia") or "").strip() or None,
            "km": km, "uf": "SP", "_single": single,
        })
    return radars
