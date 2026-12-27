#!/usr/bin/env python3
"""
bump_version.py - Update version and date across all metadata files.

Usage:
  python3 tools/bump_version.py NEW_VERSION DATE      # bump version in all files
  python3 tools/bump_version.py --dry-run NEW_VERSION DATE
  python3 tools/bump_version.py --check               # verify all files are consistent
  python3 tools/bump_version.py --validate            # run data validation checks only
  python3 tools/bump_version.py --release VERSION     # create git tag + GitHub release

Examples:
  python3 tools/bump_version.py 1.2 2026-06-01
  python3 tools/bump_version.py --check
  python3 tools/bump_version.py --release 1.2
"""

import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path

# Files and the version/date fields they contain
FILES = {
    "CITATION.cff": {
        "version": (r"^version: .+$", "version: {version}"),
        "date": (r"^date-released: .+$", "date-released: {iso_date}"),
    },
    "README.md": {
        "version": (r"^\*\*Current Version:\*\* .+$", "**Current Version:** {version}"),
        "date": (r"^\*\*Released:\*\* .+$", "**Released:** {long_date}"),
    },
    "DATA_DICTIONARY.md": {
        "version": (r"^\*\*Version:\*\* .+$", "**Version:** {version}"),
        "date": (r"^\*\*Last Updated:\*\* .+$", "**Last Updated:** {long_date}"),
    },
    "dataset_metadata.json": None,  # handled separately
    ".zenodo.json": None,           # handled separately
    "datapackage.json": None,       # handled separately
}

# Script lives in tools/, repo root is one level up
REPO_ROOT = Path(__file__).parent.parent


def iso_to_long_date(iso_date: str) -> str:
    """Convert '2026-06-01' to 'June 1, 2026'."""
    dt = datetime.strptime(iso_date, "%Y-%m-%d")
    return dt.strftime("%B %-d, %Y")


def update_text_file(path: Path, patterns: dict, version: str, iso_date: str, long_date: str, dry_run: bool) -> list[str]:
    """Apply regex substitutions to a text file. Returns list of change descriptions."""
    text = path.read_text(encoding="utf-8")
    changes = []
    for field, (pattern, template) in patterns.items():
        replacement = template.format(version=version, iso_date=iso_date, long_date=long_date)
        new_text, count = re.subn(pattern, replacement, text, flags=re.MULTILINE)
        if count == 0:
            print(f"  WARNING: Pattern not found in {path.name}: {pattern}")
        elif new_text != text:
            changes.append(f"  {field}: updated")
            text = new_text
    if changes and not dry_run:
        path.write_text(text, encoding="utf-8")
    return changes


def update_json_file(path: Path, updates: dict, dry_run: bool) -> list[str]:
    """Update specific keys in a JSON file. Returns list of change descriptions."""
    data = json.loads(path.read_text(encoding="utf-8"))
    changes = []
    for key, value in updates.items():
        if key in data and data[key] != value:
            changes.append(f"  {key}: {data[key]!r} → {value!r}")
            data[key] = value
        elif key not in data:
            print(f"  WARNING: Key '{key}' not found in {path.name}")
    if changes and not dry_run:
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return changes


