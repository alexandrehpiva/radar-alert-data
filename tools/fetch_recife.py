"""Baixa o CSV de equipamentos de fiscalizacao de transito do Recife (CTTU, ODbL).

Uso: python3 tools/fetch_recife.py --out recife.csv
O recurso e descoberto pela API CKAN do portal de dados abertos da Prefeitura do Recife (o link do arquivo
redireciona para um armazenamento com URL assinada de 1 hora, entao so o da API e estavel).
"""
import argparse
import csv
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_util  # noqa: E402
import recife_radars  # noqa: E402

PACKAGE_URL = ("https://dados.recife.pe.gov.br/api/3/action/package_show"
               "?id=equipamentos-de-monitoramento-e-fiscalizacao-de-transito")
MAX_BYTES = 2 * 1024 * 1024
MIN_ROWS = 20


def pick_csv(package):
    """CSV 'Lista de Equipamentos de fiscalizacao de transito' (nao o de monitoramento nem o dicionario)."""
    if not package.get("success"):
        raise ValueError("resposta da API CKAN sem success=true")
    candidates = [r for r in package["result"]["resources"]
                  if str(r.get("format", "")).strip().lstrip(".").upper() == "CSV"
                  and "fiscaliza" in str(r.get("name", "")).lower()
                  and "dicion" not in str(r.get("name", "")).lower()]
    if not candidates:
        raise ValueError("nenhum recurso CSV de fiscalizacao no conjunto")
    return max(candidates, key=lambda r: r.get("last_modified") or r.get("created") or "")


def validate(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";")
    recife_radars.validate_header(reader.fieldnames)
    rows = list(reader)
    if len(rows) < MIN_ROWS:
        raise ValueError("CSV de Recife com menos de %d linhas (%d)" % (MIN_ROWS, len(rows)))
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    package = json.loads(fetch_util.http_get(PACKAGE_URL, MAX_BYTES))
    resource = pick_csv(package)
    print("recurso: %s (last_modified=%s)" % (resource["name"], resource.get("last_modified")))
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
