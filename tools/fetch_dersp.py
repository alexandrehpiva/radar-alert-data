"""Baixa a planilha "Radar" do DER-SP (rodovias estaduais, CC BY 4.0) do portal de dados abertos do Estado.

Uso: python3 tools/fetch_dersp.py --out data/dersp-radares.xlsx
O recurso e descoberto pela API CKAN (pacote `radar`): o XLSX do conjunto. Confere o cabecalho e
escreve ao lado um .sha256 com checksum, URL e data de modificacao do conjunto.
Falha com codigo != 0 se a fonte estiver fora do formato.
"""
import argparse
import hashlib
import json
import os
import sys
import tempfile
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dersp_radars  # noqa: E402

PACKAGE_URL = "https://dadosabertos.sp.gov.br/api/3/action/package_show?id=radar"
USER_AGENT = "radar-alert-pipeline/0.1"
MAX_BYTES = 10 * 1024 * 1024
MIN_ROWS = 500


def pick_xlsx(package):
    if not package.get("success"):
        raise ValueError("resposta da API CKAN sem success=true")
    candidates = [r for r in package["result"]["resources"]
                  if str(r.get("format", "")).strip().lstrip(".").upper() == "XLSX"]
    if not candidates:
        raise ValueError("nenhum recurso XLSX no conjunto 'radar'")
    return candidates[0]


def validate(path):
    rows = [r for r in dersp_radars.read_xlsx(path) if (r.get("Código") or "").strip()]
    if len(rows) < MIN_ROWS:
        raise ValueError("planilha do DER-SP com menos de %d radares (%d)" % (MIN_ROWS, len(rows)))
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
    resource = pick_xlsx(package)
    result = package["result"]
    print("recurso: %s %s (conjunto atualizado em %s, licenca %s)" % (
        resource["name"], resource["url"], result.get("metadata_modified"), result.get("license_id")))
    raw = _get(resource["url"])
    with tempfile.NamedTemporaryFile(suffix=".xlsx") as tmp:
        tmp.write(raw)
        tmp.flush()
        rows = validate(tmp.name)
    with open(args.out, "wb") as handle:
        handle.write(raw)
    digest = hashlib.sha256(raw).hexdigest()
    with open(args.out + ".sha256", "w", encoding="utf-8") as handle:
        handle.write("%s  %s\n# fonte: %s\n# metadata_modified: %s\n# licenca: %s\n" % (
            digest, os.path.basename(args.out), resource["url"], result.get("metadata_modified"),
            result.get("license_id")))
    print("gravado %d bytes (%d radares) em %s sha256=%s" % (len(raw), rows, args.out, digest))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001
        print("ERRO: %s" % error, file=sys.stderr)
        sys.exit(1)