def validate_data() -> tuple[bool, list[str], list[str]]:
    """
    Run data integrity checks on the CSVs.
    Returns (passed, errors, warnings).
    Errors block --release. Warnings are reported but non-blocking.
    """
    errors = []
    warnings = []

    # ------------------------------------------------------------------ #
    # 1. Frictionless package validation                                   #
    # ------------------------------------------------------------------ #
    try:
        from frictionless import validate as fl_validate
        report = fl_validate(str(REPO_ROOT / "datapackage.json"))
        if not report.valid:
            for err in report.flatten(["rowNumber", "fieldNumber", "message"]):
                errors.append(f"Frictionless: row {err[0]}, field {err[1]}: {err[2]}")
    except ImportError:
        warnings.append("frictionless package not installed — skipping package validation (pip install frictionless)")

    # ------------------------------------------------------------------ #
    # 2. Load reference data                                               #
    # ------------------------------------------------------------------ #
    journals_path = REPO_ROOT / "carlquist_journals.csv"
    pubs_path = REPO_ROOT / "carlquist_publications.csv"

    if not journals_path.exists():
        errors.append("carlquist_journals.csv not found")
        return False, errors, warnings
    if not pubs_path.exists():
        errors.append("carlquist_publications.csv not found")
        return False, errors, warnings

    journal_titles = set()
    with journals_path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            title = row.get("journal-title", "").strip()
            if title:
                journal_titles.add(title)

    # ------------------------------------------------------------------ #
    # 3. Per-row checks on publications                                    #
    # ------------------------------------------------------------------ #
    issn_pattern = re.compile(r"^\d{4}-\d{3}[\dX]$")
    qid_pattern = re.compile(r"^Q\d+$")
    current_year = datetime.now().year

    with pubs_path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, start=2):  # row 1 = header
            pub_type = row.get("type", "").strip()
            container_title = row.get("container-title", "").strip()
            wikidata_id = row.get("wikidata-id", "").strip()
            issn = row.get("container-issn", "").strip()
            issued = row.get("issued", "").strip()
            title = row.get("title", f"row {i}")[:60]

            # 3a. FK: article-journal container-title must exist in journals CSV
            if pub_type == "article-journal":
                if not container_title:
                    errors.append(f"Row {i} ({title!r}): article-journal missing container-title")
                elif container_title not in journal_titles:
                    errors.append(f"Row {i} ({title!r}): container-title {container_title!r} not found in carlquist_journals.csv")

            # 3b. chapter must have container-title
            if pub_type == "chapter" and not container_title:
                warnings.append(f"Row {i} ({title!r}): chapter missing container-title")

            # Journal articles need a volume and pages; chapters need pages
            if pub_type == "article-journal" and not row.get("volume", "").strip():
                errors.append(f"Row {i} ({title!r}): article-journal missing volume")
            if pub_type in ("article-journal", "chapter") and not row.get("page", "").strip():
                errors.append(f"Row {i} ({title!r}): {pub_type} missing page")

            # 3c. wikidata-id format
            if wikidata_id and not qid_pattern.match(wikidata_id):
                errors.append(f"Row {i} ({title!r}): invalid wikidata-id {wikidata_id!r} (expected Q followed by digits)")

            # 3d. container-issn format
            if issn and not issn_pattern.match(issn):
                errors.append(f"Row {i} ({title!r}): invalid container-issn {issn!r} (expected NNNN-NNNX)")

            # 3e. issued year range
            if issued:
                try:
                    year = int(issued[:4])
                    if not (1950 <= year <= current_year):
                        warnings.append(f"Row {i} ({title!r}): issued year {year} outside expected range 1950–{current_year}")
                except ValueError:
                    warnings.append(f"Row {i} ({title!r}): could not parse issued year from {issued!r}")

    passed = len(errors) == 0
    return passed, errors, warnings


def print_validation_report(passed: bool, errors: list[str], warnings: list[str]):
    """Print a formatted validation report."""
    print("\nData validation report")
    print("=" * 55)

    if warnings:
        print(f"\nWarnings ({len(warnings)}):")
        for w in warnings:
            print(f"  ⚠  {w}")

    if errors:
        print(f"\nErrors ({len(errors)}):")
        for e in errors:
            print(f"  ✗  {e}")
    else:
        print("\n✓ No errors found.")

    if warnings and not errors:
        print(f"\n✓ Validation passed with {len(warnings)} warning(s).")
    elif passed:
        print("\n✓ Validation passed.")
    else:
        print(f"\n✗ Validation failed: {len(errors)} error(s) must be resolved before release.")

    print()


# Counts quoted in prose. Each file must mention each listed count at least once,
# and every mention must match the CSV. "Version History" sections are skipped
# because they record past counts. The lookbehind skips "post-2000 publications".
PUBLICATIONS_RE = r"(?<![-\d])(\d+) (?:scientific )?publications\b"
JOURNALS_RE = r"(\d+) journals\b"
PROSE_COUNTS = {
    "CITATION.cff": {"publications": [PUBLICATIONS_RE]},
    ".zenodo.json": {"publications": [PUBLICATIONS_RE]},
    "datapackage.json": {"publications": [PUBLICATIONS_RE]},
    "dataset_metadata.json": {"publications": [PUBLICATIONS_RE]},
    "README.md": {
        "publications": [PUBLICATIONS_RE],
        "journals": [JOURNALS_RE, r"journal lookup table \((\d+) records"],
        "authors": [r"(\d+) author records", r"author lookup table \((\d+) records"],
    },
    "DATA_DICTIONARY.md": {
        "publications": [PUBLICATIONS_RE],
        "journals": [JOURNALS_RE],
        "authors": [r"(\d+) author records", r"(\d+) records: Sherwin Carlquist"],
    },
    "CLAUDE.md": {
        "publications": [PUBLICATIONS_RE],
        "journals": [JOURNALS_RE],
        "authors": [r"(\d+) author records", r"Author lookup table \((\d+) records"],
    },
    "docs/collections/carlquist-publications.md": {
        "publications": [PUBLICATIONS_RE],
        "journals": [JOURNALS_RE],
        "authors": [r"(\d+) authors\b"],
    },
}


