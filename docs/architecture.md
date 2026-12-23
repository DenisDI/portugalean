# Architecture

The project has two layers that know as little as possible about each other.

- The **data layer** (Python, SQLite, JSONL) fetches legislation, gives every provision a
  stable identifier, finds the references in the text and resolves them. It works without Lean.
- The **verification layer** (Lean 4) receives identifiers and statuses, no text, and proves
  structural properties of that data. It works without Python once the data files exist.

The only thing that crosses from one to the other is a set of generated Lean files and a
manifest that says which theorem belongs to which reference.

```
DRE ──fetch──▶ data/raw ──normalize──▶ build/ptlaw.sqlite ──references──▶ reference table
                                            │                                  │
                                            │                              lean (generate)
                                            ▼                                  ▼
                                   datasets/snapshots              verification/PtLaw/Data/*.lean
                                   (export / import)                           │
                                                                     scripts/check_lean.py
                                                                  (lake build + axiom audit)
                                                                               │
 acts as published ──crosscheck──▶ build/crosscheck.json ──▶ reviews ──▶ analyze ──▶ report
```

## Layout

| Path | What it holds | In Git |
|---|---|---|
| `ptlaw/ingestion/` | DRE client, raw cache, normalizer, dataset export and import | yes |
| `ptlaw/parsers/` | article structure, reference grammar and EUR-Lex link formats shared with the portal | yes |
| `ptlaw/analysis/` | resolver, classification, graph queries, cross-check | yes |
| `ptlaw/verification/leangen.py` | Lean data generator | yes |
| `ptlaw/reports/` | report builder | yes |
| `verification/PtLaw/Basic.lean` | the Lean model and its lemmas, written by hand | yes |
| `verification/PtLaw/Data/*.lean`, `verification/manifest.json` | generated Lean data, one file per instrument (identifiers and statuses, no text) | yes |
| `schemas/` | JSON Schemas of every record | yes |
| `datasets/manifests/` | per snapshot: hashes, counts, bodies, issues | yes |
| `datasets/reviews/` | verdicts of the manual cross-check | yes |
| `datasets/fixtures/` | twenty real articles for the end-to-end tests | yes |
| `datasets/snapshots/` | the normalized dataset with full text, and the catalog of the diplomas DRE lists (4 MB) | yes, see docs/limitations.md |
| `datasets/crosscheck/` | what the acts as published print for each defect candidate: the evidence behind the verdicts | yes |
| `reports/<as-of>/` | `report.md`, `report.json`, `findings.jsonl.gz` | yes |
| `data/raw/` | everything fetched from DRE | no |
| `build/` | the SQLite database, cross-check evidence, Lean check result | no |

## Data model

SQLite tables, mirrored by the schemas in `schemas/`. Column comments are in `ptlaw/db.py`.

**instrument**: one legislative act as DRE consolidates it, at one snapshot date. Its type
(`tipo_diploma`: Lei, Decreto-Lei, Decreto de Aprovação da Constituição, ...) and ELI type
(`acronimo`) are stored as DRE gives them, so every kind of act in the hierarchy
(Constituição, leis constitucionais, leis orgânicas, leis, decretos-leis, decretos
legislativos regionais, decretos regulamentares, portarias, despachos normativos, resoluções)
fits without a schema change. Only codes are ingested so far.

**provision**: a structural unit. Two origins, recorded in `provenance`:

- `dre:fragment`: containers (Livro, Título, Capítulo, Secção, Subsecção, Divisão,
  Subdivisão, Parte, Anexo) and articles, exactly as DRE delivers them;
- `derived:text`: números, alíneas, subalíneas and numbered items, cut from the article's
  text by `ptlaw/parsers/structure.py`. Each is a slice `[text_start, text_end)` of its
  article, so the original text is never rewritten.

Per provision: canonical id, instrument, parent, enclosing article, kind, label as printed,
normalized designation, epígrafe, original Portuguese text, path, status on the snapshot
date (`in_force`, `revoked`, `suspended`; `in_force` with a `repealed_on` date means the
repeal is published and takes effect on that later day), `version_date` (date of the act that produced the wording),
`valid_from` (entry into force), `effects_date`, `suspended_date`, `repealed_on`, DRE's own
ids (`dre_fragment_id`, `dre_version_id`) and a content hash.

**amendment**: DRE's amendment notes for a provision, parsed (action, amending act, URL,
amending article, date) and kept verbatim in `raw`.

**extraction_issue**: whatever the normalizer could not take at face value.

**reference**: one citation: the exact words (`quote`), offsets in the citing article, the
smallest unit that contains it, what the text names (instrument, body, artigo, número,
alínea, subalínea), the provision it resolves to, how (`method`), `status`, `confidence`
and a note. Its `uid` is a hash of the citing unit, the offsets and the named target, and
stays the same while the citing text and its reading do not change.

**finding**: a reference that did not resolve to a provision in force, or a data anomaly,
with classification, rule, rank, explanation, evidence (JSON), Lean theorem and review.

**catalog**: headers of the consolidated diplomas DRE lists: the known universe (6,065 headers
for the 6,120 diplomas listed).

### Identifiers

```
pt/lei/7/2009#b1/art-285/n-14            instrument # body / article / número
pt/dec-lei/47344/1966#b1/art-1937/al-d   an alínea directly under an article
pt/lei/2/2014#b1/art-68-A/n-1/al-b/sub-iii
pt/lei/7/2009#frag-123456                a container, by DRE fragment id
```

