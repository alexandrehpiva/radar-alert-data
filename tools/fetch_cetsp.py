"""Baixa o CSV mais recente de "Fiscalizacao Eletronica - Locais Fiscalizados" da CET-SP (CC BY).

Uso: python3 tools/fetch_cetsp.py --out data/cetsp-locais-fiscalizados.csv
O recurso (um CSV por atualizacao semestral) e descoberto pela API CKAN do portal de dados abertos
da Prefeitura de Sao Paulo. Confere cabecalho e escreve ao lado do CSV um .sha256 com o checksum,
a URL e a data de modificacao do recurso. Falha com codigo != 0 se a fonte estiver fora do formato.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cetsp_radars  # noqa: E402

PACKAGE_URL = ("https://dados.prefeitura.sp.gov.br/api/3/action/package_show"
               "?id=fiscalizacao-eletronica-do-transito")
USER_AGENT = "radar-alert-pipeline/0.1"
MAX_BYTES = 10 * 1024 * 1024
MIN_ROWS = 500


def pick_latest_csv(package):
    """CSV 'Locais Fiscalizados' mais recente (por last_modified); ignora o dicionario de dados."""
    if not package.get("success"):
        raise ValueError("resposta da API CKAN sem success=true")
    candidates = [
        r for r in package["result"]["resources"]
        if str(r.get("format", "")).strip().lstrip(".").upper() == "CSV"
        and "locais fiscalizados" in str(r.get("name", "")).lower()
        and "dicion" not in str(r.get("name", "")).lower()
    ]
    if not candidates:
        raise ValueError("nenhum recurso CSV 'Locais Fiscalizados' no conjunto")
    return max(candidates, key=lambda r: r.get("last_modified") or r.get("created") or "")


def validate(raw):
    """Confere codificacao, colunas e um minimo de linhas ativas."""
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    cetsp_radars.validate_header(reader.fieldnames)
    rows = list(reader)
    if len(rows) < MIN_ROWS:
        raise ValueError("CSV da CET-SP com menos de %d linhas (%d)" % (MIN_ROWS, len(rows)))
    return len(rows)


def _get(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response:  # noqa: S310 (https fixo)
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("arquivo maior que o limite esperado")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    package = json.loads(_get(PACKAGE_URL))
    resource = pick_latest_csv(package)
    print("recurso: %s (last_modified=%s) %s" % (resource["name"], resource.get("last_modified"), resource["url"]))
    print("licenca: %s" % package["result"].get("license_id"))
    raw = _get(resource["url"])
    rows = validate(raw)
    with open(args.out, "wb") as handle:
        handle.write(raw)
    digest = hashlib.sha256(raw).hexdigest()
    with open(args.out + ".sha256", "w", encoding="utf-8") as handle:
        handle.write("%s  %s\n# fonte: %s\n# last_modified: %s\n# licenca: %s\n" % (
            digest, os.path.basename(args.out), resource["url"], resource.get("last_modified"),
            package["result"].get("license_id")))
    print("gravado %d bytes (%d linhas) em %s sha256=%s" % (len(raw), rows, args.out, digest))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001
        print("ERRO: %s" % error, file=sys.stderr)
        sys.exit(1)