def count_csv_records(filename: str) -> int:
    """Number of data rows (excluding the header) in a CSV at the repo root."""
    with (REPO_ROOT / filename).open(encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.DictReader(f))


def check_prose_counts() -> bool:
    """Check publication, journal and author counts quoted in descriptive text."""
    actual = {
        "publications": count_csv_records("carlquist_publications.csv"),
        "journals": count_csv_records("carlquist_journals.csv"),
        "authors": count_csv_records("carlquist_authors.csv"),
    }
    print("\nChecking counts quoted in text (actual CSVs: "
          + ", ".join(f"{n} {label}" for label, n in actual.items()) + ")...\n")

    ok = True
    for fname, labels in PROSE_COUNTS.items():
        text = (REPO_ROOT / fname).read_text(encoding="utf-8")
        text = re.sub(r"^## Version History\n.*?(?=^## |\Z)", "", text, flags=re.MULTILINE | re.DOTALL)
        for label, patterns in labels.items():
            for pattern in patterns:
                found = {int(n) for n in re.findall(pattern, text)}
                if not found:
                    print(f"{fname}: {label} ✗ — pattern not found: {pattern}")
                    ok = False
                elif found != {actual[label]}:
                    print(f"{fname}: {label} ✗ — found {sorted(found)}, CSV has {actual[label]}")
                    ok = False
                else:
                    print(f"{fname}: {label}={actual[label]} ✓")
    return ok


# Coverage quoted outside the README field list. The named groups "n" and "total"
# (and "pct", where a percentage is given) are compared with the CSV named in the entry.
# Tuple: (file, pattern, CSV, fields). A row counts if any of the fields is filled in.
_PCT = r"(?P<pct>\d+)%"
_OF = r"(?P<n>\d+) of (?:the )?(?P<total>\d+)"
_PUBS = "carlquist_publications.csv"
COVERAGE = [
    ("DATA_DICTIONARY.md", rf"DOIs are present for {_PCT} of records \({_OF}", _PUBS, ["DOI"]),
    ("DATA_DICTIONARY.md", rf"Wikidata IDs are present for {_PCT} of publication records \({_OF}", _PUBS, ["wikidata-id"]),
    ("DATA_DICTIONARY.md", rf"against Wikidata\. Coverage: {_PCT} of records \({_OF}", _PUBS, ["wikidata-id"]),
    ("DATA_DICTIONARY.md", rf"\(OpenAlex ID\)\. Coverage: {_PCT} of records \({_OF}", _PUBS, ["openalex-id"]),
    ("DATA_DICTIONARY.md", rf"for {_OF} author records", "carlquist_authors.csv", ["wikidata-id"]),
    ("DATA_DICTIONARY.md", rf"ISBNs or OCLC numbers are present for {_OF} books and book chapters", _PUBS,
     ["container-ISBN", "container-OCLC-number"]),
    ("datapackage.json", rf"Digital Object Identifier\.[^\"]*Coverage is {_PCT} \({_OF}", _PUBS, ["DOI"]),
    ("datapackage.json", rf"OpenAlex work identifier\.[^\"]*Coverage is {_PCT} \({_OF}", _PUBS, ["openalex-id"]),
    ("CLAUDE.md", rf"\*\*Wikidata IDs:\*\* {_PCT} coverage \({_OF}", _PUBS, ["wikidata-id"]),
    ("CLAUDE.md", rf"\*\*OpenAlex IDs:\*\* {_PCT} coverage \({_OF}", _PUBS, ["openalex-id"]),
]

# Wording after a README percentage that limits it to some publication types.
README_SCOPES = {
    "": {"article-journal", "book", "chapter"},
    "of journal articles": {"article-journal"},
    "of books and chapters": {"book", "chapter"},
}
README_TYPES = {"Journal Articles": "article-journal", "Books": "book", "Book Chapters": "chapter"}


