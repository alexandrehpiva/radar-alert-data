"""Baixa a localizacao de equipamentos de fiscalizacao da EPTC (Porto Alegre, ObservaMOB) e grava o .dbf.

Uso: python3 tools/fetch_eptc.py --out eptc.dbf
O compartilhamento publico do ObservaMOB entrega um zip com `Dados espaciais/_MEV_AAAAMMDD.zip` (shapefile). Este
script extrai o .dbf (os atributos, com latitude/longitude, bastam). O endereco do compartilhamento e fixo no
codigo e pode mudar se a EPTC trocar o link: nesse caso o script falha com codigo != 0 (nunca grava lixo) e o
endereco novo se acha na pagina https://prefeitura.poa.br/eptc/projetos/observamob.
"""
import argparse
import io
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eptc_radars  # noqa: E402
import fetch_util  # noqa: E402

SHARE_URL = "https://drive.procempa.com.br/s/eNwpddbxXW7fN6B/download"
PAGE_URL = "https://prefeitura.poa.br/eptc/projetos/observamob"
MAX_BYTES = 5 * 1024 * 1024
MIN_ROWS = 50


def extract_dbf(outer_zip_bytes):
    """(nome, bytes) do .dbf mais recente dentro do zip externo (que traz um zip interno MEV_*)."""
    with zipfile.ZipFile(io.BytesIO(outer_zip_bytes)) as outer:
        inner_names = sorted(n for n in outer.namelist() if re.search(r"MEV_\d{8}\.zip$", n, re.IGNORECASE))
        if not inner_names:
            raise ValueError("zip da EPTC sem o shapefile MEV_AAAAMMDD")
        with zipfile.ZipFile(io.BytesIO(outer.read(inner_names[-1]))) as inner:
            dbfs = sorted(n for n in inner.namelist() if n.lower().endswith(".dbf"))
            if not dbfs:
                raise ValueError("shapefile da EPTC sem .dbf")
            return dbfs[-1], inner.read(dbfs[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    name, raw = extract_dbf(fetch_util.http_get(SHARE_URL, MAX_BYTES))
    with open(args.out, "wb") as handle:
        handle.write(raw)
    rows = eptc_radars.read_dbf(args.out)
    if len(rows) < MIN_ROWS:
        os.remove(args.out)
        raise ValueError("dbf da EPTC com menos de %d linhas (%d)" % (MIN_ROWS, len(rows)))
    digest = fetch_util.write_with_sidecar(
        args.out, raw, fonte=SHARE_URL, pagina=PAGE_URL, arquivo=name,
        licenca="dados abertos, uso livre com citacao da fonte EPTC (termo da pagina)")
    print("gravado %d bytes (%d linhas) em %s sha256=%s" % (len(raw), len(rows), args.out, digest))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # noqa: BLE001
        print("ERRO: %s" % error, file=sys.stderr)
        sys.exit(1)
