# To do

Open work on the dataset, kept in the repo so it is available on every computer. Tick or
remove items as they are done and log the change in CHANGELOG.md. Taxa-specific items are
in `taxa/README.md`.

Written 2026-12-27 for the release after v2.2, probably January 2027. Nothing under
"Planned", "Data to review" or "On hold" has been applied.

## Done since v2.2 (commit 3e41646, logged under [Unreleased] in CHANGELOG.md)

- Author and publication counts corrected in the documentation and metadata files.
- `bump_version.py --check` verifies counts quoted in text.
- Q139119369 (Vessels in Monocotyledons 14): volume, issue and pages added, 32(4):493-502.

## Planned: workflow changes

Why: Q139119369 had blank volume/issue/pages from the first commit (2026-02-18) until an
outside reader reported it. The March 2026 DOI validation compared only title and authors,
`qs_common.py` omits blank fields without warning, the v2.2 reconciliation did not fill
the blanks, and `--check` does not enforce the DATA_DICTIONARY rule that journal articles
have volume and pages.

- [ ] `bump_version.py` (`validate_data`): error when an `article-journal` record has no
      volume or no page. Q55808962 will fail until its pages are filled in.
- [ ] `add_publication.py`: warn on blank volume/page in `draft`; in `finalize --write`,
      refuse unless overridden.
- [ ] Add a report-only script comparing volume, issue and page with Crossref for every
      DOI, and add it to the release checklist in CLAUDE.md. Starting point:
      `notes/crossref_audit.py` (run from the repo root). Use batched queries (40 DOIs per request);
      one request per DOI got rate-limited (HTTP 429).
- [ ] Document the new checks in CONTRIBUTING.md and CHANGELOG.md.
- [ ] Optional: `--check` exits 0 even when it finds mismatches; make it exit nonzero.

## Data to review

Crossref comparison of all 276 records with DOIs, run 2026-12-27. Full output:
`notes/crossref_audit_2026-12-27.txt`. Check each against the article itself;
Crossref is not always right.

- [ ] Q55808962, Scaevola from Tahiti (1969), 56(3): pages blank. Crossref has only the
      first page, 469.
- [ ] 84 records have a blank issue where Crossref has one (listed in the full output).
- [ ] 15 records disagree with Crossref:

| QID | Title | Field | Ours | Crossref | Note |
|---|---|---|---|---|---|
| Q84389934 | Vessels of Ferns 9 (1998) | page | 1028-1932 | 1028-1032 | Likely our typo |
| Q41719480 | Vessels in Ferns 17 (2000) | page | 76-181 | 176-181 | Likely our typo |
| Q56167064 | Tracheary Elements in Ferns (2007) | page | 25-37 | 199-211 | DOI itself contains 199 |
| Q139119358 | Gentianaceae, Tribe Helieae (2005) | page | 278-291 | 276-291 | DOI itself contains 0276 |
| Q139077513 | Interxylary Phloem (2013) | page | 488-495 | 477-495 | |
| Q139077376 | Portulacaceae and Hectorellaceae (1997) | page | 127-153 | 137-153 | |
| Q125687424 | Vessels in Monocotyledons 5 (1998) | page | 71-96 | 71-86 | |
| Q139106804 | Chloranthus (1992) | page | 3-36 | 3-16 | |
| Q139119325 | Vessel Origin in Cabomba (1996) | page | 637-642 | 637-641 | |
| Q131858131 | Hydrophyllaceae II (1984) | page | 527-546 | 524-546 | |
| Q139381862 | Vine and Liana Stems (1991 chapter) | page | 53-71 | 53-72 | |
| Q139119317 | Nonglandular Trichomes (1992) | page | 487-498 | 487-489 | Crossref looks wrong |
| Q139119341 | Nelumbo nucifera (2000) | page | 183-191 | S183-S191 | Supplement; S prefix |
| Q139107740 | Gnetales summary (1996) | issue | 6 | S6 | Supplement; pages are S58-S76 |
| Q139077381 | Schisandraceae (1999) | volume | 19 | 18 | |

- [ ] DOI coverage is documented as about 40% but is 80% (276 of 346 records; 194 of 253
      before 2000, 82 of 93 from 2000 on). Correct `README.md` (DOI field),
      `DATA_DICTIONARY.md` (coverage notes) and `datapackage.json` (DOI description), and
      recheck the ISSN and eISSN percentages in `README.md`.
- [ ] Wikidata: Q139119369 also lacks volume (P478), issue (P433) and pages (P304). Carry
      over any other corrections above. Jason submits Wikidata edits himself.

## On hold: waiting for details from Jason

- [ ] Q138774549, Tarweeds and Silverswords (2003): Carlquist, Baldwin and Carr are listed
      as authors but are the editors (confirmed in the MBG Press 2010 catalogue, p. 48, and
      Open Library). `author` is a required field and `editor` is documented as
      chapters-only, so the fix needs a schema decision. Do not change this record yet.
      Jason is investigating (2026-12-27): sources differ, some say authors, others
      editors, and both may be true. Open Library does both in one record: names in its
      authors field, but the by-statement reads "editors". Best evidence: the book's title
      page, and its table of contents for chapters credited to any of the three.
- [ ] Decide whether to credit, in the changelog, the reader who reported this and the
      Q139119369 gap by email on 2026-12-27.

## Ideas for later

- Link publications to specimen records at BRIT and other herbaria.
- Example SPARQL queries for exploring the data through Wikidata.
- Related datasets, such as specimens and field notes.