def percent(n: int, total: int) -> int:
    """Whole-number percentage, rounding halves up."""
    return (200 * n + total) // (2 * total) if total else 0


def check_coverage() -> bool:
    """Check coverage percentages and per-type record counts quoted in the documentation."""
    print("\nChecking coverage figures quoted in text...\n")
    tables = {}
    for name in (_PUBS, "carlquist_authors.csv"):
        with (REPO_ROOT / name).open(encoding="utf-8", newline="") as f:
            tables[name] = list(csv.DictReader(f))
    pubs = tables[_PUBS]
    problems = []
    checked = 0

    def filled(rows, fields):
        return sum(any((row[field] or "").strip() for field in fields) for row in rows)

    # README field list: every CSV field must be listed, and every percentage must match.
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for field in pubs[0]:
        m = re.search(rf"^- \*\*{re.escape(field)}\*\* - (.+)$", readme, re.MULTILINE)
        if not m:
            problems.append(f"README.md: {field} is not in the field list")
            continue
        pct = re.search(r"\(~?(\d+)%\s*([^;)]*)", m.group(1))
        if not pct:
            if field != "editor":  # described in words: "book chapters only"
                problems.append(f"README.md: {field} has no coverage percentage")
            continue
        scope = pct.group(2).strip()
        if scope not in README_SCOPES:
            problems.append(f"README.md: {field} has unrecognized wording {scope!r} (use one of {sorted(README_SCOPES)})")
            continue
        rows = [row for row in pubs if row["type"] in README_SCOPES[scope]]
        n = filled(rows, [field])
        checked += 1
        if int(pct.group(1)) != percent(n, len(rows)):
            problems.append(f"README.md: {field} says {pct.group(1)}%, CSV has {percent(n, len(rows))}% ({n} of {len(rows)})")

    # README publication breakdown by type.
    for label, pub_type in README_TYPES.items():
        n = sum(row["type"] == pub_type for row in pubs)
        m = re.search(rf"^- \*\*{label}:\*\* (\d+) records \(~?(\d+)%\)", readme, re.MULTILINE)
        checked += 1
        if not m:
            problems.append(f"README.md: {label} breakdown not found")
        elif (int(m.group(1)), int(m.group(2))) != (n, percent(n, len(pubs))):
            problems.append(f"README.md: {label} says {m.group(1)} ({m.group(2)}%), CSV has {n} ({percent(n, len(pubs))}%)")

    # Individual statements in other files.
    for fname, pattern, table, fields in COVERAGE:
        checked += 1
        label = "/".join(fields)
        m = re.search(pattern, (REPO_ROOT / fname).read_text(encoding="utf-8"))
        if not m:
            problems.append(f"{fname}: {label} coverage not found: {pattern}")
            continue
        rows = tables[table]
        if "books and book chapters" in pattern:
            rows = [row for row in rows if row["type"] in README_SCOPES["of books and chapters"]]
        n = filled(rows, fields)
        quoted = {k: int(v) for k, v in m.groupdict().items()}
        actual = {"n": n, "total": len(rows), "pct": percent(n, len(rows))}
        if any(actual[k] != v for k, v in quoted.items()):
            problems.append(f"{fname}: {label} says {m.group(0)[-60:]!r}, CSV has {n} of {len(rows)} ({actual['pct']}%)")

    for problem in problems:
        print(f"✗ {problem}")
    if not problems:
        print(f"✓ All {checked} coverage figures match the CSVs.")
    return not problems


