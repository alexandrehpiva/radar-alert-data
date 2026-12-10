"""Baixa a malha estadual do IBGE (UFs, qualidade intermediaria), usada so para achar a UF de um ponto.

Uso: python3 tools/fetch_ibge.py [--out data/ibge-malha-uf.geojson]
Confere que ha 27 UFs com poligonos; falha com codigo != 0 se a resposta estiver fora do formato.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_util  # noqa: E402
import uf_lookup  # noqa: E402

URL = ("https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?intrarregiao=UF"
       "&qualidade=intermediaria&formato=application/vnd.geo+json")
MAX_BYTES = 20 * 1024 * 1024


def validate(raw):
    """Devolve o numero de UFs da malha; ValueError se faltar UF, geometria ou codigo conhecido."""
    data = json.loads(raw)
    if data.get("type") != "FeatureCollection":
        raise ValueError("malha do IBGE nao e uma FeatureCollection")
    codes = set()
    for feature in data.get("features", []):
        code = (feature.get("properties") or {}).get("codarea")
        if code not in uf_lookup.UF_BY_CODE:
            raise ValueError("codarea desconhecido na malha do IBGE: %r" % (code,))
        if (feature.get("geometry") or {}).get("type") not in ("Polygon", "MultiPolygon"):
            raise ValueError("geometria invalida para a UF %s" % code)
        codes.add(code)
    if codes != set(uf_lookup.UF_BY_CODE):
        raise ValueError("malha do IBGE sem todas as 27 UFs (faltam %s)" % sorted(set(uf_lookup.UF_BY_CODE) - codes))
    return len(codes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=uf_lookup.DEFAULT_PATH)
    args = parser.parse_args()
    raw = fetch_util.http_get(URL, MAX_BYTES)
    count = validate(raw)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    digest = fetch_util.write_with_sidecar(args.out, raw, fonte=URL, uso="so para achar a UF de um ponto (radar sem UF na fonte)")
    print("gravado %d bytes (%d UFs) em %s sha256=%s" % (len(raw), count, args.out, digest))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001
        print("ERRO: %s" % error, file=sys.stderr)
        sys.exit(1)
