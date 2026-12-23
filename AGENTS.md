# Notes for contributors and coding agents

## Commands

```
make test       # must pass before and after any change (about 2 s)
make check      # Lean build + source guard + axiom audit (about 15 s clean)
make lean-diff OLD=a.sqlite NEW=b.sqlite  # opt-in: the kernel rechecks the regressions of ptlaw diff
make offline    # whole pipeline from datasets/snapshots/<date>, no network
make all        # whole pipeline from DRE; cached after the first run
make reviews    # cross-check + verdicts + re-classify + report
make full         # the pipeline on every diploma in the raw cache, in a copy under build/full
make full-offline # the same from an exported full snapshot (FULL_SNAPSHOT or SNAPSHOT_URL)
make full-export  # export build/full/build/ptlaw.sqlite to FULL_SNAPSHOT for full-offline
make site         # the web pages, from the committed reports and readings
make readme       # the progress bar at the top of README.md; run it when readings are merged
python -m ptlaw next  # the next 50 unread candidates by the project's draw, skipping open pull requests
```

Pipeline order: `fetch → normalize → references → lean → check → analyze → report`, then
`crosscheck → scripts/make_reviews.py → analyze → report`. `analyze` reads the Lean check
result and the review file, so it runs after them.

## Rules that are not negotiable

1. **A reference is never broken because its target was not ingested.** Only references
   into an ingested instrument may become `target_missing` or `resolved_revoked`.
   `tests/test_pipeline.py` enforces it.
2. **When the text allows another reading, the answer is `ambiguous`.** Add a resolver rule
   only after reading the cases it changes; say in a comment which sentence taught it.
3. **Never change the source text.** Units are offsets into the article. Normalization for
   matching happens on copies.
4. **No AI output is an input to the pipeline or to a proof.** Verdicts by an AI reviewer are
   labelled as such in the review file and in the report.
5. **No `sorry`, no new axioms, no `native_decide`** in `verification/`. `scripts/check_lean.py`
   rejects them and audits the axioms of every theorem.
6. **No numbers typed by hand in reports.** They come from the database.
7. **Nothing is published, pushed or announced without the owner's approval.** That includes
   the findings. Work from outside arrives as a pull request, which the owner merges.
8. **One request per second to DRE, everything cached.** Do not add parallel fetching.

## Where things are

| To change | Look at |
|---|---|
| how DRE is called | `ptlaw/ingestion/dre.py` (the contract is rediscovered each session; fail loudly on any deviation) |
| the corpus | `ptlaw/corpus.py` |
| article structure parsing | `ptlaw/parsers/structure.py` |
| what counts as a citation | `ptlaw/parsers/references.py` (text only; never reads the corpus) |
| what a citation points at | `ptlaw/analysis/pipeline.py` |
| statuses and classifications | `ptlaw/analysis/model.py`, `ptlaw/analysis/findings.py` |
| the Lean model | `verification/PtLaw/Basic.lean` (hand-written); `verification/PtLaw/Data/` is generated, do not edit |
| the Lean generator | `ptlaw/verification/leangen.py` |
| record formats | `schemas/*.schema.json`, checked by `ptlaw/schema.py` |
| review verdicts | `scripts/make_reviews.py` → `datasets/reviews/<as-of>.json` |
| what changed between two days | `ptlaw/analysis/diff.py` (`python3 -m ptlaw diff OLD.sqlite NEW.sqlite`) |
| readings from outside | `datasets/reviews/contributed/<as-of>/`, format in `schemas/contributed_review.schema.json` |
| the site | `scripts/make_site.py` → `build/site`; deployed by `.github/workflows/pages.yml` |
| the portal (a page per article, document check, review form, MCP) | `portal/build.py` → `build/site/lei`; `portal/README.md` |

## Reviewing candidates

To read a candidate and record a verdict, follow [CONTRIBUTING.md](CONTRIBUTING.md); nothing
in the code changes. In short: one file per reading under
`datasets/reviews/contributed/<snapshot>/`, `kind: ai_agent` with the model named, and in
`checked_against` only acts you opened at `diariodarepublica.pt`. If the act cannot be
opened, there is no reading to submit. `tests/test_site.py` checks the files.

Contributed readings are shown on the site. They are not read by `analyze`: a finding
becomes verified only through `scripts/make_reviews.py`.

## Conventions

- Python 3.12+, standard library only. No new dependencies without a reason written down.
- Portuguese for legislative content and its vocabulary (`artigo`, `numero`, `alinea`);
  English for code, comments and documentation.
- Comments say why. Tests use real sentences from the codes.
- Provision ids look like `pt/lei/7/2009#b1/art-285/n-14`. `b1` is the numbering body: the
  approving decree and the code it approves both have an "artigo 1.º".
- Reference uids (`F-<uid>` in findings) are stable while the citing text and its reading
  are. A resolver change that alters a reading changes the uid; check
  `scripts/make_reviews.py` afterwards, which reports verdicts whose finding has gone.
- Generated Lean data is committed so that CI can check proofs without network. After any
  change that alters references, run `make lean check` and commit the result with it.
- `data/` and `build/` are not committed. `datasets/snapshots/<as-of>/` is: after a change
  that alters the dataset, run `make export` and commit it with the rest.

## Performance notes for Lean

Each `decide +kernel` theorem costs time proportional to the size of the tree it mentions
(about 0.3 ms per node), whatever it proves. Keep one tree per instrument and few theorems
per tree; do not generate one theorem per resolved reference.

## After a change to the resolver

1. `make test`
2. `make offline` (or `make normalize references lean check analyze` with the raw cache)
3. Compare the status counts with PROGRESS.md and read every reference that moved into or
   out of `target_missing` / `resolved_revoked`.
4. `make reviews` if candidates changed; add or remove verdicts in `scripts/make_reviews.py`.
5. Update the numbers in README.md and PROGRESS.md from `reports/<as-of>/report.json`.