def check_csv_counts():
    """Check actual CSV record/field counts against documented values."""
    import csv
    csv_path = REPO_ROOT / "carlquist_publications.csv"
    with csv_path.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        headers = next(reader)
        actual_fields = len(headers)
        actual_records = sum(1 for _ in reader)

    print(f"\nChecking record/field counts (actual CSV: {actual_records} records, {actual_fields} fields)...\n")

    ok = True

    # dataset_metadata.json
    meta = json.loads((REPO_ROOT / "dataset_metadata.json").read_text())
    doc_records = meta.get("records", "?")
    doc_fields = meta.get("fields", "?")
    records_ok = doc_records == actual_records
    fields_ok = doc_fields == actual_fields
    print(f"dataset_metadata.json:  records={doc_records} {'✓' if records_ok else f'✗ (CSV has {actual_records})'}  "
          f"fields={doc_fields} {'✓' if fields_ok else f'✗ (CSV has {actual_fields})'}")
    if not records_ok or not fields_ok:
        ok = False

    # README.md
    text = (REPO_ROOT / "README.md").read_text()
    for pattern, label in [
        (r"\((\d+) records, \d+ fields\)", "records"),
        (r"[Cc]ontains (\d+) fields", "fields"),
    ]:
        matches = re.findall(pattern, text)
        unique = set(int(m) for m in matches)
        expected = actual_records if label == "records" else actual_fields
        if not unique:
            print(f"README.md:              {label} — pattern not found")
        elif unique == {expected}:
            print(f"README.md:              {label}={expected} ✓")
        else:
            print(f"README.md:              {label} ✗ — found {unique}, CSV has {expected}")
            ok = False

    # DATA_DICTIONARY.md
    text = (REPO_ROOT / "DATA_DICTIONARY.md").read_text()
    for pattern, label in [
        (r"\*\*Records:\*\*\s+(\d+)", "records"),
        (r"\*\*Fields:\*\*\s+(\d+)", "fields"),
    ]:
        m = re.search(pattern, text)
        expected = actual_records if label == "records" else actual_fields
        if not m:
            print(f"DATA_DICTIONARY.md:     {label} — pattern not found")
        elif int(m.group(1)) == expected:
            print(f"DATA_DICTIONARY.md:     {label}={expected} ✓")
        else:
            print(f"DATA_DICTIONARY.md:     {label} ✗ — found {m.group(1)}, CSV has {expected}")
            ok = False

    if not check_prose_counts():
        ok = False
    if not check_coverage():
        ok = False

    print()
    if ok:
        print("✓ Record counts, field counts and coverage figures are consistent.")
    else:
        print("✗ Count mismatches found — update the files listed above.")

    return ok


def check_consistency() -> bool:
    """Check versions, dates, counts, coverage and data. Returns False if anything is wrong."""
    print("Checking version consistency across files...\n")
    results = {}

    # CITATION.cff
    text = (REPO_ROOT / "CITATION.cff").read_text()
    m = re.search(r"^version: (.+)$", text, re.MULTILINE)
    d = re.search(r"^date-released: (.+)$", text, re.MULTILINE)
    results["CITATION.cff"] = (m.group(1).strip() if m else "?", d.group(1).strip() if d else "?")

    # README.md
    text = (REPO_ROOT / "README.md").read_text()
    m = re.search(r"^\*\*Current Version:\*\* (.+)$", text, re.MULTILINE)
    d = re.search(r"^\*\*Released:\*\* (.+)$", text, re.MULTILINE)
    results["README.md"] = (m.group(1).strip() if m else "?", d.group(1).strip() if d else "?")

    # DATA_DICTIONARY.md
    text = (REPO_ROOT / "DATA_DICTIONARY.md").read_text()
    m = re.search(r"^\*\*Version:\*\* (.+)$", text, re.MULTILINE)
    d = re.search(r"^\*\*Last Updated:\*\* (.+)$", text, re.MULTILINE)
    results["DATA_DICTIONARY.md"] = (m.group(1).strip() if m else "?", d.group(1).strip() if d else "?")

    # dataset_metadata.json
    data = json.loads((REPO_ROOT / "dataset_metadata.json").read_text())
    results["dataset_metadata.json"] = (data.get("version", "?"), data.get("date_published", "?"))

    # .zenodo.json
    data = json.loads((REPO_ROOT / ".zenodo.json").read_text())
    results[".zenodo.json"] = ("(no version field)", data.get("publication_date", "?"))

    # datapackage.json
    data = json.loads((REPO_ROOT / "datapackage.json").read_text())
    results["datapackage.json"] = (data.get("version", "?"), "(no date field)")

    # Print results
    print(f"{'File':<25} {'Version':<12} {'Date'}")
    print("-" * 55)
    for fname, (ver, date) in results.items():
        print(f"{fname:<25} {ver:<12} {date}")

    # Check consistency
    versions = {v for f, (v, d) in results.items() if f not in (".zenodo.json",)}
    dates_iso = set()
    for fname, (ver, date) in results.items():
        if fname == "datapackage.json":
            continue
        if re.match(r"\d{4}-\d{2}-\d{2}", date):
            dates_iso.add(date)
        elif re.match(r"\w+ \d+, \d{4}", date):
            try:
                dt = datetime.strptime(date, "%B %d, %Y")
                dates_iso.add(dt.strftime("%Y-%m-%d"))
            except ValueError:
                pass

    print()
    if len(versions) == 1:
        print("✓ Versions are consistent.")
    else:
        print(f"✗ VERSION MISMATCH: {versions}")

    if len(dates_iso) == 1:
        print("✓ Dates are consistent.")
    else:
        print(f"✗ DATE MISMATCH: {dates_iso}")

    counts_ok = check_csv_counts()

    passed, errors, warnings = validate_data()
    print_validation_report(passed, errors, warnings)

    return len(versions) == 1 and len(dates_iso) == 1 and counts_ok and passed




