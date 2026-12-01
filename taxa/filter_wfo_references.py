#!/usr/bin/env python3
"""Filter the WFO references table to the taxa listed in carlquist_wfo.csv.

Usage: filter_wfo_references.py TAXA_CSV WFO_REFERENCES_CSV OUTPUT_CSV
"""
import csv
import sys

csv.field_size_limit(10**9)
taxa_path, refs_path, out_path = sys.argv[1:4]

with open(taxa_path, encoding="utf-8", newline="") as f:
    ids = {r["taxonID"] for r in csv.DictReader(f)}

n = 0
with open(refs_path, encoding="utf-8", newline="") as src, \
     open(out_path, "w", encoding="utf-8", newline="") as out:
    reader = csv.DictReader(src)
    writer = csv.DictWriter(out, fieldnames=reader.fieldnames)
    writer.writeheader()
    for row in reader:
        if row["taxonID"] in ids:
            writer.writerow(row)
            n += 1
print(f"{len(ids)} taxa; wrote {n} reference rows to {out_path}")
