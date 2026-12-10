"""Baixa o CSV mais recente de "Dados dos Radares" da ANTT (dados abertos, CC BY) pela API CKAN.

Uso: python3 tools/fetch_antt.py --out data/antt-radares.csv
O nome do arquivo muda todo mês (ex.: dados-dos-radares10_2026.csv), então o recurso é descoberto pela API.
Falha com código != 0 se a fonte estiver fora do formato esperado: nunca publica lixo.
"""

import argparse
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_util  # noqa: E402

PACKAGE_URL = "https://dados.antt.gov.br/api/3/action/package_show?id=radar"
USER_AGENT = "radar-alert-pipeline/0.1"
EXPECTED_HEADER = ["tipo_de_radar", "rodovia", "uf", "sentido", "situacao", "latitude", "longitude"]
MAX_BYTES = 20 * 1024 * 1024


def pick_latest_csv(package: dict) -> dict:
    """Escolhe o recurso CSV 'Dados dos Radares' mais recente (por last_modified)."""
    if not package.get("success"):
        raise ValueError("resposta da API CKAN sem success=true")
    candidates = [
        r
        for r in package["result"]["resources"]
        if str(r.get("format", "")).upper() == "CSV" and "radares" in str(r.get("name", "")).lower()
    ]
    if not candidates:
        raise ValueError("nenhum recurso CSV 'Dados dos Radares' no conjunto")
    return max(candidates, key=lambda r: r.get("last_modified") or r.get("created") or "")


def check_header(raw: bytes) -> None:
    """Confere que as colunas esperadas existem no cabeçalho (ISO-8859-1, separador ';')."""
    first_line = raw.split(b"\n", 1)[0].decode("iso-8859-1").strip().lower()
    columns = first_line.split(";")
    missing = [c for c in EXPECTED_HEADER if c not in columns]
    if missing:
        raise ValueError(f"cabeçalho inesperado, faltam colunas: {missing}")


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response:  # noqa: S310 (https fixo)
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("arquivo maior que o limite esperado")
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    package = json.loads(_get(PACKAGE_URL))
    resource = pick_latest_csv(package)
    print(f"recurso: {resource['name']} (last_modified={resource.get('last_modified')}) {resource['url']}")
    raw = _get(resource["url"])
    check_header(raw)
    digest = fetch_util.write_with_sidecar(
        args.out, raw, fonte=resource["url"], last_modified=resource.get("last_modified"),
        licenca=package["result"].get("license_id"))
    print(f"gravado {len(raw)} bytes em {args.out} sha256={digest}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001
        print(f"ERRO: {error}", file=sys.stderr)
        sys.exit(1)