def bump(version: str, iso_date: str, dry_run: bool = False):
    """Update version and date across all metadata files."""
    try:
        long_date = iso_to_long_date(iso_date)
    except ValueError:
        print(f"Error: Invalid date format '{iso_date}'. Use YYYY-MM-DD.")
        sys.exit(1)

    prefix = "[DRY RUN] " if dry_run else ""
    print(f"{prefix}Updating to version {version}, date {iso_date} ({long_date})\n")

    all_changes = {}

    # Text files
    text_files = {
        "CITATION.cff": FILES["CITATION.cff"],
        "README.md": FILES["README.md"],
        "DATA_DICTIONARY.md": FILES["DATA_DICTIONARY.md"],
    }
    for fname, patterns in text_files.items():
        path = REPO_ROOT / fname
        changes = update_text_file(path, patterns, version, iso_date, long_date, dry_run)
        all_changes[fname] = changes

    # dataset_metadata.json
    path = REPO_ROOT / "dataset_metadata.json"
    changes = update_json_file(path, {"version": version, "date_published": iso_date}, dry_run)
    all_changes["dataset_metadata.json"] = changes

    # .zenodo.json (date only, no version field)
    path = REPO_ROOT / ".zenodo.json"
    changes = update_json_file(path, {"publication_date": iso_date}, dry_run)
    all_changes[".zenodo.json"] = changes

    # datapackage.json (version only, no date field)
    path = REPO_ROOT / "datapackage.json"
    changes = update_json_file(path, {"version": version}, dry_run)
    all_changes["datapackage.json"] = changes

    # Print summary
    any_changes = False
    for fname, changes in all_changes.items():
        if changes:
            any_changes = True
            print(f"{fname}:")
            for c in changes:
                print(c)
        else:
            print(f"{fname}: no changes needed")

    if not any_changes:
        print("\nAll files already at the target version/date.")
    elif dry_run:
        print("\nDry run complete. Run without --dry-run to apply changes.")
    else:
        print(f"\nDone. Remember to:")
        print(f"  1. Add an entry to CHANGELOG.md for version {version}")
        print(f"  2. Run: python3 tools/bump_version.py --validate")
        print(f"  3. Verify record/field counts if the CSV changed")
        print(f"  4. Commit all changes before publishing to Zenodo")

    # Run validation as advisory after bump (warnings only, non-blocking)
    if not dry_run and any_changes:
        passed, errors, warnings = validate_data()
        print_validation_report(passed, errors, warnings)
        if not passed:
            print("⚠  Validation errors detected — resolve before running --release.")


def extract_changelog_notes(version: str) -> str | None:
    """Extract the release notes for a given version from CHANGELOG.md."""
    text = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    pattern = rf"## \[{re.escape(version)}\][^\n]*\n(.*?)(?=\n## \[|\Z)"
    m = re.search(pattern, text, re.DOTALL)
    return m.group(1).strip() if m else None


def run(cmd: str) -> tuple[int, str]:
    """Run a shell command, return (returncode, output)."""
    import subprocess
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=REPO_ROOT)
    return result.returncode, (result.stdout + result.stderr).strip()


