"""Baixa o CSV mais recente de "Fiscalizacao Eletronica" da BHTrans (Prefeitura de Belo Horizonte, CC BY).

Uso: python3 tools/fetch_pbh.py --out pbh.csv
Um recurso CSV por mes (nome AAAAMMDD_fiscalizacao_eletronica); o mais recente e descoberto pela API CKAN.
Confere cabecalho e minimo de linhas; falha com codigo != 0 se a fonte estiver fora do formato.
"""
import argparse
import csv
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_util  # noqa: E402
import pbh_radars  # noqa: E402

PACKAGE_URL = "https://ckan.pbh.gov.br/api/3/action/package_show?id=fiscalizacao-eletronica"
MAX_BYTES = 5 * 1024 * 1024
MIN_ROWS = 100


def pick_latest_csv(package):
    """CSV de dados mais recente (por last_modified); ignora o dicionario em PDF."""
    if not package.get("success"):
        raise ValueError("resposta da API CKAN sem success=true")
    candidates = [r for r in package["result"]["resources"]
                  if str(r.get("format", "")).strip().lstrip(".").upper() == "CSV"
                  and "fiscalizacao_eletronica" in str(r.get("name", "")).lower()]
    if not candidates:
        raise ValueError("nenhum recurso CSV de fiscalizacao eletronica no conjunto")
    return max(candidates, key=lambda r: (r.get("last_modified") or r.get("created") or "", r.get("name", "")))


def validate(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";")
    pbh_radars.validate_header(reader.fieldnames)
    rows = list(reader)
    if len(rows) < MIN_ROWS:
        raise ValueError("CSV da BHTrans com menos de %d linhas (%d)" % (MIN_ROWS, len(rows)))
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    package = json.loads(fetch_util.http_get(PACKAGE_URL, MAX_BYTES))
    resource = pick_latest_csv(package)
    print("recurso: %s (last_modified=%s) %s" % (resource["name"], resource.get("last_modified"), resource["url"]))
    raw = fetch_util.http_get(resource["url"], MAX_BYTES)
    rows = validate(raw)
    digest = fetch_util.write_with_sidecar(
        args.out, raw, fonte=resource["url"], last_modified=resource.get("last_modified"),
        licenca=package["result"].get("license_id"))
    print("gravado %d bytes (%d linhas) em %s sha256=%s" % (len(raw), rows, args.out, digest))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001
        print("ERRO: %s" % error, file=sys.stderr)
        sys.exit(1)
