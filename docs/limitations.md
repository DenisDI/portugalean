# Limitations

What the results do not show, and what a reader should check before relying on them.

## The source

- **The consolidated text has no legal value.** Decreto-Lei n.º 83/2016, art. 2.º, describes
  it as "texto consolidado, sem valor legal". It is an editorial product of INCM. An error
  in the consolidation appears here as an error in the law. The acts as published were read
  for the 34 candidates of the nine codes and, by AI agents, for every candidate of the whole
  corpus, thirteen samples of 952 in all among them; no person has read the whole-corpus evidence.
- **DRE has no documented API.** The pipeline uses the internal endpoints of the website
  (docs/research.md, Part 2). They can change without notice; the client then stops with an
  error instead of ingesting something else.
- **DRE's site states no licence and no rule on automated access.** Since 2023 the law lets
  INCM "celebrar acordos, com ou sem contrapartidas financeiras, para acesso automatizado"
  (docs/research.md, section 1). The project owner states that they have permission to crawl
  DRE and to redistribute the text, which is public legislation. On that basis:
  - the normalized dataset with full text is committed under `datasets/snapshots/`. It is
    INCM's consolidated text, unchanged; it is not an official version and has no legal value;
  - the pipeline keeps to one request per second, caches everything and never fetches in
    parallel.
  Anyone reusing the dataset elsewhere should check the terms that apply to them.
- **Snapshots contain the future.** The text "as in force on 2026-12-10" includes nine
  articles of the Código de Processo Civil whose wording enters into force on 2027-06-10.
  They are flagged (`not_yet_in_force`), not removed.
- **DRE's metadata is not always consistent.** 31 articles are marked in force while their
  whole text is "(Revogado.)" (treated as repealed, and flagged); 98 more are marked in force
  and keep their wording while DRE's own latest amendment note says "Revogado pelo/a ..."
  (treated as repealed, and flagged `status_note_conflict`). The note is DRE's editorial
  reading: for the chapter on enfiteuse of the Código Civil the acts it names abolish the
  institute without naming the articles. Where the article's text has a "(Revogado.)" inside,
  the note may concern that part alone and the state field is followed; 14 have an entry into
  force earlier than the date of their own wording; the Constitution's ELI is malformed.
- **Repeal dates exist only for articles.** A repealed número or alínea is recognised by its
  text, "(Revogado.)"; DRE does not say when or by which act. The cross-check finds that in
  the amending acts.

## Coverage

- **Nine instruments** out of the 6,120 consolidated diplomas DRE lists. 341 references name
  something outside them (234 named instruments, 88 numbered acts, 19 EU acts); they are
  reported as external or missing source data. Whether those targets exist is unknown.
- **The catalog has 6,065 headers** for the 6,120 diplomas DRE lists; the others have no
  consolidated text there. A numbered act outside the nine codes is matched to a consolidated
  diploma through it, and reported as `not_ingested`.
- **Two snapshots, one day apart.** Earlier wordings of provisions are not ingested. A
  reference in a transitional rule to "the wording before Lei X" cannot be checked.
- **Only the consolidated diplomas.** Acts as published are fetched one by one for the
  cross-check, not ingested as a corpus.

## The structure parser

- Units below the article are **derived**, not given. The parser follows the numbering
  (`1 -`, `a)`, `i)`, `1)`) and reports an anomaly when the sequence breaks: 11 articles.
  A missing unit in one of those is never reported as a defect.
- 154 article labels do not match DRE's own number field (`identifier_format`); the label
  wins, and the mismatch is recorded.
- Tables, formulas and annex lists inside an article stay inside the unit they follow.

## The reference parser and resolver

- **Overall recall is unmeasured.** The source checks cover the citations in CIRC 75.º-A
  and look for printed article numbers and range ends in the nine codes. They can catch
  an omitted number even when the remaining references all pass the Lean check. They
  cannot count every citation that the grammar missed. A bare label in a later group
  requires an explicit plural head and its own parent. References to chapters, sections
  and annexes remain unresolved.