The instrument part comes from the ELI (type, number, year). The Constitution has no usable
ELI in DRE's data and is identified by its DRE key.

A diploma often carries several article sequences that each start at 1: the articles of the
approving decree, and the code in its annex. "Artigo 2.º" alone is therefore not unique
within a diploma. Articles are grouped into numbering **bodies**; `(body, designation)` is
unique. Body 0 is usually the approving or republishing act, and the instrument's
`principal_body` is the one its short name designates (the code itself).

### Time

A snapshot is "the consolidated text on date D". The date is part of every instrument row,
of the manifest and of every report. Each provision carries the date of its wording and,
where DRE records it, its entry into force and repeal; amendments carry the amending act
and its date. What is not modelled yet is a provision's earlier wordings: one snapshot
holds one version of each provision. Running the pipeline with another `--as-of` gives
another snapshot; comparing two is the basis of the monitoring design below.

## Ingestion properties

| Property | How |
|---|---|
| Incremental | a snapshot is fetched again only when DRE's header reports a newer consolidation |
| Cached | every response is stored under `data/raw/dre`; acts as published are fetched once |
| Rate-limited | one request per second by default (`--interval`) |
| Backoff | exponential with jitter, capped at 60 s, on network errors and HTTP 408, 425, 429, 500, 502, 503, 504 |
| Resumable | finished snapshots are skipped; the catalog is append-only |
| Hashed | SHA-256 of the raw answer, of each provision, of each instrument |
| Deduplicated | `(instrument, body, designation)` is checked; a unit that repeats a designation becomes an issue and gets `~<offset>` appended to its id |
| Schema-validated | every row at export and import, review files when read, reports when written |
| Provenance | source URL, retrieval time and raw hash per instrument; `provenance` per provision |
| Error reporting | `DreError` when DRE departs from the expected contract; `extraction_issue` rows for content |
| Deterministic | the same raw cache gives the same database, references, Lean files and report |
| Manifests | `datasets/manifests/<as-of>.json`; the known universe and the ingested subset are separate numbers |

## Verification layer

`verification/PtLaw/Basic.lean` (core Lean, no dependencies) defines a `Key` (body, article,
suffix, número, alínea, subalínea, duplicate index), a binary search tree of `Node`s (key,
status, date) and lemmas about lookup. `python -m ptlaw lean` writes one tree per instrument
and the list of references into it. What the theorems say, and what they do not, is in
docs/methodology.md.

## Monitoring (partly built)

What exists: `python -m ptlaw left-behind --act "Lei n.º 29/2026"` (`ptlaw/analysis/amendments.py`).
For one amending act it reads the consolidated text of the day before the act's publication and
of the publication day (DRE picks versions by publication date), diffs the units with move
pairing, finds the citations into the changed provisions in a database and classifies each as
updated by the act, still fine, left behind or not checked. The result is
`datasets/amendments/<act>.json` (`schemas/amendment_check.schema.json`); the portal feature
`portal/features/amendments.py` writes one page per act from it and links them from
`alteracoes.html`. The dated snapshots are cached apart from `data/raw/dre`, in
`data/raw/dre-dated`. What does not exist: the daily trigger, the weekly sitemap check, and
the steps below as a scheduled job. A local pipeline and CI are what runs. The intended shape:

1. **Detect.** Daily: fetch the header of each ingested instrument (nine requests) and
   compare `consolidation_id` with the manifest. Weekly: re-read the sitemap for new or
   removed consolidated diplomas.
2. **Ingest.** For each changed instrument, fetch the snapshot for the new date. The raw
   cache keeps the old one.
3. **Diff.** Compare provision content hashes between the two snapshots: added, removed,
   reworded, repealed. DRE's `dre_fragment_id` is stable across consolidations, so a
   renumbered article can be told from a new one.
4. **Re-resolve.** Run the reference stage for the changed instruments and for every
   instrument with references into them (the incoming edges of the graph).
5. **Compare findings.** `ptlaw diff` lists candidates that appear or disappear by
   citing article and words. Its separate `references.regressions` list pairs a previously
   resolved citation with the same words, citing unit and target coordinates. Offsets may
   move if the pairing is unique. Repeated matches require an unchanged uid. The old
   target must have disappeared from an instrument still present, or itself changed
   from in force to repealed or suspended. New citations, rewordings and changes in
   corpus coverage do not suffice. Use the same resolver on both snapshots.
   For each instrument the old side is the last day it was ingested, not the day before: a
   day on which it failed to download leaves it on one side only, and a repeal during that
   gap would be reported by neither comparison (docs/limitations.md, The proofs).
   `--fail-on-regression` exits with code 3 after writing the output if this list is
   nonempty. These are structural alerts for review, not legal verdicts.
6. **Prove and report.** Regenerate the Lean data, run the check, write a dated report and
   an alert listing only what changed. New defect candidates enter as potential defects
   until someone cross-checks them.

Preserving history means keeping the manifests and reports per date in Git and the raw
cache outside it. A scheduled GitHub Actions job is enough to run steps 1 to 6; it would
need the question of automated access to DRE settled first (docs/limitations.md).

## Extension points

The later applications in the roadmap (graph, API, MCP server, runtime) read the same
things: the `provision` and `reference` tables, `findings.jsonl.gz`, and the Lean manifest.
`ptlaw/analysis/graph.py` already answers "what does this provision cite" and "what cites
it". Nothing else was built for them.
