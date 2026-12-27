#!/usr/bin/env python3
"""
crossref_compare.py - Compare volume, issue and page with Crossref for every DOI.

Report only: never changes the dataset. Run it before each release and check every
difference against the article itself, because Crossref is sometimes wrong too.

Usage (from anywhere):
  python3 tools/crossref_compare.py

A difference that has been checked and should stay as it is goes in
notes/crossref_reviewed.csv (wikidata-id, field, ours, crossref, reason). It is then
left out of the report until either value changes.

Exit codes: 0 = comparison completed (even if differences were found),
            2 = incomplete, because Crossref could not be reached or lacks a DOI.
"""

import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLICATIONS_CSV = REPO_ROOT / "carlquist_publications.csv"
REVIEWED_CSV = REPO_ROOT / "notes" / "crossref_reviewed.csv"
FIELDS = ("volume", "issue", "page")
BATCH_SIZE = 40  # DOIs per request; one request per DOI gets rate-limited (HTTP 429)


def normalize(value) -> str:
    """Trim, and turn the various dash characters into a plain hyphen."""
    return re.sub(r"[\u2010-\u2015]", "-", str(value or "")).strip()


def fetch(dois: list[str]) -> dict:
    """Return {lowercase DOI: Crossref record} for one batch, retrying on errors."""
    query = urllib.parse.urlencode({
        "filter": ",".join(f"doi:{doi}" for doi in dois),
        "rows": len(dois),
        "select": "DOI,volume,issue,page",
    })
    request = urllib.request.Request(
        f"https://api.crossref.org/works?{query}",
        headers={"User-Agent": "crossref-compare/1.0"},
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                items = json.load(response)["message"]["items"]
            return {item["DOI"].lower(): item for item in items}
        except (OSError, ValueError, KeyError) as error:
            print(f"Crossref request failed (attempt {attempt + 1} of 3): {error}", file=sys.stderr)
            time.sleep(3 * (attempt + 1))
    return {}


def compare(rows: list[dict], crossref: dict, reviewed: set) -> tuple[list, list, int]:
    """Return (blank here, conflicting, number skipped as already reviewed)."""
    blank, conflicts, skipped = [], [], 0
    for row in rows:
        record = crossref.get(row["DOI"].strip().lower())
        if not record:
            continue
        for field in FIELDS:
            ours, theirs = normalize(row[field]), normalize(record.get(field))
            if not theirs or ours == theirs:
                continue
            # Crossref often gives only the first page; that agrees with our range.
            if field == "page" and ours.split("-")[0] == theirs:
                continue
            if (row["wikidata-id"], field, ours, theirs) in reviewed:
                skipped += 1
                continue
            entry = (row["wikidata-id"], field, ours, theirs, row["title"][:60])
            (conflicts if ours else blank).append(entry)
    return blank, conflicts, skipped


def main() -> int:
    with PUBLICATIONS_CSV.open(encoding="utf-8", newline="") as f:
        rows = [row for row in csv.DictReader(f) if row["DOI"].strip()]
    reviewed = set()
    if REVIEWED_CSV.exists():
        with REVIEWED_CSV.open(encoding="utf-8", newline="") as f:
            reviewed = {(r["wikidata-id"], r["field"], normalize(r["ours"]), normalize(r["crossref"]))
                        for r in csv.DictReader(f)}

    dois = [row["DOI"].strip().lower() for row in rows]
    crossref = {}
    for start in range(0, len(dois), BATCH_SIZE):
        crossref.update(fetch(dois[start:start + BATCH_SIZE]))
        time.sleep(0.5)

    blank, conflicts, skipped = compare(rows, crossref, reviewed)
    missing = [doi for doi in dois if doi not in crossref]

    print(f"Compared {len(dois) - len(missing)} of {len(dois)} records with DOIs.")
    print(f"\nConflicts ({len(conflicts)}): QID | field | ours | Crossref | title")
    for entry in conflicts:
        print("  " + " | ".join(entry))
    print(f"\nBlank here, present in Crossref ({len(blank)}): QID | field | Crossref | title")
    for qid, field, _, theirs, title in blank:
        print(f"  {qid} | {field} | {theirs} | {title}")
    if skipped:
        print(f"\nSkipped {skipped} difference(s) already listed in {REVIEWED_CSV.relative_to(REPO_ROOT)}.")
    if missing:
        print(f"\nINCOMPLETE: no Crossref record retrieved for {len(missing)} DOI(s):")
        for doi in missing:
            print(f"  {doi}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
