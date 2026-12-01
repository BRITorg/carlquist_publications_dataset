# taxa

Taxa authored by Sherwin Carlquist, for linking to the publications that described them.

## carlquist_wfo.csv

101 rows (57 species, 33 subspecies, 5 varieties, 4 subgenera, 2 genera), filtered from the
World Flora Online classification dump (`classification.csv`, WFO backbone, file dates
2025-06-20) to names whose `scientificNameAuthorship` includes Carlquist. Filtered
2025-11-25 in the `carlquist_pubs` repository; the filter script was not kept, so this
file should be treated as a snapshot, not regenerated output. Columns are the standard WFO
classification columns. Mostly Stylidiaceae (58), Droseraceae (14), Grubbiaceae (7).

Useful fields: `taxonID` (WFO), `scientificNameID` (IPNI LSID; 97 of 101 rows),
`scientificName`, `taxonRank`, `taxonomicStatus`, `namePublishedIn` (97 of 101 rows).

## carlquist_wfo_references.csv

573 rows from the WFO `references.csv` for the taxa in `carlquist_wfo.csv` (96 of the 101
taxa have at least one), same columns as the source (`taxonID`, `identifier`,
`bibliographicCitation`, `source`, `relation`, ...). Created 2026-12-01 with
`filter_wfo_references.py`. These are not described-in publications: they are mostly
Kew POWO links, biographical strings (e.g. "Sherwin Carlquist (b.1930)"), Global
Compositae Database entries and Kew herbarium specimen records. The specimen records
(e.g. "K000890172: Henty, E.E.; Carlquist, S. [16625] Papua New Guinea") may be useful
for an extended-specimen link, but are not needed for the publication-linking TODO below.

## TODO: link taxa to the publications that described them

Not started. A preliminary check (2026-12-01) matched `namePublishedIn` citations to
`carlquist_publications.csv` (v2.2) by year, volume and whether the cited page falls inside
the publication's page range:

- 82 distinct citations; 68 matched exactly one publication (no ambiguous matches),
  covering 80 of 97 taxa.
- 14 citations (17 taxa) did not match:
  - Probably papers by other authors, where Carlquist is only a name co-author: Nuytsia
    17:421 (2007), 20:95/100/103 (2010); Telopea 12:151 (2008); Austral. Syst. Bot.
    25:147/151 (2012); Carniv. Pl. Newslett. 25:72 (1996). Not expected in this dataset.
  - Possible gaps in the bibliography, to check: Ann. Missouri Bot. Gard. 56:469 (1970);
    Aliso 9:322 (1979); Novon 9(4):463 (1999).
  - Unparseable: "Pacific Sci. xvii. 282 (1963)" (*Fitchia cordata*; roman-numeral volume).

Steps:

1. Resolve the 14 unmatched citations by hand; note any publications missing from the dataset.
2. Build a link table (e.g. `taxa/taxon_publication_links.csv`) with `wfo-taxon-id`,
   `scientificName`, `ipni-id`, publication `wikidata-id`, and a match-confidence column.
3. Decide how to express it in Wikidata (taxon name published in publication, e.g. P5326 or
   the P405/P574 qualifiers used in `wikidata/wikidata_queries.txt`) and compare with taxa
   already in Wikidata (the saved queries there list taxa with Carlquist as taxon author).
4. If a taxa table becomes part of the release, add it to `datapackage.json` and
   `DATA_DICTIONARY.md`, and update `taxa: not recorded` in
   `docs/collections/carlquist-publications.md`.
