# Claude Code Instructions: Carlquist Publications Dataset

## Project Overview

Bibliographic dataset of 346 publications by botanist Sherwin Carlquist (1930–2021).
Part of the Sherwin Carlquist Digital Extended Specimen Network (BRIT + California Botanic Garden).
Published on Zenodo: DOI 10.5281/zenodo.18687469

**Current version:** 2.2 (2026-11-17)

`bump_version.py` does **not** touch this file — update the version and counts here
by hand as part of the release, or it silently falls behind.

## Files

| File | Purpose |
|------|---------|
| `carlquist_publications.csv` | Main dataset (346 records, 22 fields) |
| `carlquist_journals.csv` | Journal lookup table (48 records) |
| `carlquist_authors.csv` | Author lookup table (72 records, incl. Carlquist) |
| `datapackage.json` | Frictionless Data descriptor for all three CSVs |
| `README.md` | Human-readable overview |
| `DATA_DICTIONARY.md` | Field definitions and metadata documentation |
| `MAINTENANCE_NOTES.md` | Gotchas: Wikidata/OpenAlex traps, CSV hazards, source reliability |
| `CHANGELOG.md` | Version history (Keep a Changelog format) |
| `TODO.md` | Open work and data questions; read before starting a new version |
| `notes/` | Supporting material for `TODO.md` (saved Crossref comparison, and reviewed differences) |
| `CITATION.cff` | Machine-readable citation (CFF 1.2.0) |
| `dataset_metadata.json` | Technical metadata |
| `.zenodo.json` | Zenodo deposit metadata |
| `TROUBLESHOOTING.md` | Excel/import guidance for users |
| `tools/bump_version.py` | Script to update version/date across all files |
| `tools/crossref_compare.py` | Reports volume/issue/page differences from Crossref (changes nothing) |

## Version-Tracked Fields

Every release requires updating these fields in sync:

| File | Field | Format | Example |
|------|-------|--------|---------|
| `CITATION.cff` | `version:` | `2.0` | `version: 2.1` |
| `CITATION.cff` | `date-released:` | `YYYY-MM-DD` | `date-released: 2026-04-17` |
| `README.md` | `**Current Version:**` | `2.0` | `**Current Version:** 2.1` |
| `README.md` | `**Released:**` | `Month DD, YYYY` | `**Released:** April 17, 2026` |
| `DATA_DICTIONARY.md` | `**Version:**` | `2.0` | `**Version:** 2.1` |
| `DATA_DICTIONARY.md` | `**Last Updated:**` | `Month DD, YYYY` | `**Last Updated:** April 17, 2026` |
| `dataset_metadata.json` | `"version":` | `"2.0"` | `"version": "2.1"` |
| `dataset_metadata.json` | `"date_published":` | `"YYYY-MM-DD"` | `"date_published": "2026-04-17"` |
| `datapackage.json` | `"version":` | `"2.0"` | `"version": "2.1"` |
| `.zenodo.json` | `"publication_date":` | `"YYYY-MM-DD"` | `"publication_date": "2026-04-17"` |

The `.zenodo.json` does **not** store a version number, only the date.

## Release Checklist

Use `bump_version.py` to handle steps 2–3 automatically.

### When updating the dataset (data changes or corrections):
1. Edit `carlquist_publications.csv`
2. Update record/field counts in `README.md`, `DATA_DICTIONARY.md`, and `dataset_metadata.json` if they changed
3. Add a CHANGELOG entry describing what changed

### When creating a new version:
1. Decide the new version number (follow semantic versioning: major.minor.patch)
   - Patch (1.1 → 1.1.1): corrections, metadata fixes, no structural changes
   - Minor (1.1 → 1.2): new fields, significant data additions, new records
   - Major (1.x → 2.0): breaking structural changes
2. Run: `python3 tools/bump_version.py NEW_VERSION YYYY-MM-DD`
3. Verify the changes look correct across all files
4. Add a detailed entry to `CHANGELOG.md` under the new version heading

### Before publishing to Zenodo:
- [ ] `TODO.md` reviewed: items for this version done or deliberately deferred
- [ ] `env/bin/python tools/bump_version.py --check` passes (exit code 0). It covers versions,
      dates, record and field counts, every coverage percentage in the documentation, and
      journal articles missing a volume or pages.
      When it reports ✗, correct the text (or the pattern, if a sentence was reworded).
- [ ] The "Dataset checks" GitHub Action is green for the release commit. It runs the same
      check on every push, so do not tag a commit where it failed.