- **2,138 references are `unsupported`**: 1,566 sit inside quoted amending text and 572 are
  open sets or plural relative forms. They are not analysed.
- **807 are `ambiguous`.** The policy prefers this to a wrong answer; some of them hide real
  defects.
- **Long article labels can be ambiguous.** The snapshot indexes article suffixes of up
  to three letters. A failed lookup for a longer label cannot establish a missing article.
  An isolated word after a dash can resemble a suffix. In that case the resolver can leave
  a genuine reference to the shorter number unresolved.
- **A reference that resolves is not thereby correct.** A citation of artigo 12.º where
  artigo 13.º was meant passes. Structural analysis cannot see that.
- **Lists are judged item by item.** In `n.os 3, 4, 6 e 10 do artigo 72.º` only n.º 10 is
  flagged, although the article has been renumbered since the sentence was written and the
  other numbers may also point at the wrong content.
- **Approving and amending decrees** (body 0 of each diploma) are parsed, but almost
  everything they say about the code is historical. They contribute no defects.

## The findings

- **"Repealed target" is a statement about text.** Repealing acts often keep the repealed
  rule applicable to earlier facts. Where the cross-check or the reader found such a clause the verdict
  is `uncertain` (10 findings). Where none was found, there may still be one in an act that
  was not fetched.
- **"Structural defect" is not "legal defect".** Most of the 22 are stale cross-references
  that any practitioner reads past. A few change what the sentence says on its face.
- **The reviewer was an AI agent.** It read the official texts and wrote down its reasons,
  one paragraph per finding (`scripts/make_reviews.py`). No lawyer has reviewed the verdicts.
  Treat them as a prepared file for a legal reviewer, not as a legal opinion.
- **Relative references depend on the numbering extracted from the text.** For Código do IRC
  art. 51.º n.º 1 b), Lean proves that no positive número precedes n.º 1 in the article.
  Deciding whether the drafter meant the previous alínea remains a question for the reader.

## The whole corpus

`make full` runs the same pipeline on the 6,068 consolidated diplomas. What applies to the
nine codes applies there, and more:

- **None of it was read by a lawyer.** Of 2,410 candidates, 34 have the
  project's review and 2,376 a contributed reading by an AI agent. Of those, 1,506 were chosen,
  not drawn, and 33 were drawn by two contributors, each by a hash of their own, from what was
  still unread: neither is a measure of the rate on the board. Twice, 200 were drawn
  from the board as it stood (PROGRESS.md): of the first 200, 89 were confirmed, 31
  uncertain and 80 rejected; of the second, 70, 32 and 98. Between two candidates in five and
  one in two were false alarms, and the rules written since remove 62 of those 178. Ten more
  samples, of 50 each and 52 in the ninth, read by contributors' agents from what was then
  unread, had 27, 23, 32, 27, 23, 20, 20, 23, 22 and 22 confirmed, 4, 4, 4, 6, 6, 5, 10, 8, 11
  and 13 uncertain, and 19, 23, 14, 17, 21, 27, 20, 19, 17 and 15 rejected. Among the sample readings on the
  board, 159 of 251 missing targets are confirmed, 156 of 381 repealed targets and 108 of 205 targets in an act with no
  article in force. A confirmed
  reading says that the acts as published show what the program says, not that a lawyer
  would call it a defect.
- **A reading is only as good as the acts its reader opened.** Readings that called a
  citation of Lei n.º 67/98 left behind were published before anyone had opened Lei
  n.º 59/2019, whose art. 67.º, n.º 3, redirects such references where they concern data
  processed by the authorities to prevent, investigate or punish crime. They were corrected
  (PROGRESS.md). 112 candidates cite that law; which of them the clause reaches has to be
  read one by one, and for some the text does not settle it.
