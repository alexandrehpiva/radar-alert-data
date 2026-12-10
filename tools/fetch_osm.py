"""Baixa do OpenStreetMap (Overpass API) os nos de fiscalizacao de transito do Brasil.

Uso: python3 -I tools/fetch_osm.py --out osm.json [--states SP,RJ]

Uma consulta por estado (as consultas do pais inteiro estouram o tempo do servidor publico).
Para cada no de radar (highway=speed_camera ou enforcement=maxspeed/traffic_signals/...)
traz tambem as vias que o contem, com geometria, para deduzir o sentido do trafego.
Tenta os espelhos em ordem, com espera crescente. Falha com codigo != 0 se o resultado
parecer quebrado (poucos radares): nunca entrega um arquivo que derrube a base.

Dados (c) colaboradores do OpenStreetMap, licenca ODbL 1.0 (https://www.openstreetmap.org/copyright).
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ENDPOINTS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)
USER_AGENT = "radar-alert-pipeline/0.1 (+https://github.com/alexandrehpiva/radar-alert-data)"
STATES = ("AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
          "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO")
MIN_NODES_ALL_BRAZIL = 5000
NODE_TAGS = ("highway", "enforcement", "maxspeed", "maxspeed:hgv", "direction", "traffic_calming")
WAY_TAGS = ("highway", "oneway", "junction", "maxspeed", "ref")
MAX_BYTES = 200 * 1024 * 1024


def build_query(state):
    return (
        '[out:json][timeout:250];'
        'area["ISO3166-2"="BR-%s"]->.a;'
        '(node["highway"="speed_camera"](area.a);'
        'node["enforcement"~"maxspeed|speed_camera|traffic_signals|red_light_camera|average_speed"](area.a);'
        ')->.c;'
        '.c out body;'
        'way(bn.c)["highway"];'
        'out body geom;'
    ) % state


def slim(elements, uf=None):
    """Mantem so o que a conversao usa (menos bytes, mesmo conteudo util).

    `uf` (sigla do estado da consulta) fica gravada em cada no: e o que permite gerar a base por UF.
    """
    out = []
    for e in elements:
        if e.get("type") == "node":
            tags = {k: e["tags"][k] for k in NODE_TAGS if k in e.get("tags", {})}
            node = {"type": "node", "id": e["id"], "lat": e["lat"], "lon": e["lon"], "tags": tags}
            if uf:
                node["uf"] = uf
            out.append(node)
        elif e.get("type") == "way" and e.get("geometry"):
            tags = {k: e["tags"][k] for k in WAY_TAGS if k in e.get("tags", {})}
            out.append({"type": "way", "id": e["id"], "nodes": e["nodes"],
                        "geometry": e["geometry"], "tags": tags})
    return out


def merge(chunks):
    """Une os resultados dos estados sem repetir (tipo, id); ordem deterministica."""
    seen = {}
    for chunk in chunks:
        for e in chunk:
            seen.setdefault((e["type"], e["id"]), e)
    return [seen[k] for k in sorted(seen)]


def validate(document, min_nodes):
    nodes = sum(1 for e in document["elements"] if e["type"] == "node")
    if nodes < min_nodes:
        raise ValueError("apenas %d nos de fiscalizacao (minimo %d): resultado parece incompleto"
                         % (nodes, min_nodes))
    return nodes


def _post(endpoint, query):
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    request = urllib.request.Request(endpoint, data=data, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=300) as response:  # noqa: S310 (https fixo)
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("resposta maior que o limite esperado")
    document = json.loads(raw)
    if "elements" not in document:
        raise ValueError("resposta sem elementos")
    if "error" in document.get("remark", "").lower():  # timeout/memoria: resultado parcial
        raise ValueError("servidor avisou: %s" % document["remark"])
    return document


def fetch_state(state, endpoints=ENDPOINTS, attempts=4, sleep=time.sleep):
    query = build_query(state)
    last = None
    for attempt in range(attempts):
        endpoint = endpoints[attempt % len(endpoints)]
        try:
            return _post(endpoint, query)
        except (urllib.error.URLError, OSError, ValueError) as error:
            last = error
            print("  %s via %s falhou (%s); nova tentativa" % (state, endpoint, error), file=sys.stderr)
            sleep(min(60, 5 * 2 ** attempt))
    raise RuntimeError("estado %s: esgotadas as tentativas (%s)" % (state, last))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--states", default=",".join(STATES))
    parser.add_argument("--min-nodes", type=int, default=None,
                        help="minimo de radares aceito (padrao: %d se for o Brasil todo, senao 1)"
                        % MIN_NODES_ALL_BRAZIL)
    args = parser.parse_args(argv)
    states = [s.strip().upper() for s in args.states.split(",") if s.strip()]
    unknown = [s for s in states if s not in STATES]
    if unknown:
        parser.error("estados desconhecidos: " + ", ".join(unknown))
    min_nodes = args.min_nodes if args.min_nodes is not None else (
        MIN_NODES_ALL_BRAZIL if len(states) == len(STATES) else 1)
    chunks, timestamp = [], ""
    for state in states:
        document = fetch_state(state)
        timestamp = max(timestamp, document.get("osm3s", {}).get("timestamp_osm_base", ""))
        chunks.append(slim(document["elements"], state))
        print("%s: %d elementos" % (state, len(chunks[-1])))
        time.sleep(2)
    result = {"timestamp_osm_base": timestamp, "states": states, "elements": merge(chunks)}
    nodes = validate(result, min_nodes)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, separators=(",", ":"))
    print("gravado %s: %d radares candidatos, base do OSM em %s" % (args.out, nodes, timestamp))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001
        print("ERRO: %s" % error, file=sys.stderr)
        sys.exit(1)