- [ ] `python3 tools/crossref_compare.py` run (about 30 seconds) and its report reviewed. Check
      each conflict against the article: correct our value, or if ours is right, add a line
      to `notes/crossref_reviewed.csv` so it is not reported again. This is not part of the
      GitHub Action, so it has to be run by hand.
- [ ] `frictionless validate datapackage.json` passes with no errors
- [ ] `CHANGELOG.md` has an entry for this version with meaningful descriptions
- [ ] Record count in `README.md`, `DATA_DICTIONARY.md`, `dataset_metadata.json` matches CSV row count
- [ ] Field count in `README.md`, `DATA_DICTIONARY.md`, `dataset_metadata.json` matches CSV column count
- [ ] Version and counts in this file (`CLAUDE.md`) updated — `bump_version.py` does not touch it
- [ ] No stored `wikidata-id` has become a redirect or been deleted (see QID rot, below)
- [ ] `.zenodo.json` has the correct `publication_date`
- [ ] `datapackage.json` version and resource schemas are current
- [ ] Git is clean (all changes committed and pushed to `main`)

### Publishing the release (triggers the Zenodo deposit):

A GitHub Release — not just a git tag — is what triggers Zenodo's GitHub integration
to mint a new version under the concept DOI (10.5281/zenodo.18687469). Creating a
release is a public, essentially irreversible action and should only be done with
the user's explicit go-ahead.

1. Tag the release commit and push the tag:
   ```
   git tag -a vNEW_VERSION -m "Version NEW_VERSION" COMMIT_SHA
   git push origin vNEW_VERSION
   ```
2. Create the GitHub Release from that tag — via `gh release create vNEW_VERSION
   --title "Version NEW_VERSION" --notes "..."` (paste the CHANGELOG entry as
   notes) if `gh` is installed and authenticated, otherwise manually at
   `https://github.com/BRITorg/carlquist_publications_dataset/releases/new`
   (select the existing tag, don't create a new one; keep "Set as the latest
   release" checked).
3. Publishing the release triggers, automatically and in order:
   - Zenodo's GitHub integration creates the new deposit version
   - `.github/workflows/zenodo-subjects.yml` (on `release: published`) polls for
     that record and patches in the `subjects` vocabulary metadata that Zenodo's
     native integration doesn't support, via `tools/zenodo_add_subjects.py`
     (requires the `ZENODO_TOKEN` repo secret)
4. Verify afterward: check the Actions tab for a successful "Add subjects to
   Zenodo" run, and check the Zenodo record itself for the new version and
   correct metadata.
5. Refresh downstream consumers. The Publications Explorer
   (`publications_explorer.html`) and `llms-full.txt` in
   [`BRITorg/carlquist_esn`](https://github.com/BRITorg/carlquist_esn) embed a
   snapshot of this dataset and are regenerated there; that repo owns the process.
   Nothing here triggers or checks it, so a release leaves the explorer stale until
   someone does it. (An earlier copy of the dashboard lived in `tools/`; it was
   removed after the explorer moved to `carlquist_esn`.)

## Data Structure Notes

- **Records:** 346 publications; 48 journals; 72 author records (as of v2.2)
- **Fields:** 22 in carlquist_publications.csv (as of v2.2)
- **Encoding:** UTF-8
- **Author format:** "Last, First; Last, First" (semicolon-separated)
- **Date format:** ISO 8601 (YYYY, YYYY-MM, or YYYY-MM-DD)
- **Type vocabulary:** `article-journal`, `book`, `chapter` (CSL-JSON)
- **Language codes:** ISO 639-1 (`en` for all records)
- **Wikidata IDs:** 100% coverage (346 of 346 records)
- **OpenAlex IDs:** 91% coverage (315 of 346 records), Wikidata property P10283. The
  31 gaps have no OpenAlex record at all — pre-DOI journals and edited-volume
  chapters — so they are not resolvable, not merely unresolved.

**Read `MAINTENANCE_NOTES.md` before editing the data or running the Wikidata
tooling.** It documents the traps that no validation step catches: QID rot and the
redirect check, searching for an existing item before a CREATE, verifying that a
QuickStatements batch actually landed, the LibreOffice lock hazard on the CSV, line
endings, `datapackage.json` regex escaping, and which source to trust when values
disagree.

## Versioning

This project uses semantic versioning. The Zenodo DOI (10.5281/zenodo.18687469) is a concept DOI
that resolves to the latest version automatically.