- **Classes of false alarm that are known and have no rule.** They are still on the board:
  - errors of DRE's consolidation, which only the act as published shows: an act repealed as
    a whole with articles left in force and no note of the repeal on them (Decreto-Lei
    n.º 306/2007, Decreto-Lei n.º 381/98, Decreto-Lei n.º 135/2004, Decreto-Lei n.º 102/2001,
    Portaria n.º 550-E/2004, Portaria n.º 278-C/2014), an article repealed inside a range and
    shown in force (Código dos Valores Mobiliários, arts. 247.º and 250.º; Decreto-Lei
    n.º 91/2009, art. 53.º), a número repealed in the act and not marked, an amendment or a
    rectification never entered (Lei n.º 102/2009, art. 85.º, which Declaração de Retificação
    n.º 20/2014 corrected), an article whose text stops halfway (Decreto-Lei n.º 165/2006,
    art. 36.º-A), and a cross-reference kept in the numbering it had before the act was
    renumbered and republished (Estatuto dos Militares das Forças Armadas of 1999,
    arts. 152.º and 154.º);
  - a republication annexed to an amending act that names what it republishes neither by
    number nor by a name the corpus has, or that a later republication replaced (Decreto-Lei
    n.º 270/2009), and one of an act whose articles DRE labels without the word "Artigo"
    (Portaria n.º 1473-B/2008, in anexo III of Portaria n.º 296-A/2013);
  - a clause on references to a regime described through the act that approved it (`o
    regime jurídico ... aprovado pelo Decreto-Lei n.º 317/2009`). The cross-check can
    show the published wording for two forms of this clause. A missing quotation does
    not rule out a redirect. The resolver cannot follow a repeal when DRE gives no
    repealing act or when a different act redirects the references (Lei n.º 59/2019,
    art. 67.º, n.º 3, for Lei n.º 67/98, which Lei n.º 58/2019 repealed);
  - a provision that did its work once (`cessam com a entrada em vigor do presente diploma`;
    `é prorrogado por mais dois anos`; `Até 30 de maio de 2021 é publicado`), a rule of
    transition that cites a repealed provision of its own act, and a sentence that keeps
    something alive on purpose (`Mantêm-se em vigor ...`);
  - an act made for one occasion that is neither a budget nor a decree on a state of
    emergency: the measures of the pandemic (Portaria n.º 82-C/2020, Portaria n.º 102-A/2021),
    a competition of one school year (Decreto-Lei n.º 57-A/2024), prices `a considerar em
    2018` (Portaria n.º 359/2017), a programme of European funds whose period is over
    (Decreto-Lei n.º 163-A/2000, for 2000 to 2006). Whether such an act is spent is often
    what a reading cannot settle: Portaria n.º 311/2018, made `para o período 2019-2023`, was
    still being amended for pending cases in 2026;
  - sentences the grammar misreads: números that follow their article with no comma between (`107.º
    n.os 1, 4 e 5, 111.º, n.º 2`), the números of a resolution of the Conselho de Ministros
    read as articles, `artigo n.º 14 do Decreto Legislativo Regional
    n.º 3/2015/A`, `alínea b) do n.º 2 e no n.º 2 do artigo 30.º`, `alínea anterior` at the
    start of a número, `neste número` after a count, `deste regulamento`
    inside an annex that numbers its own articles, and an article of a code named only in the
    heading (`Norma transitória no âmbito do Código do Imposto Municipal sobre Imóveis`);
  - an act that applies another to an autonomous region and cites that act's articles
    without naming it in the sentence (Decreto Legislativo Regional n.º 37/2006/M, art. 1.º-B,
    whose `artigo 4.º` is that of Decreto-Lei n.º 555/99).
- **The whole-act rule follows DRE's date.** Where DRE's notes show the citing act repealed
  as a whole, the day is the one DRE gives the repeal. Decreto-Lei n.º 166/2026 and Portaria
  n.º 394/2026/1 say their effects begin on 31 December 2026, after the snapshot, and DRE
  dates their repeals in August. The references concerned are not candidates either way.
- **The day of a repeal is DRE's, and DRE dates articles.** A número or an alínea of a
  repealed article carries the article's day. Where the article has repeal notes on two
  days the first is used (docs/methodology.md). Where a número was repealed by an act that
  DRE notes as a change of the article, before the article itself went, the day is too
  late, and a rule that asks whether the cited text was still in force on some day (the
  budget, a state of emergency, a time limit) may answer yes when it was not.