def release(version: str, yes: bool = False):
    """Create a git tag and GitHub release for the given version."""
    tag = f"v{version}"

    # 1. Pre-flight checks
    print("Running pre-flight checks...\n")

    code, out = run("git status --porcelain")
    # Ignore untracked files (??); only block on tracked changes
    tracked_changes = [l for l in out.splitlines() if not l.startswith("??")]
    if tracked_changes:
        print(f"✗ Uncommitted changes to tracked files detected:")
        for line in tracked_changes:
            print(f"  {line}")
        print("\nCommit or stash all changes before releasing.")
        sys.exit(1)
    print("✓ Git working tree is clean.")

    code, out = run("git rev-parse --abbrev-ref HEAD")
    branch = out.strip()
    if branch != "main":
        print(f"✗ Not on main branch (currently on '{branch}').")
        print("  Switch to main and ensure it's up to date before releasing.")
        sys.exit(1)
    print(f"✓ On main branch.")

    # Check tag doesn't already exist
    code, out = run(f"git tag -l {tag}")
    if out.strip():
        print(f"✗ Tag {tag} already exists.")
        sys.exit(1)
    print(f"✓ Tag {tag} does not yet exist.")

    # Verify metadata files are already updated to this version
    meta = json.loads((REPO_ROOT / "dataset_metadata.json").read_text())
    actual_version = meta.get("version", "?")
    if actual_version != version:
        print(f"\n✗ Version mismatch: metadata files say {actual_version!r}, but releasing {version!r}.")
        print(f"  Run: python3 tools/bump_version.py {version} YYYY-MM-DD")
        sys.exit(1)
    print(f"✓ Metadata files are at version {version}.")

    # Consistency and data validation: any failure blocks the release
    print()
    if not check_consistency():
        print("✗ Release blocked: resolve the problems marked ✗ above first.")
        sys.exit(1)
    print("✓ All checks passed — proceeding with release.")

    # 2. Extract CHANGELOG notes
    print()
    notes = extract_changelog_notes(version)
    if not notes:
        print(f"WARNING: No entry found in CHANGELOG.md for version [{version}].")
        print("  The release will be created without notes.")
        notes = f"Version {version}"
    else:
        print(f"Release notes from CHANGELOG.md:\n")
        print("-" * 40)
        print(notes)
        print("-" * 40)

    # 3. Confirm
    print(f"\nThis will:")
    print(f"  1. Create annotated git tag: {tag}")
    print(f"  2. Push tag to origin")
    print(f"  3. Create GitHub release: {tag}")
    if yes:
        print("\n--yes flag set, proceeding.")
    else:
        answer = input("\nProceed? [y/N] ").strip().lower()
        if answer != "y":
            print("Aborted.")
            sys.exit(0)

    # 4. Create and push tag
    title = f"Version {version}"
    code, out = run(f'git tag -a {tag} -m "{title}"')
    if code != 0:
        print(f"✗ Failed to create tag:\n{out}")
        sys.exit(1)
    print(f"✓ Created tag {tag}")

    code, out = run(f"git push origin {tag}")
    if code != 0:
        print(f"✗ Failed to push tag:\n{out}")
        sys.exit(1)
    print(f"✓ Pushed tag {tag} to origin")

    # 5. Create GitHub release
    import tempfile, os
    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
        f.write(notes)
        notes_file = f.name

    try:
        code, out = run(f'gh release create {tag} --title "{title}" --notes-file "{notes_file}"')
    finally:
        os.unlink(notes_file)

    if code != 0:
        print(f"✗ Failed to create GitHub release:\n{out}")
        sys.exit(1)

    print(f"✓ GitHub release created.")
    # Extract URL from output
    url_match = re.search(r"https://\S+", out)
    if url_match:
        print(f"\n{url_match.group(0)}")


if __name__ == "__main__":
    args = sys.argv[1:]

    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)

    if args[0] == "--check":
        sys.exit(0 if check_consistency() else 1)

    if args[0] == "--validate":
        passed, errors, warnings = validate_data()
        print_validation_report(passed, errors, warnings)
        sys.exit(0 if passed else 1)

    if args[0] == "--release":
        yes = "--yes" in args
        args = [a for a in args if a != "--yes"]
        if len(args) != 2:
            print("Usage: python3 tools/bump_version.py --release VERSION [--yes]")
            sys.exit(1)
        release(args[1], yes=yes)
        sys.exit(0)

    dry_run = "--dry-run" in args
    args = [a for a in args if a != "--dry-run"]

    if len(args) != 2:
        print("Usage: python3 tools/bump_version.py NEW_VERSION DATE")
        print("       python3 tools/bump_version.py --check")
        print("       python3 tools/bump_version.py --release VERSION")
        print("       python3 tools/bump_version.py --dry-run NEW_VERSION DATE")
        sys.exit(1)

    version, iso_date = args
    bump(version, iso_date, dry_run=dry_run)
