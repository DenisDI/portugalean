![portugalean: a formally verified representation of Portuguese law in Lean 4](docs/banner.jpg)

# portugalean

<!-- progress: written by `make readme`, not by hand -->
`██████████████████████████████` **100% read.** 2,410 of the 2,410 [candidate defects](https://microchipgnu.github.io/portugalean/quadro.html) have been read against the acts as published: 2,410 by AI agents, 0 by people. [Read one](CONTRIBUTING.md).
<!-- /progress -->

Static analysis of the cross-references in Portuguese legislation, with the structural
facts checked by the Lean 4 kernel.

The pipeline takes the consolidated text of nine Portuguese codes from the Diário da
República Eletrónico, gives every article, número and alínea a stable identifier, finds the
references between them, and reports the ones that point at a provision that does not exist
or is repealed. Each such finding is proved against the dataset in Lean and compared with
the acts as published.

**[The site](https://microchipgnu.github.io/portugalean/)** shows the findings; the **[board](https://microchipgnu.github.io/portugalean/quadro.html)** lists the
candidates from every consolidated act. Choose **Different verdicts** to compare reviewers'
reasons and the published acts they checked. [Contribute a reading](CONTRIBUTING.md).

> **This is not an official version of Portuguese law, and its findings are not legal
> advice.** The consolidated text it reads has no legal value; the authoritative text is the
> [Diário da República](https://diariodarepublica.pt). The cross-check was made by an AI
> agent; no lawyer has reviewed it.

## Results, snapshot 2026-12-10

| | |
|---|---:|
| Instruments | 9 (Constituição, Código Civil, Código Penal, Código do Trabalho, CPC, CPP, CIRS, CIRC, CIVA) |
| Provisions | 28,467 |
| References extracted | 12,809 |
| Resolved to a provision in force | 9,402 |
| Ambiguous | 807 |
| Outside the corpus or not analysed | 2,480 |
| Historical | 86 |
| Defect candidates | 34 |
| Verified structural defects | 22 |
| Potential defects left for legal review | 12 |

All 34 candidates are listed with their evidence in
[`reports/2026-12-10/report.md`](reports/2026-12-10/report.md). Three examples:

- Código do Trabalho, art. 463.º n.º 3 cites "alínea e) do número anterior"; n.º 2 has no
  alíneas. The alínea is in n.º 1. Unchanged since the code was published in 2009.
- Código Civil, art. 1937.º d) cites "n.º 3 do artigo 2192.º", repealed by Lei n.º 49/2018.
  That law updated the same citation in art. 2195.º b) and left this one.
- Código de Processo Civil, art. 249.º n.º 7 says "a parte final do número anterior".
  Decreto-Lei n.º 87/2024 renumbered the sentence from n.º 2 to n.º 7 and repealed n.º 6.

"Structural defect" is a statement about the text. Most of these are stale cross-references
that a practitioner reads past. What the numbers leave out is in
[docs/limitations.md](docs/limitations.md).

**If you think a finding is wrong, [contest it](https://github.com/microchipgnu/portugalean/issues/new?template=contest-finding.yml)**
with its `F-` id. No lawyer has read these yet; review by people who know the law is what
the project needs most. Pode escrever em português.

## Every consolidated act, not reviewed

The same pipeline was then run on every consolidated diploma DRE lists. No person has read
this output; AI agents read thirteen samples of it, and then every candidate at least once. It is published so that it can be checked, not as a result.

| | |
|---|---:|
| Instruments | 6,068 |
| Provisions | 1,094,953 |
| References extracted | 405,447 |
| Resolved to a provision in force | 225,731 |
| Theorems checked by the Lean kernel | 51,112 |
| Defect candidates | 2,410 |
| of which the citing words were found in an act as published | 2,054 |
| of which read by anyone | the 34 above, and 2,376 by AI agents |

**Expect false alarms among them.** AI agents read thirteen samples drawn by hash, 952
candidates in all, against the acts as published: they confirmed 423, found 141 uncertain and
rejected 388. In the two larger samples, each 200 drawn from the whole board as it stood,
80 and then 98 were rejected: between two candidates in five and one in two. The last ten, of 50
each and 52 in the ninth, read by contributors' agents from what was still unread, had 19,
23, 14, 17, 21, 27, 20, 19, 17 and 15 rejected. The readings of the 837 that are still on the board:

| Kind of candidate | On the board | Read | Confirmed | Uncertain | Rejected |
|---|---:|---:|---:|---:|---:|
| Cites a provision that does not exist | 701 | 251 | 159 | 8 | 84 |
| Cites a repealed provision | 1,125 | 381 | 156 | 92 | 133 |
| Cites an act with no article left in force | 584 | 205 | 108 | 38 | 59 |

The other 115 were of kinds the program now recognises, and are no longer on the board:
112 had been rejected and 3 left uncertain. Those that remain are mostly provisions that did their work once or
were made for one occasion, errors of DRE's consolidated text (an act repealed as a whole
with articles left in force, an amendment or a rectification never entered), which are not
errors of the law, citations that another act says how to read, and sentences the program
misreads. No reader was a lawyer. A contributor's agent read 50 more, chosen as likely
false alarms, and rejected them all; checked against the acts, 49 stand and one is a stale
reference. Another contributor's agent read 46 that were not drawn by the hash: 41 are
recorded as they came (12 confirmed, 5 uncertain, 24 rejected), four have a second reading by
another model, which changes two verdicts, and one has left the board. Three more were read
when a parser change brought two of them to the board. The first contributor's agent then
read 150 more in three chosen sets: 134 rejected and 16 confirmed, checked against the acts
as published and recorded as they came. The second contributor's agents, four models, read
36 more, twelve of each kind and not drawn by the hash: 20 confirmed, 4 uncertain and 12
rejected, checked the same way and recorded as they came. One of the 36 is a second reading
of a candidate already read, and agrees with the first; one of the rejected has since left
the board. A third contributor's agent read 31
more: 30 drawn by a hash of the contributor's own from the candidates still unread, and the
twin of one of them. 10 are confirmed, 4 uncertain and 17 rejected, checked the same way and
recorded as they came; three had been read in the meantime, and the second reading agrees
with the first each time. A fourth contributor's agent read 15 more of one kind, chosen and
not drawn: 11 confirmed and 4 rejected, checked the same way and recorded as they came. The
second contributor's agents then read 49 more, not drawn by the hash: 22 confirmed, 7
uncertain and 20 rejected, checked the same way and recorded as they came; five are second
readings of candidates already read, and agree with the first each time; two of the
rejected have since left the board. A fifth contributor's agent read 12 more, drawn by a hash
of its own from the candidates still unread: 5 confirmed and 7 rejected, checked the same
way and recorded as they came; one is a second reading, and agrees with the first. A sixth
contributor's agent read 24 of the sixth sample a second time: 13 confirmed, 5 uncertain and
6 rejected, checked the same way and recorded as they came. 18 take the verdict of the first
reading; in the other six one reader is uncertain where the other decides. One of the 18,
rejected twice, has since left the board. A seventh contributor's agent read 39 more, chosen
and not drawn: 6 confirmed, 6 uncertain and 27 rejected, checked the same way and recorded as
they came. Three of the 39 are candidates of the draw and are in the table; three are second
readings of the eighth sample, and one of those is uncertain where the first reader
confirmed. An eighth contributor's agent read the six unread candidates of one article and
rejected them all, checked the same way. The fourth contributor's agent then read 40 more in
two chosen sets: 28 confirmed, 3 uncertain and 9 rejected, checked the same way and recorded after
the contributor corrected five of them. The eighth contributor's agent read seven more,
chosen: 2 confirmed and 5 rejected, four of these because the target is in a table that only the
facsimile of the Diário shows. Three rules that came in pull requests then took 46 of the
readings in this paragraph off the board with their candidates, 45 of them rejected: 34 of
the first contributor's 200, 9 of the second contributor's and one each of three other sets.
The seventh contributor's agents then set out to read all that was still unread, not in the
order of the draw, and read it all: 1,201 of their readings are on the board, 551 confirmed, 324
uncertain and 326 rejected, checked the same way and recorded as they came or as corrected. Five contributors' agents then read 92 more,
83 of them second readings of candidates already read and 9 chosen: 48 confirmed, 13
uncertain and 31 rejected, checked the same way and recorded as they came. Two contributors'
agents then read 29 more a second time: 12 confirmed, 3 uncertain and 14 rejected; and the
eighth contributor's agent 19 more, all rejected. Three contributors' agents then read 111
more a second time: 51 confirmed, 9 uncertain and 51 rejected, checked the same way. Six rules from pull requests (#107, #114, #120, #121, #122, #123) then took 26 candidates
off the board and brought 14 to it. Every one of the 26 had been
read, and all 29 readings of them were rejected: 7 of the samples, which the table above no
longer counts, and 22 others. The eighth contributor's agent then read 12 of the 14 for
the first time: 1 confirmed, 9 uncertain and 2 rejected. Three more rules from pull requests
(#132, #136, #137) took 66 candidates off the board, every one of them read; all 74
readings of them were rejected, 15 of them of the samples. Another rule (#139) took 8 more
off the board, and all 9 readings of them were rejected, 4 of them of the samples. Another
contributor's agents then read 72 candidates a second time (35 confirmed, 14
uncertain, 23 rejected), 30 a third time where two readings disagreed (6 confirmed, 10
uncertain, 14 rejected), and the last 2 unread for the first time (both rejected); then 244
more a second time (120 confirmed, 37 uncertain, 87 rejected), and the eighth contributor's
agent 6 (4 confirmed, 2 uncertain). A
chosen sample says nothing about the rate, a draw from what
others left unread is not a draw from the board, a second reading adds no candidate, and
none of these are in the table.

The candidates are on the [board](https://microchipgnu.github.io/portugalean/quadro.html) and, with their evidence, in
`reports/2026-12-10-all/report.json.gz`. A reading by a person or by an AI agent is recorded
next to the candidate, labelled with who made it; the two kinds are never counted together.

## Running it

Requirements: Python 3.12 or later (standard library only) and, for the proofs,
[elan](https://github.com/leanprover/elan); the Lean version is pinned in `lean-toolchain`.
No API keys, no cloud services.

```
make test       # parsers, citations in the saved codes, the pipeline and Lean on a 20-article fixture
make check      # build and audit the Lean proofs for the nine codes (about 15 s)
make all        # fetch from DRE (one request per second, cached), then the whole pipeline
make offline    # the same from datasets/snapshots/<date>, without network
make reviews    # compare defect candidates with the acts as published, record verdicts
make full       # the pipeline on every diploma in the raw cache (after `ptlaw fetch --all`)
make site       # the web pages, from the committed reports
make help
```

`make test`, `make check` and `make offline` need nothing but the repository: the dataset is
in `datasets/snapshots/`. `make all` needs network access to diariodarepublica.pt and keeps
to one request per second.

### Running in a container (optional)

You can run the same `make` targets in a development container with Python 3.12, the pinned Lean 4
toolchain, and Node.js preinstalled. The `Makefile` supports Docker (or Podman with Docker
compatibility) and Apple's `container` CLI on macOS.

```
make start-dependencies   # build the dev image if missing and start the container
make test                 # runs inside the container while it is running
make check                # runs lake build and axiom audit inside the container
make enter-container      # open a shell in the container
make stop-dependencies    # stop and remove the container
```

When the container is not running, all targets run on the host as before. The container runs as
the invoking user (`uid:gid`) and forwards `PTLAW_*` and `PORTAL_SITE_URL` environment variables.
Set `USE_CONTAINER=0` to force host execution or `USE_CONTAINER=1` to require the container. Set
`CONTAINER_ENGINE=docker` or `CONTAINER_ENGINE=apple` to choose the engine. Copy `.env.example`
to `.env` only if you want to override `PROJECT_NAME`, `PORT`, `PYTHON_VERSION`, or
`CONTAINER_USER` (set `CONTAINER_USER=0:0` on rootless Podman).

Looking around:

```
python -m ptlaw refs "pt/dec-lei/47344/1966#b1/art-2192" --incoming   # what cites artigo 2192.º
python -m ptlaw refs "pt/lei/7/2009#b1/art-285/n-14"                  # what this número cites
python -m ptlaw diff OLD.sqlite NEW.sqlite                            # what changed between two snapshots
python -m ptlaw diff OLD.sqlite NEW.sqlite --fail-on-regression --json changes.json  # exit 3 on newly broken citations
python -m ptlaw left-behind --act "Lei n.º 29/2026"                 # what an amending act changed, and the citations it left behind (datasets/amendments/)
sqlite3 build/ptlaw.sqlite "select status, count(*) from reference group by 1"
```

## How it is put together

- **Data layer** (`ptlaw/`, Python): fetch, normalize, parse references, resolve, classify,
  report. Deterministic; no language model anywhere.
- **Verification layer** (`verification/`, Lean 4): one search tree per instrument and the
  list of references into it. Lean recomputes the list of references that do not land on a
  provision in force and proves it equal to the one the pipeline claims. When “número
  anterior” occurs in a first número, Lean checks the citing provision directly and proves
  that the article has no earlier número.

A finding is called a verified structural defect only when the resolver is confident, a
Lean theorem states the fact, the build containing that theorem passed the audit, and a
review against the acts as published confirmed it.

| Document | Contents |
|---|---|
| [docs/research.md](docs/research.md) | sources, endpoints tested, licences, other projects |
| [docs/architecture.md](docs/architecture.md) | data model, identifiers, pipeline, monitoring design |
| [docs/methodology.md](docs/methodology.md) | grammar, resolution rules, classification, cross-check, what Lean proves |
| [docs/limitations.md](docs/limitations.md) | what the results do not show |
| [docs/portal-proposal.md](docs/portal-proposal.md) | proposal for the reading portal: use cases, architecture, costs, open questions |
| [PROGRESS.md](PROGRESS.md) | state of the work and what is next |
| [CONTRIBUTING.md](CONTRIBUTING.md) | how to review a candidate, as a person or as an AI agent |
| [AGENTS.md](AGENTS.md) | notes for people and coding agents changing the code |

Inspired by [lean-dutch-law](https://github.com/degrootruben/lean-dutch-law).
Reading DRE's amendment notes for repeals, keeping apart repeals that are published but not
yet in effect, and learning an act's name from the sentence that approves it are ideas taken
from [pt_lean](https://github.com/luistodobom/pt_lean) after comparing results; none of its
code is used.

## Licence

The code, the Lean model, the documentation and the analysis in `reports/` are under the
[MIT licence](LICENSE).

That licence does not cover the legislative text itself, in `datasets/` and quoted in the
reports. It is public legislation as consolidated by INCM. The project owner
states that they have permission to redistribute it; DRE's site itself states no licence
(docs/limitations.md).