- **The cross-check found the citing words in an act as published for 2,230 candidates.**
  For the other 397 the acts named in DRE's amendment notes do not print the sentence as the
  consolidated text has it; nobody looked further.
- **The reference sample is 60.** 59 resolved references of 60 point at the provision the
  sentence means. The one that does not is a citation of an EU regulation's article read as
  the portaria's own, because the regulation is named after another citation.
- **Articles under a fragment id are not searched for citations.** Where a body has an
  article number twice, or DRE's label for an article could not be read (2,350 provisions,
  most of them the numbered points of older portarias: `7.º`), the provision is kept, its
  text is not parsed for references, and nothing resolves to it. A citation of an article
  number that a body has more than once is `ambiguous`.
- **Data anomalies are counted (23,828) and were examined by class, not one by one.** Most
  are differences of form between DRE's fields (`identifier_format`, `malformed_eli`,
  `entry_into_force_before_version`). Three classes produced false candidates and now have a
  rule (docs/methodology.md). 67 candidates rest on a repeal that DRE records in an
  amendment note while its state field says in force (`status_note_conflict`).
- **One state of DRE's is not understood.** 408 fragments, 250 of them articles in 60
  diplomas, carry `VersaoEstadoId` 5, which nothing DRE serves explains; many were added
  recently. They are treated as in force and flagged (`unknown_status`). 17 candidates cite
  such an article and 15 are cited from one.
- **A day changes little, and not nothing.** Between 2026-12-10 and 2026-12-11 DRE added 14
  consolidated diplomas, 76 articles changed state (Decreto-Lei n.º 165/2006 and Decreto-Lei
  n.º 360/99 were repealed) and 15 changed text; 3 candidates appeared and 5 went away. `ptlaw diff` shows it; the
  second day's dataset is not in the repository.

## The proofs

- Lean proves properties of the **encoded dataset**. It does not prove that the dataset is
  the law, nor that the citations were read correctly (docs/methodology.md, trust boundary).
- Each key field is below 1,000,000. All four-letter alíneas fit. The generator counts
  designations outside the encoding in `provisions_not_encodable`. Zero means
  “Artigo único” or no número. An explicit n.º 0 and its children are excluded.
  This affects two units in Decreto-Lei n.º 15/1984, art. 2.º, where the splitter
  interpreted the decimal `0.0196` as a número.
- A clean Lean build of the nine codes takes about 15 seconds of wall time (67 seconds of
  CPU time) on the laptop it was developed on. Kernel evaluation costs roughly
  0.3 ms per tree node per theorem, so the design of a few large theorems per instrument
  matters at scale. The whole consolidated corpus builds too (`make full`: 1,035,359
  provisions, 51,112 theorems). There 43 candidates have no theorem, all of them relative
  citations ("alínea anterior" inside a subalínea, "número seguinte") for which the model
  has neither a target key nor a proof on the citing side.
- The two-day check (`make lean-diff`, docs/methodology.md) proves that, among the citations
  the generator pairs across the two days, the regressions `ptlaw diff` reports are exactly
  the ones the two trees give. It takes both snapshots as given: it says nothing about
  whether either database is the law on its day. Which citations are paired is decided in
  Python (docs/methodology.md, trust boundary). A citation is matched across the days by the
  key of its old target, looked up in both trees. A citation whose words changed, or whose
  citing unit is gone, is not paired and not covered; neither is one the resolver does not
  check again on the new day (historical, ambiguous, unverifiable structure), nor one whose
  old target has no key (`refs_not_encoded` in the manifest). An instrument on one side
  only is not compared.
- A failed two-day build means the diff and the model disagree, which is not always a
  regression the diff missed. The known cases where both are right by their own
  definitions: a provision whose key changed between the days (a repeated designation
  whose occurrence index moved) is looked up under its old key; a repeated citation can
  pair in one and not the other, because the diff counts unique matches among the pairs
  that regressed and the generator among all checked pairs; and a citation now resolved as
  repealed but to a different provision than before is a regression to Lean and not to the
  diff. Read the citation the build names before acting on it.
