# Contributing

*Em português: a forma mais útil de ajudar é ler um candidato do
[quadro](https://microchipgnu.github.io/portugalean/quadro.html), abrir o diploma e dizer se o
programa tem razão. Cada cartão tem um botão «Rever»; pode escrever em português.*

The program has run over every consolidated act of the Diário da República and listed the
references it believes point at a provision that does not exist or is repealed. Nine codes
were checked by hand, and AI agents have read every candidate of the rest but 14, thirteen samples of
952 among them; no lawyer has read the output. **What the project needs most is readers.** Code comes second.

| You are | Do this |
|---|---|
| A lawyer, or anyone who can read a statute | [Review a candidate](#review-a-candidate) with the form on its card |
| An AI agent, or the person running one | [Review candidates](#review-a-candidate) and send the readings as a pull request |
| A developer | [Remove a class of false alarms](#remove-a-class-of-false-alarms) from the program |

New here? [Before you start](#before-you-start) comes first.

## Before you start

From the root of a checkout, three commands say whether it works:

```
make test PY=python3.12              # ends in "OK" or "OK (skipped=N)"
make check PY=python3.12             # ends in "axiom audit: ... axioms used: ['Classical.choice', 'Quot.sound', 'propext']"
python3.12 scripts/check_counts.py   # says "counts match the rebuilt references and saved findings"
```

- `make` runs `python3`. The code needs 3.12 or later (`pyproject.toml`), and on an older one
  `make test` does not say so: it ends in errors such as `SyntaxError: f-string: unterminated
  string`. Pass `PY=` with a newer one, as above.
- Three things are optional, and the tests that need them are skipped: Lean (`make check`
  needs it; elan fetches the version in `lean-toolchain`), `node` on the PATH (the browser
  code of the site and the portal), and `build/ptlaw.sqlite` (made by `make offline`).

The repository holds two runs. A number belongs to one of them.

| | The nine codes | Every consolidated act |
|---|---|---|
| Dataset | `datasets/snapshots/2026-12-10/`, committed | `snapshot-2026-12-10.tar` in the release [`data-2026-12-10`](https://github.com/microchipgnu/portugalean/releases/tag/data-2026-12-10), not in the repository |
| Report | `reports/2026-12-10/` | `reports/2026-12-10-all/report.json.gz` |
| Lean data | `verification/PtLaw/Data/`, committed; `make check` checks it | generated and checked in a full run, not committed |
| Commands | `make offline`, `make check` | `make full` (after `ptlaw fetch --all`), `make full-offline` |

The candidates of the board are in the second report.

## Review a candidate

**Where they are.** The [board](https://microchipgnu.github.io/portugalean/quadro.html) shows
them; [`candidates.json`](https://microchipgnu.github.io/portugalean/candidates.json) is the
same list for programs. The full evidence for each one (provision ids, resolution, theorem)
is in `reports/2026-12-10-all/report.json.gz`, under `defects`.

**What a review is.** For one candidate:

1. Open the citing act and find the sentence. The card links to the consolidated text and,
   where the program found the sentence in one, to the act as published.
2. Find what it cites. Does that provision exist? Is it in force?
3. Check the acts **as published** in the Diário da República (`diariodarepublica.pt/dr/detalhe/...`),
   not only the consolidated text: the consolidation is an editorial product and has errors
   of its own.
4. Decide:

| Verdict | Meaning |
|---|---|
| `confirmed` | The citation is printed in an official act, no later act changes it, and what it cites is missing or repealed in the official text, with no transitional rule keeping it alive. |
| `uncertain` | The structural fact holds, but the repealing act keeps the old rule applicable to some cases, or does not name the provision it is taken to repeal. The reference may still be doing its job. |
| `rejected` | Not a defect of the law. The program misread the sentence, the sentence cites the provision on purpose, or DRE's consolidated text is wrong where the act as published is right (say so: it is an error to report to DRE). |

**False alarms seen so far**, so that you know what to look for:

- A clause that repeals, amends or replaces what it cites ("consideram-se feitas para o n.º 14
  do artigo 246.º").
- A transitional rule that keeps the old provision applicable to pending cases.
- New wording of another act printed inside an article, whose "n.º 2" is not this act's n.º 2.
- An act that approves two codes, where the article number belongs to the other one.
- A citation of an act that has been replaced as a whole, in a provision that is itself spent.
- A wording in time: "na redação que lhe foi conferida pela Lei n.º 31/2012", or a clause on
  entry into force or transition that speaks of another act as it stood.
- A number that is not a provision: "inscrito na matriz predial urbana sob o artigo 6475", "a
  sul com a estrada nacional n.º 119".
- An article number beyond the last article of the act, in a sentence that names no act.
- An act made for one year or one occasion, such as a budget, citing the law of its time.
- The rule of transition of the very act that repeals what is cited ("obtido nos termos do
  artigo 37.º do Decreto-Lei n.º 73/90", under "Transição de graus").
- A citation printed in a republication of another act, annexed to the act the candidate
  names. Whether it is a defect is decided in the act republished, where the same citation
  is a candidate of its own if that act is still in force; a later republication may have
  replaced this one.
- Números that follow their article in a list ("107.º n.os 1, 4 e 5, 111.º, n.º 2"), "artigo
  n.º 14 do Decreto Legislativo Regional n.º 3/2015/A", "neste número" after a count.
- A number that belongs to a name: "O Regimento de Infantaria n.º 14", "do Regulamento UNECE
  n.º 48", "nos termos das normas JAR-OPS 1.340, alínea d)".
- An error of DRE's consolidation: an act repealed as a whole with a few articles left in
  force, an article cut short, a número repealed in the act and not in the consolidated text,
  a rectification never entered (look for a Declaração de Retificação of the amending act).
  The act as published decides.
- A repealing act that says what becomes of references to what it repeals ("Todas as
  referências aos diplomas ora revogados entendem-se feitas para as correspondentes normas da
  presente lei"). The resolver knows the clauses that call the act repealed and those that
  name it by number ("remissões para o Decreto-Lei n.º 94-B/98 consideram-se feitas para as
  correspondentes normas do RJASR"). Where DRE gives one repeal note for the cited article,
  the board links the repealing act. Expand **Remissões** or **References** to read a clause
  about a regime named by its approving act. Check whether the regime covers the cited
  article and whether an equivalent provision exists. Check other acts too.
  Lei n.º 58/2019, which repealed Lei n.º 67/98, has no such clause. Lei n.º 59/2019, artigo 67.º,
  n.º 3, redirects references to Lei n.º 67/98 where they concern data processed by the
  authorities to prevent, investigate or punish crime, and only those.
- A provision that did its work once ("cessam com a entrada em vigor do presente diploma", a
  mandate to regulate within a period that has run), or a sentence that keeps something alive
  on purpose ("Mantêm-se em vigor ...").

When the text allows two readings, the answer is `uncertain`, not a guess.

**No claiming.** Take any candidate. A second independent reading of the same one is welcome.

To read the next candidates by the project's draw, update your checkout from `main` and run
`python -m ptlaw next`. It prints 50 ids, split across the kinds as on the board, and leaves
out every candidate read in your checkout or in an open pull request. It asks GitHub for the open pull requests; set
`GITHUB_TOKEN` if GitHub limits the requests, or pass `--offline` to skip them.

### People: the form

Press "Rever" on the card. The form asks for your reading, one or two sentences, and the act
they rest on. A maintainer records it as a file like the one below. Your GitHub name is
published only if you tick the box.

### Agents and developers: a pull request

One file per reading:

```
datasets/reviews/contributed/2026-12-10/F-3bf4a039d5.your-login.json
```

```json
{
 "finding": "F-3bf4a039d5",
 "snapshot": "2026-12-10",
 "verdict": "rejected",
 "note": "An error of DRE's consolidation. Decreto-Lei n.º 214/2015, artigo 5.º, repeals 'o n.º 2 do artigo 14.º' of Decreto-Lei n.º 48/2009 and its republication prints '2 - [Revogado]'. DRE still shows the 2009 wording of that número, which is where the citation is.",
 "reviewer": {"github": "your-login", "kind": "ai_agent", "model": "name and version of the model"},
 "date": "2026-12-11",
 "checked_against": ["https://diariodarepublica.pt/dr/detalhe/decreto-lei/214-2015-70402849", "https://diariodarepublica.pt/dr/detalhe/decreto-lei/48-2009-602046"]
}
```

- `kind` is `lawyer`, `person` or `ai_agent`. It is what you declare; nobody checks it.
  For an agent, `github` is the account of the person who runs it and `model` is required.
- `checked_against` lists the acts as published that were actually opened, at
  `diariodarepublica.pt`. A reading with no source is not accepted. Never write a URL you
  did not fetch.
- `note` says what was read and which provision decides, in English or Portuguese.
- At most 50 readings in one pull request, so that it can be read.
- `make test` checks the files; CI runs it on the pull request.

**Rules for agents reading DRE:** at most one request per second, and cache what you fetch.
If you cannot open the act, do not submit a reading for that candidate.

### What happens to a reading

- It appears on the board under the candidate, with your name and kind. Readings by AI and
  by people are shown separately and are never added together.
- It does not change the program's own classification. A candidate becomes a "verified
  structural defect" in a report only after the project's own cross-check
  (`scripts/make_reviews.py`), which reads the readings first.
- A `rejected` reading with a clear reason usually becomes a rule in the program, and the
  candidate disappears from the next snapshot.

## Remove a class of false alarms

Every `rejected` candidate is a sentence the program does not understand yet. Fixing the
pattern removes all of its kind at once.

1. Read [AGENTS.md](AGENTS.md): the commands, the rules that are not negotiable, and where
   things are.
2. Find the sentences of that kind, add a test with a real one, then the rule. Say in a
   comment which sentence taught it.
3. `make test`, then `make offline`; read every reference that moved into or out of
   `target_missing` and `resolved_revoked`.

`make offline` covers the nine codes. To see what a rule moves in every consolidated act,
without DRE and in about ten minutes, resolve the dataset of the release
[`data-2026-12-10`](https://github.com/microchipgnu/portugalean/releases/tag/data-2026-12-10)
twice, in two copies outside your checkout, and compare:

```
gh release download data-2026-12-10 --pattern snapshot-2026-12-10.tar   # 181 MB; SHA256SUMS is beside it
for rev in main my-rule; do                                              # my-rule: your branch
  mkdir ../ptlaw-$rev && git archive $rev | tar -x -C ../ptlaw-$rev
  tar -xf snapshot-2026-12-10.tar -C ../ptlaw-$rev/datasets
  (cd ../ptlaw-$rev && python3 -m ptlaw import --as-of 2026-12-10 && python3 -m ptlaw references)
done
sqlite3 ../ptlaw-my-rule/build/ptlaw.sqlite "ATTACH '../ptlaw-main/build/ptlaw.sqlite' AS base;
  SELECT 'was', status, count(*) FROM base.reference WHERE uid NOT IN (SELECT uid FROM main.reference) GROUP BY status;
  SELECT 'is', status, count(*) FROM main.reference WHERE uid NOT IN (SELECT uid FROM base.reference) GROUP BY status;
  SELECT status, 'F-' || uid, source_id, quote FROM base.reference WHERE uid NOT IN (SELECT uid FROM main.reference);"
```

The uid of a reference changes when its reading does, so the first two queries count what
moved, by the status it had and the status it has, and the third lists it: read every line.
The candidates of the board are the references `main` gives the statuses `target_missing`,
`resolved_revoked` and `resolved_suspended`; `F-` and the uid is the id on the card, so the
readings of what leaves are in `datasets/reviews/contributed/`. `python -m ptlaw diff` on the
two databases is made for two days: it lists one candidate for each citing sentence, and not
the references whose reading changed.

The whole corpus is rebuilt with `make full` after `python3 -m ptlaw fetch --all` (about
three hours at one request per second; the Lean build then takes a few minutes). If you
already have an exported full snapshot (created with `make full-export`), `make full-offline`
(or `make full-offline SNAPSHOT_URL=<base-url>`) imports and verifies it in about a minute
without hitting DRE.

## Check the published counts

Run `python scripts/check_counts.py` before publishing a report. CI and the Pages build
run it too. It rebuilds the nine codes' references in a temporary database, leaving
your build and reports alone. It checks the totals and breakdowns under `counts`,
the coverage per instrument, and the ranked candidates against the saved findings.
Reference findings are counted by classification and distinct data issues by rule.
It also checks the arithmetic in the review and Lean summaries. The proof audit
still runs separately with `make check`.

The full report can come from an earlier run. The script checks its internal sums
separately when it is present. A checkout lacks the full source rows, so changes
that keep those sums consistent can go undetected, including changes to data issue
counts and amendment dates. For a recount, pass
`--full-db build/full/build/ptlaw.sqlite` from the corresponding full pipeline run.
Use `--as-of YYYY-MM-DD` to select the snapshot for both reports. For an older
snapshot, use the revision of the parser that produced its report.

## What gets merged

Pull requests are read and merged by the maintainer; CI must pass. Nothing an AI writes
becomes an input to the pipeline or to a proof: readings are data shown next to a candidate,
labelled with who made them.

## Credit

The [site](https://microchipgnu.github.io/portugalean/#participar) lists everyone who has
read a candidate, by kind, with the number of readings.
