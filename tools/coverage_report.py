#!/usr/bin/env python3
"""Tabelas de cobertura por UF em Markdown: radares por fonte (do radars.json) e % de via com maxspeed (do osm_coverage).

Uso: python3 -I tools/coverage_report.py --radars out/radars.json [--osm-coverage cov-norte.json --osm-coverage cov-sul.json ...]
Somente stdlib. As tabelas entram em docs/COBERTURA.md; rode de novo a cada atualizacao grande da base.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uf_lookup  # noqa: E402

SOURCE_COLUMNS = (("antt", "ANTT"), ("dersp", "DER-SP"), ("cetsp", "CET-SP"), ("municipal", "Prefeituras"), ("osm", "OSM"))
MUNICIPAL = {"pbh", "recife", "eptc"}
CLASS_COLUMNS = ("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential")


def count_by_uf(radars):
    """{uf: {antt, dersp, cetsp, municipal, osm, total}}; radar sem uf vai para a chave None."""
    out = {}
    for r in radars:
        row = out.setdefault(r.get("uf"), {key: 0 for key, _ in SOURCE_COLUMNS} | {"total": 0})
        key = "municipal" if r["source"] in MUNICIPAL else r["source"]
        row[key] += 1
        row["total"] += 1
    return out


def merge_coverage(documents):
    """Une os JSON do osm_coverage (cada UF vem de um so extrato regional)."""
    merged = {}
    for doc in documents:
        merged.update(doc)
    return merged


def radars_table(counts):
    head = "| UF | " + " | ".join(name for _, name in SOURCE_COLUMNS) + " | Total |"
    lines = [head, "|---|" + "---:|" * (len(SOURCE_COLUMNS) + 1)]
    totals = {key: 0 for key, _ in SOURCE_COLUMNS} | {"total": 0}
    for uf in uf_lookup.UFS:
        row = counts.get(uf) or {key: 0 for key, _ in SOURCE_COLUMNS} | {"total": 0}
        lines.append("| %s | " % uf + " | ".join(str(row[key]) for key, _ in SOURCE_COLUMNS) + " | %d |" % row["total"])
        for key in totals:
            totals[key] += row[key]
    unassigned = counts.get(None)
    if unassigned:
        lines.append("| sem UF | " + " | ".join(str(unassigned[key]) for key, _ in SOURCE_COLUMNS) + " | %d |" % unassigned["total"])
        for key in totals:
            totals[key] += unassigned[key]
    lines.append("| **Brasil** | " + " | ".join("**%d**" % totals[key] for key, _ in SOURCE_COLUMNS) + " | **%d** |" % totals["total"])
    return "\n".join(lines)


def maxspeed_table(coverage):
    head = "| UF | km de via* | OSM nos de radar | % com maxspeed (todas) | " + " | ".join(CLASS_COLUMNS) + " |"
    lines = [head, "|---|---:|---:|---:|" + "---:|" * len(CLASS_COLUMNS)]
    for uf in uf_lookup.UFS:
        row = coverage.get(uf)
        if not row:
            lines.append("| %s | n/d | n/d | n/d | " % uf + " | ".join("n/d" for _ in CLASS_COLUMNS) + " |")
            continue
        cells = []
        for cls in CLASS_COLUMNS:
            info = row["classes"].get(cls)
            cells.append("%.1f" % info["pct_explicit"] if info else "-")
        lines.append("| %s | %.0f | %d | %s | " % (uf, row["km"], row["cameras"],
                                                  "%.1f" % row["pct_explicit"] if row["pct_explicit"] is not None else "-")
                     + " | ".join(cells) + " |")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--radars", required=True)
    ap.add_argument("--osm-coverage", action="append", default=[])
    args = ap.parse_args(argv)
    with open(args.radars, encoding="utf-8") as handle:
        counts = count_by_uf(json.load(handle))
    print(radars_table(counts))
    if args.osm_coverage:
        documents = []
        for path in args.osm_coverage:
            with open(path, encoding="utf-8") as handle:
                documents.append(json.load(handle))
        print()
        print(maxspeed_table(merge_coverage(documents)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