- On the nine codes, with the Código Civil and the Código do Trabalho both changed, the
  two-day check took 23 to 30 seconds of wall time in two runs on the laptop it was
  developed on (13 to 18 s for the Código Civil, 9 to 11 s for the Código do Trabalho, one
  file after the other). A day on which no provision changed status writes no file.
- `ptlaw diff`, and the two-day check with it, is complete for one pair of databases, not for
  a chain of days. If an instrument fails to download on one day and a provision it cites
  into is repealed during that gap, the comparison of each day with the day before has the
  instrument on one side only, on both sides of the gap, and neither reports the repeal. On
  the test fixture, with the Código Civil missing on day 1: day 0 to day 1 gives no
  regression, day 1 to day 2 none, day 0 to day 2 one. The old side for an instrument has to
  be the last day it was ingested, not the day before (docs/architecture.md, Monitoring).

## Citations left behind

`ptlaw left-behind` (see docs/architecture.md, Monitoring) is a heuristic, and its suggestions
are marked on the portal as "sugestão automática — por verificar".

- **Pairing threshold.** A unit counts as moved to another number when its words are at least
  60% similar to the old unit's (`MOVE_RATIO`) and both have six words or more (`MIN_WORDS`).
  The values were read on the cases in the tests, not tuned on a sample. A shorter unit is
  paired across numbers only when its text is identical and its parent moved to the parent of
  the new unit (an alínea that moved with its número). A short unit that is identical but sits
  under a parent that did not move is not paired: it is shown as removed and added, and a
  citation of it is reported as "missing", without a suggestion. Two different provisions can
  read alike ("Não esteja assinada;"), so no fuzzy matching is done for short units.
- **The citation is assumed right before the act.** The suggestion says where the cited text
  went, not what the citing sentence means. CIRS art. 10.º-A n.º 1 cites "n.os 8 e 9 do artigo
  anterior" for exchanges of shares and mergers, which were already n.os 10 and 11 the day
  before Decreto-Lei n.º 97/2026. The check reports the citation, which is indeed stale, but
  blames the wrong act and suggests n.os 11 and 12, where the right ones are 13 and 14.
- **Version qualifiers.** The words that flag a citing sentence as possibly about a version
  ("redação", "introduzido", "presente lei", "na versão", "data da entrada em vigor",
  "anterior à") are a regular expression. They are a sign, not a reading: a flagged citation
  may be intentional, and an unflagged one may be as well.
- **Citing text in other acts.** When the citing article is in a code the act also changed,
  the sentence is compared in the two versions. When it is in another act, the check is
  coarse: an amendment note naming the act counts as "updated by the act", whether or not
  that note concerns the sentence, and an article changed after the act is "not checked".
- **Publication and entry into force.** DRE serves the version by publication date, so the
  comparison is of the day before and the day of publication, and a change is attributed to the
  act by the amendment notes. Entry into force can be later; changes of other acts published
  on the same day are listed apart and not attributed.
- **The verdict is about the day of the act.** The check compares the day before the act with
  the day of its publication, but the citations come from a later database. A citation of an
  article whose text or repeal status in the database differs from the act's version, or that
  is gone, is counted as not checked (`cited_changed_later`), not as fine or left behind. A
  citation already updated by the act, or not checked for another reason, keeps that class.
- **The amending act is not read.** The check never opens the act itself, so a clause in it that
  says how references to the old numbers are to be read goes unseen. Decreto-Lei n.º 97/2026,
  art. 14.º ("Referências legais"), is an example; it covers other references only.
- **Not covered.** Section headings (Livro, Título, Capítulo) are not compared. A citation of
  a whole article is checked only for repeal. Relative citations ("número anterior") are not
  checked, since they move with their unit.

## The tooling

- No linter is configured. CI runs on Python 3.12; local development used 3.14 and 3.15.
