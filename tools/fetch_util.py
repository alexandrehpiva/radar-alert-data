"""Utilitarios dos fetch_*.py novos: GET com limite de bytes e arquivo .sha256 ao lado do dado baixado."""
import hashlib
import os
import urllib.request

# O portal da PBH recusa (403) o User-Agent padrao de ferramentas; um UA proprio identificado passa.
USER_AGENT = "radar-alert-pipeline/0.1 (+https://github.com/alexandrehpiva/radar-alert-data)"


def http_get(url, max_bytes, timeout=90):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (https fixo)
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("arquivo maior que o limite esperado")
    return data


def write_with_sidecar(path, raw, **meta):
    """Grava `raw` em `path` e `<path>.sha256` (checksum + fonte, data e licenca). Devolve o sha256."""
    with open(path, "wb") as handle:
        handle.write(raw)
    digest = hashlib.sha256(raw).hexdigest()
    lines = ["%s  %s" % (digest, os.path.basename(path))] + ["# %s: %s" % (k, v) for k, v in meta.items()]
    with open(path + ".sha256", "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    return digest
