"""Decide se uma nova versão da base deve ser publicada.

Uso: python3 tools/should_publish.py --new out/manifest.json [--previous previous.json]
Imprime "publish" ou "skip: <motivo>" e sai com 0; sai com 1 e "abort: <motivo>" se a nova base parecer quebrada
(nunca publica uma base vazia ou muito menor que a anterior por causa de uma falha da fonte).
"""

import argparse
import json
import sys

MIN_COUNT = 1000
MIN_RATIO_OF_PREVIOUS = 0.8


def decide(new: dict, previous: dict | None) -> tuple[str, str]:
    """Retorna (acao, motivo) com acao em {publish, skip, abort}."""
    count = int(new["count"])
    if count < MIN_COUNT:
        return "abort", f"base nova com apenas {count} radares (mínimo {MIN_COUNT})"
    if previous is None:
        return "publish", "primeira publicação"
    prev_count = int(previous["count"])
    if prev_count and count < prev_count * MIN_RATIO_OF_PREVIOUS:
        return "abort", f"queda de {prev_count} para {count} radares (mais de 20%)"
    if new["sha256"] == previous["sha256"]:
        return "skip", "base idêntica à última publicada"
    return "publish", f"base mudou ({prev_count} -> {count} radares)"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--new", required=True)
    parser.add_argument("--previous")
    args = parser.parse_args()
    with open(args.new, encoding="utf-8") as handle:
        new = json.load(handle)
    previous = None
    if args.previous:
        try:
            with open(args.previous, encoding="utf-8") as handle:
                previous = json.load(handle)
        except FileNotFoundError:
            previous = None
    action, reason = decide(new, previous)
    print(action if action == "publish" else f"{action}: {reason}")
    if action == "publish":
        print(reason, file=sys.stderr)
    return 1 if action == "abort" else 0


if __name__ == "__main__":
    sys.exit(main())
