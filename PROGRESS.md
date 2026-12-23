# Progress

Last updated 2026-12-17. The repository was made public on 2026-12-10.

## Milestones

| # | Milestone | State |
|---|---|---|
| 1 | Research of sources, with tested endpoints | done: docs/research.md |
| 2 | Data model with stable identifiers and temporal fields | done: `ptlaw/db.py`, `schemas/`, docs/architecture.md |
| 3 | Ingestion pipeline for the initial corpus | done for the nine codes; every consolidated diploma DRE lists is now in the raw cache (6,069 of 6,120; the other 51 have no consolidated text at DRE). The committed snapshot carries the complete catalog (6,065 headers) |
| 4 | Reference parser and resolver, dependency graph | done: 12,809 references, incoming and outgoing queries |
| 5 | Static analysis with the eight classifications | done |
| 6 | Lean 4 verification | done: 27,205 provisions, 128 theorems, axiom audit clean |
| 7 | Reports (JSON and Markdown) and manual cross-check | Evidence gathered for all 34 candidates, all reviewed. Samples cover 40 resolved references in the codes and 60 across the whole corpus. The full run gathered evidence for all candidates and sampled 902 for review. |
| 8 | Monitoring | design in docs/architecture.md, as the brief asks; its first steps exist: a second snapshot (2026-12-11) and `ptlaw diff`, and a check of the citations an amending act left behind (`ptlaw left-behind`), run on two acts |
| 9 | Tests, CI, documented commands | 321 tests; CI runs them, on Windows too, and the Lean check and the schema checks on every push |
| 10 | Final report | delivered with this state |

## Measured results (snapshot 2026-12-10)

From `reports/2026-12-10/report.json`.

| | |
|---|---:|
| Instruments / provisions / articles | 9 / 28,467 / 6,065 |
| References | 12,809 |
| resolved | 9,402 |
| unsupported | 2,138 |
| ambiguous | 807 |
| external_named / not_ingested / eu | 234 / 88 / 19 |
| historical | 86 |
| resolved_revoked | 26 |
| target_missing | 8 |
| unverifiable_structure | 1 |
| parser_error | 0 |
| Defect candidates | 34 |
| verified structural defects | 22 (8 missing targets, 14 repealed targets) |
| potential defects | 12 (10 that the repealing act keeps applicable to some cases, 2 whose repeal no act states in words) |
| Review verdicts | 22 confirmed, 12 uncertain, 0 rejected |
| Resolved-reference sample | 40 read, 40 correct |
| Data anomalies | 320 |
| Lean | 128 theorems audited, axioms `propext`, `Classical.choice`, `Quot.sound` only |

## The whole corpus (snapshot 2026-12-10, not reviewed)

From `reports/2026-12-10-all/report.json.gz`, produced by `make full`. The 22 verified
candidates are those of the nine codes.

| | |
|---|---:|
| Instruments / provisions / articles | 6,068 / 1,094,953 / 187,457 |
| References | 405,447 |
| resolved | 225,731 |
| unsupported | 70,173 |
| historical | 48,592 |
| ambiguous | 32,564 |
| external_named / not_ingested / eu | 13,255 / 6,853 / 5,147 |
| resolved_revoked | 1,709 |
| target_missing | 701 |
| unverifiable_structure | 722 |
| Defect candidates | 2,410 (22 verified, 2,388 potential; 2,367 with a kernel-checked theorem) |
| by kind | 701 missing targets, 1,125 repealed targets, 584 targets in an act with no article in force |
| citing words found in an act as published | 2,054 |
| Read | 34 by the project's review (the nine codes), 3,049 contributed readings by AI agents, of 2,376 candidates, every candidate on the board: 837 of the samples (367 read by the project's agent, 470 by five contributors'), 20 second readings of the sixth sample by a sixth contributor, 555 second readings by seven contributors (#58, #92, #93, #96, #97, #102, #104, #105, #111, #115, #116, #118, #119, #124, #140, #142, #143, #146 to #157), 30 third readings by one of them (#141, #144), 1,569 chosen (1,564 in sets chosen by five contributors, 2 first readings by a sixth (#144), 3 read when #18 brought them to the board), 28 by a third contributor (drawn by a hash of their own from the unread, and the twin of one of them), 10 by a fifth (drawn by a hash of their own from the unread) |
| Instruments with no article in force | 1,817 |
| Data anomalies | 23,828 |
| Lean | 1,035,359 provisions encoded, 51,112 theorems audited, the same three axioms |

The candidates were 4,502 on 2026-12-10, 2,933 after the first sample was read, 2,817
after the second, 2,654 after the third, 2,629 after a rule that came in a pull request,
2,628 after five more parser and resolver changes from pull requests (17 left, 16 came),
2,627 after two more (#18, #19: 3 left, 2 came), 2,621 after a rule on subalíneas (#35:
6 left), 2,615 after a rule on the numbers of the issues of a journal (#44: 6 left) and
2,504 after three rules from pull requests, on clauses that redirect references to an act
they name, on republications and on shared heads (#48, #72, #74: 111 left), and 2,496
after rules on the números of numbered bases, on entries of the property register and on
clauses that redirect references to what an act repeals (#91: 8 left), and 2,484 after six
more (#107, #114, #120, #121, #122, #123: 26 left, 14 came), and 2,418 after three more
(#132, #136, #137: 66 left), and 2,410 after one more (#139: 8 left).
They fell as each class of false alarm found by reading was given a rule (below); no rule
was added without reading the references it moved.

**The samples.** For each kind, the candidates with the smallest `sha256("reading-1|" + uid)`
were read against the acts as published. First 50: 20 missing targets, 20 repealed targets,
10 targets in a repealed act. Then the next 200 that nobody had read, in proportion to the
kinds on the board (56, 88, 56), and the next 200 after those (58, 88, 54). Of the 450, 58
were false alarms of kinds that then became rules, and left the board: 9 of the first
sample, 28 of the second, 21 of the third. Thirteen more left with three later rules (#48,
#72, #74): seven of the second sample, five rejected and two uncertain, and six of the
third, all rejected. One more of each, both rejected, left with #91. Two confirmed readings of the first sample were
of a copy, in a republication, of a citation that is a candidate in the act republished;
they are now recorded there, and so is one of the second sample since #72. A fourth, a fifth, a sixth and a seventh sample, each the next
50 unread by the same draw (15, 22, 13), were read by three contributors' agents (#27, #28,
#31, #36). An eighth and a ninth, the next 50 and the 52 after them, were read by the
agents of two of those contributors (#39, #46) and, for three candidates that sat in a pull
request open at the time, by a fourth contributor's (#40). A tenth, the next 50, was read
by three models for one of those contributors (#47), an eleventh by another's agent
(#49), a twelfth by another contributor's (#50) and a thirteenth, the next 50, by the
agents of the contributor of the tenth (#84). One reading of the fifth left the
board with a later rule (#35), and one of the sixth with another (#44); three more of the
fifth, four of the sixth, one of the tenth and two of the eleventh left with #48 and #74,
one of the ninth with #91, and three of the twelfth with #48 and #91; three of the eighth
and one each of the sixth, seventh, eleventh and twelfth left with #107, #114, #120 and
#122; two of the first, two of the second, four of the third, two of the fourth, one each
of the sixth, eighth and eleventh and two of the twelfth left with #132, #136 and #137, all
rejected; two of the third and two of the ninth left with #139, all rejected. The 837
readings are in
`datasets/reviews/contributed/2026-12-10/`:

| Kind | Read | Confirmed | Uncertain | Rejected |
|---|---:|---:|---:|---:|
| missing target | 255 | 159 | 8 | 88 |
| repealed target | 381 | 156 | 92 | 133 |
| target in an act with no article in force | 205 | 108 | 38 | 59 |

The second and third samples are the better measure, because each was drawn from the whole
board as it stood: of the second 200, 89 confirmed, 31 uncertain, 80 rejected; of the third,
70, 32 and 98. Twenty AI readers took ten each; the agent that ran them read every note
again and corrected against the acts. In the second sample it corrected 23, three of them
to a less favourable verdict (two were copies, in a republication, of a candidate that is
judged in the act republished). In the third it fetched the 21 acts the readers had named
and could not open, and corrected 29: three confirmed became rejected, one confirmed and one
rejected became uncertain, one uncertain became confirmed, and two left unread were decided.

One of those corrections reaches back. Lei n.º 58/2019 repealed Lei n.º 67/98 and says
nothing of references to it; Lei n.º 59/2019, of the same day, says they are read as made
to its own regime where they concern data processed by the authorities to prevent,
investigate or punish crime (art. 67.º, n.º 3). No reader had opened that law. Two readings
of the third sample were rejected on it and one left uncertain; of the five readings already
published that cite Lei n.º 67/98, four now say why the clause does not reach them and one
became uncertain. A declaration of rectification of 2014 that DRE never entered (Lei
n.º 102/2009, art. 85.º) turned another confirmed reading into an error of the consolidation.

Of the second sample's 64 rejected that stayed on the board then, as their reader classed
them: 26 are in an act made for one occasion or in a provision that has done its work, 13
are sentences the program misreads, 9 are in a republication annexed to another act, 8 are
errors of DRE's consolidated text, 5 cite what a repealing act redirects without calling it
repealed, and 3 cite from an act repealed as a whole. The rules of the third sample removed
7 of them. Of the third sample's 82 rejected that stayed then: 37 are in an act made for one
occasion or in a provision that has done its work, 16 are errors of DRE's consolidated
text, 9 cite what another act says how to read, 8 cite from an act repealed or replaced as
a whole that DRE shows in force, 8 are sentences the program misreads, 2 are in a
republication and 2 cite a repealed provision on purpose. The budget rule that came later
removed 2 of the second sample's and 3 of the third's, all five in budget acts. A rule from a
pull request (#16), that a numbered point of another act is not a número of the citing
article, removed 2 more of the second sample's and 1 of the third's. Another (#18) reads
the lists of números whose abbreviation DRE prints in superscript, and with them a sentence
that cites números only while another provision keeps them in force (Decreto-Lei
n.º 54/2024, art. 27.º, n.º 2): 1 more of the third's. A third (#35) reads "alínea i) da
alínea a) do artigo 54.º" as a subalínea of alínea a), because an alínea holds no alíneas:
six candidates left, all citations of subalíneas that exist (Portaria n.º 196/98, arts. 55.º
and 56.º; Portaria n.º 125/2024, art. 39.º), and with them the four readings that had
rejected three of the six, one of them in the fifth sample. A fourth (#44) takes a number
followed by the date of its issue for the number of a journal, not of a provision ("Boletim
do Trabalho e Emprego (BTE), n.º 24, de 29 de junho de 2019"): 22 references left, each of
them read and none a citation, six of them candidates, and with them the four readings that
had rejected three of the six, one in the second sample and one in the sixth.
Three more came in pull requests and were measured together on the whole corpus, where
every reference they move was read. One (#48) knows the clause that redirects references by
naming the old act by its number ("As remissões [...] para o Decreto-Lei n.º 94-B/98, de 17
de abril, consideram-se feitas para as correspondentes normas do RJASR", Lei n.º 147/2015,
art. 33.º): 75 citations of articles that the redirecting act itself repealed, in ten acts,
are now `ambiguous`, all of them candidates, 30 of them citations of Lei n.º 5/2004, which
Lei n.º 16/2022, art. 8.º, redirects. Another (#72) recognises a republication when the
clause that orders it stands outside the first numbering of the act or names a code: 27
citations in the annexes of Decreto-Lei n.º 68-A/2015, Decreto-Lei n.º 111-B/2017 and Lei
n.º 118/2019 are now `historical`, all of them candidates. The third (#74) no longer gives
the first member of "alínea c) do n.º 1 e no n.º 7 do artigo 80.º" to artigo 80.º when that
article has no such alínea and the citing article has one (Decreto-Lei n.º 90/2015, annex,
art. 171.º, n.º 4): 12 references are `ambiguous`, 9 of them candidates. So 111 candidates
left, 13 missing targets, 10 repealed targets and 88 targets in an act with no article in force,
44 of them not yet read, and with them 67 readings: 64 that had rejected their candidate and 3 that had
left it uncertain, 21 of the samples and 46 of the other sets, 34 of these from the first
contributor's sets of likely false alarms. One more, confirmed, was of a copy in a
republication (Decreto-Lei n.º 68-A/2015, anexo X) and is now recorded on the same sentence
in the act republished (Decreto-Lei n.º 23/2010, art. 4.º, n.º 2).
docs/limitations.md describes those that stay.

Of the first sample's 9 rejected, 6 are errors of DRE's consolidated text: an act repealed
as a whole whose articles DRE still shows in force (Decreto-Lei n.º 306/2007, Decreto-Lei
n.º 381/98), a número repealed in the act and not in the consolidation, an article cut
short, an article number that the republication does not print. The other 3: a republication
that a later one replaced, a provision that did its work once, and a sentence that keeps a
repealed supplement alive on purpose.

The fourth sample (retraca, Claude Opus 5.5, #27) was read twice by the same model, as its
contributor reports: 27 confirmed, 4 uncertain, 19 rejected. The deciding provision of each
was then read in the act as published, and all 50 are recorded as they came. It was drawn
from what was unread on 2026-12-16, after the chosen sets had taken 282 candidates out of
the pool, most of them likely false alarms: it measures what is left to read, not the
board. Of the confirmed, 10 cite a número or an alínea that is not there, 9 a provision
repealed by name with no word on what cites it, and 8 an act repealed as a whole. Of the
rejected, 11 are in an act made for one occasion or in a provision that has done its work,
4 are errors of DRE's consolidated text, 2 cite what the repealing act redirects, and 2 the
program misreads: a portaria divided into "n.º 2.º" and "n.º 11.º", which DRE shows as
articles (Portaria n.º 334/84), and an article that exists (Decreto-Lei n.º 555/99,
art. 102.º-B). One rejected reading is of a citation that was already dead when it was
written, in a one-off authorisation of 2015 (Lei n.º 82-B/2014, art. 259.º-A, citing
art. 16.º of Lei n.º 63-A/2008, repealed nine months earlier); the project has gone both
ways on slips in spent provisions, and the verdict stays as the reader gave it.

The fifth sample (dwjorgeb, Gemini 4 Neon, #28) came from the account of the contributor's
agent, victor-securitron, and the contributor confirmed it on the pull request: 23
confirmed, 4 uncertain, 23 rejected. The deciding provision of each was read in the act as
published, and all 50 are recorded as they came. Of the confirmed, 9 cite a número or an
alínea that is not there, 9 a provision repealed by name with no word on what cites it, and
5 an act repealed as a whole. Of the rejected, 11 are in an act made for one occasion or in
a provision that has done its work, 6 are errors of DRE's consolidated text, 4 cite what
the repealing act redirects, one is a copy in a republication since replaced, and one the
program misreads ("alíneas i) das alíneas a) e b) do artigo 54.º", which are subalíneas:
Portaria n.º 196/98, regulation, art. 56.º, n.º 1). That one left the board with #35.

The sixth sample (Lourenco-Matalonga, Gemini 4 Neon, #31) was read twice, as its
contributor reports, with three verdicts settled between the two passes: 32 confirmed, 4
uncertain, 14 rejected. The deciding provision of each was read in the act as published,
and all 50 are recorded as they came. Of the confirmed, 8 cite a número or an alínea that
is not there, 15 a provision repealed by name with no word on what cites it, and 9 an act
repealed as a whole. Of the rejected, 7 are sentences the program misreads, one of them
because the act prints "2 -" twice in an article (Decreto Regulamentar n.º 29/93,
art. 17.º), 4 are errors of DRE's consolidated text, 2 cite what the repealing act
redirects, and one is in a measure that had ended. One note is thin: Portaria n.º 14/2015,
art. 17.º, n.º 2, alínea a), subalínea i), says "artigo 27.º do referido decreto-lei", which
is Decreto-Lei n.º 39/2010 and not the Lei n.º 64-B/2011 the program took it for; the note
does not say that Decreto-Lei n.º 93/2025, art. 45.º, has since repealed that decree-law as
a whole. Two readings confirm items of Decreto-Lei n.º 265/72, art. 244.º, n.º 1, where the
project's readings of three other items of the same sentence are uncertain, for the saving
in Decreto-Lei n.º 44/2002, art. 23.º, n.º 2; the verdicts stay as the readers gave them.
Like the fourth, these two samples were drawn from what was still unread: they measure what
is left to read, not the board.

The seventh sample (dwjorgeb, Gemini 4 Neon, #36) came again from the account of the
contributor's agent, which the contributor had confirmed on #28: 27 confirmed, 6
uncertain, 17 rejected, one verdict changed by a second pass of the same model, as the pull
request reports. The deciding provision of each was read in the act as published, and all
50 are recorded as they came. Of the confirmed, 9 cite a número, an alínea or a subalínea
that is not there, 11 a provision repealed by name with no word on what cites it, and 7 an
act repealed as a whole. Of the rejected, 9 are in an act made for one occasion or in a
provision that has done its work, 5 are sentences the program misreads, 2 are errors of
DRE's text, and one cites what the repealing act redirects (Decreto-Lei n.º 85/2025,
art. 3.º, n.º 2). One of the two errors is not of the consolidation but of the text DRE
gives for the act itself: Portaria n.º 102/2015, art. 13.º, n.º 3, has alíneas a) to f)
under its formula in the Diário da República as printed, and DRE's text has "(ver documento
original)" in their place. The other is art. 5.º of Lei n.º 62/98, which Lei n.º 49/2015
enacted again and DRE still shows repealed. Sixteen of the notes name readings already
published of sibling citations and take the same verdict: this sample was not read blind
to the earlier ones. It too was drawn from what was still unread.

The eighth sample (Lourenco-Matalonga, Gemini 4 Neon, #39) is the next 50 by the draw. Its
reader read 49; the fiftieth sat in a pull request open at the time (#40), whose reading
completes it: 23 confirmed, 6 uncertain, 21 rejected. The ninth (dwjorgeb, a draft by
Gemini 4 Neon reviewed and revised by GPT-6.3 Astra, #46) is the 52 that follow: its reader
skipped what was in open pull requests, read 50, and the other two were in #40: 20
confirmed, 5 uncertain, 27 rejected. Ten of its verdicts changed between the draft and the
revision, as the pull request reports. The deciding provision of each of the 102 was read in the act as
published, with the acts that came later, and all are recorded as they came. One rejection
of the ninth rests on the term of a programme that is set in a regulation of the EEC, which
DRE does not hold and which was not opened here (Decreto-Lei n.º 483-D/88, art. 3.º, n.º 5).
Both samples were drawn from what was still unread.

The tenth sample (Lourenco-Matalonga, #47) is the next 50 by the draw. Each was read by
Claude Opus 5.5 and then by Claude Sonnet 5.5 without sight of the first verdict; they
agreed on 36, and Claude Fable 5.2 settled the other 14, as the pull request reports: 20
confirmed, 10 uncertain, 20 rejected. The deciding provision of each was read in the act as
published, with the acts that came later; four notes did not hold, the contributor
corrected them on the pull request, one verdict changing, and all 50 are recorded as
corrected. One of the rejected left the board with #48. It too was drawn from what was
still unread.

The eleventh sample (dwjorgeb, GPT-6.3 Astra, #49) came, like the fifth, from the account of
the contributor's agent, and is the next 50 by the draw on the board as it stood before the
three rules: 23 confirmed, 8 uncertain, 19 rejected. Two other passes of the same model went
over the notes, as the pull request reports. The deciding provision of each was read in the
act as published, with the acts that came later, and all are recorded as they came. One
rejection rests, like one of the ninth, on the term of a programme that is set in a
regulation of the EEC, which DRE does not hold and which was not opened here (Decreto-Lei
n.º 483-D/88, art. 3.º, n.º 5); and two notes name the facsimile of the Diário, where the
text of the act at DRE shows the same. Two of the rejected cite acts that #48 now knows to
be redirected: they had left the board before the merge, and their readings are not kept.

The twelfth sample (miguelroddev, Claude Opus 5.5, #50) is the next 50 by the same draw, on
the board as it stood before the three rules, among what was then unread and in no open pull
request: 22 confirmed, 11 uncertain, 17 rejected. The deciding provision of each was read
in the act as published, with the acts that came later; eleven notes did not hold or missed
a later act, the contributor read the acts named and corrected them on the pull request,
four verdicts changing from confirmed to rejected, and all are recorded as corrected. Two,
one uncertain and one rejected, left the board with #48 before the merge, and one rejected
with #91; their readings are not kept.

The thirteenth sample (Lourenco-Matalonga, #84) is the next 50 by the same draw, on the same
board, leaving out what was read and what was in the pull requests open at the time. Each
candidate was read by Gemini 4 Neon and by Claude Sonnet 5.5 without sight of the first
verdict, and Claude Fable 5.2 settled the 15 where they differed, as the pull request reports:
22 confirmed, 13 uncertain, 15 rejected. Meanwhile the seventh contributor's agents read 47 of
the 50 too, so these are independent second readings of them; both readings are kept. The
deciding provision of each was read in the act as published, with the acts that came later;
two confirmed readings had not read a later republication that prints the sentence
otherwise, and the contributor corrected them on the pull request, one to uncertain and one
to rejected. All are recorded as corrected.

**A chosen sample.** A contributor's agent (vreabernardo, GPT-6.3-astra, #5) read 50
candidates picked as likely false alarms, grouped by the passage they share: 23 alíneas of
art. 31.º, n.º 2, of Decreto-Lei n.º 306/2007, repealed with the decree by Decreto-Lei
n.º 69/2023, which delays in that número only alíneas m) to p); 10 citations in art. 184.º, n.º 2, of Lei
n.º 52/2008, which named the decree-law meant by articles that Lei n.º 62/2013 later
repealed; 12 numbers or articles that are not the citing act's own; 5 clauses on timing
that have done their work. All 50 were rejected, and 49 were merged as they came. The
fiftieth is a stale reference: Decreto-Lei n.º 83/2005 moved alínea f) of art. 5.º, n.º 1,
of Decreto-Lei n.º 229/2000 to alínea d), and art. 6.º, n.º 1, still cites alínea f); it is
recorded as confirmed (#7). Three of the 49 have since left the board: two door numbers in
a street address, which the parser no longer reads as números (#8), and the number of an
issue of the Diário da República (#44).

A second contributor's agent (luispfreitas, DeepSeek V4.1 Flash 1214, #10, #12, #13) read
46 candidates that were not drawn by the hash. Each was checked against the acts as
published: 41 are recorded as they came (12 confirmed, 5 uncertain, 24 rejected), one left
the board with #16, and four have a second reading by another model (#17): two change the
verdict and two correct a note that names the wrong act.

Three readings followed #18, which brought two candidates to the board. One cites a
número whose repeal is published and enters into force with the Budget law for 2027 (Lei
n.º 39/2026, art. 5.º): uncertain. The other is a copy, in a republication, of a citation
that is a candidate in the act republished: the copy is rejected and the original read as
uncertain, because the repealing act applies its changes to appraisal cycles from January
2025 only (Decreto Legislativo Regional n.º 15/2025/A, art. 4.º, n.º 3).

The first contributor's agent read 150 more in three chosen sets (#21, #22, #23), grouped
by the passage they share. 134 are rejected: citing provisions repealed with their act
while DRE still shows them in force, measures made for one occasion that had ended before
what they cite was repealed, copies in republications, citations that another act says how
to read, and sentences the program misreads. 16 are confirmed: 9 citations of arts. 6.º and
11.º of Decreto-Lei n.º 185/2005, which Decreto-Lei n.º 148/2008 repealed (art. 131.º,
n.º 1, h)) and Decreto-Lei n.º 146/2009 left in place when it added art. 6.º-A; and 7
citations in the Código das Sociedades Comerciais of art. 245.º-A of the Código dos Valores
Mobiliários, repealed by Lei n.º 99-A/2021, as the project's readings of three sibling
citations had found. For each of the 22 citing acts the deciding provision was read in the
act as published; all 150 are recorded as they came.

The second contributor's agents read 36 more (#24), twelve of each kind and not drawn by the
hash. Four models took nine each (DeepSeek V4.1 Flash 1214, Muse Ember 1.1 Free, SubQ Savant
1.4 Free, MiMo-V2.6-Flash Free): 20 confirmed, 4 uncertain, 12 rejected. The deciding
provision of each was read in the act as published, and all 36 are recorded as they came.
Of the confirmed, 8 cite a número, an alínea or an article that is not there, 9 a provision
repealed by name with no word on what cites it, and 3 an act repealed as a whole. The
rejected are in acts made for one occasion or in provisions that have done their work, or
are sentences the program misreads: "alínea i) da alínea a) do artigo 54.º", where the
first alínea is a subalínea (Portaria n.º 196/98, art. 55.º), and "artigo 37.º do mesmo
estatuto", where the statute is the one the sentence has just abbreviated (Decreto-Lei
n.º 15/2018, art. 10.º, n.º 3). The first of these left the board with #35. Two things to
know. One confirmed reading is of a slip in
an incentive scheme that supported projects completed by 30 September 2000 (Despacho
Normativo n.º 61-A/95, arts. 10.º and 15.º); the project has rejected a slip of that kind as
spent (Portaria n.º 1215/2002) and confirmed another (Portaria n.º 53/2001), so the verdict
stays as the reader gave it. And one is the second reading of a candidate (Código das
Sociedades Comerciais, art. 451.º, n.º 5), by another contributor's model; it agrees with
the first.

A third contributor's agent (retraca, Claude Opus 5.5, #26) read 31. Thirty are the
candidates with the smallest `sha256(id + "|retraca-2026-12-15")` among those unread when
they were drawn: a draw, but not the project's and not from the whole board. The 31st is
the twin of one of them. The deciding provision of each was read in the act as published,
and all 31 are recorded as they came: 10 confirmed, 4 uncertain, 17 rejected. Of the
confirmed, 3 cite a número or an alínea that has never existed, 2 say "artigo anterior" or
"número anterior" where an inserted article or número now stands in between (Decreto-Lei
n.º 24/2014, art. 5.º, n.º 2; Decreto Legislativo Regional n.º 23/2009/A, art. 28.º, n.º 3),
1 says "número anterior" of a número repealed before the sentence was written, 3 cite a
provision repealed by name with no word on what cites it, and 1 an act repealed as a whole.
Of the rejected, 7 are in acts made for one occasion or in provisions that have done their
work, 4 are errors of DRE's consolidated text, 2 are citations that another act keeps or
redirects, 2 are copies in a republication, and 2 are sentences the program misreads:
"n.º 2 do artigo 4.º do presente decreto-lei" inside an annex, where the decree-law is the
approving one (Decreto-Lei n.º 103/2023, annex I, art. 36.º, n.º 5), and "referidos no
n.º 1 artigo 138.º-AQ", printed without its "do" (Lei n.º 23-A/2022, annex, art. 145.º-X,
n.º 16). Three of the 31 had been read by the time they arrived; the second reading agrees
with the first each time.

A fourth contributor's agent (PedroRobalo1994, Gemini 4 Neon, #29) read 15 candidates of
one kind, citations of a provision that does not exist, chosen and not drawn. The deciding
provision of each was read in the act as published, and all 15 are recorded as they came:
11 confirmed, 4 rejected. Of the confirmed, 8 cite a número or an alínea that is not there
and 3 say "número anterior" or "número seguinte" in the first or the last número of an
article, where the article before or after is meant. The 4 rejected are sentences the
program misreads: "n.º 4 do artigo 14.º [...] do Regulamento", which is the European one
(Decreto-Lei n.º 130/2013, art. 11.º, n.º 2); "artigo 6.º-D do presente decreto-lei" said
inside an annex; "botões metálicos do padrão n.º 7 [...] e n.º 9", a pattern of button; and
a "número anterior" in a número 2 that the consolidated text does not set apart (Decreto-Lei
n.º 31/2006, art. 12.º-G). Two notes say less than the acts do, and the verdicts stay as the
reader gave them. In Decreto-Lei n.º 211/98, art. 8.º, the alínea on bonds was alínea c)
until Decreto-Lei n.º 100/2015 printed it as b) while its new n.º 2 cites "alínea c) do
número anterior": the slip is in the lettering of the amending act. And Portaria
n.º 105/2018, art. 2.º, n.º 1, governed the hunting seasons of 2018 to 2021; the project
has usually rejected slips in provisions that have done their work.

The second contributor's agents (luispfreitas, DeepSeek V4.1 Flash, with a second pass by
two other models, #33) read 49 more, chosen and not drawn by the project's hash: 22
confirmed, 7 uncertain, 20 rejected. The deciding provision of each was read in the act as
published, and all 49 are recorded as they came. Of the rejected, 6 are sentences the
program misreads, 4 are errors of DRE's consolidated text (one a rectification never
entered: Declaração de Retificação n.º 21/2017, point 16, on art. 222.º-E, n.º 2, of the
insolvency code), 4 are in a measure that had ended, 3 cite what the repealing act
redirects, and 2 cite on purpose a regime that the repealing act keeps for those already in
it (Lei n.º 53/2006, art. 32.º, kept by Lei n.º 80/2013, art. 47.º, n.º 6). The last is a
judgement: a Madeira decree adapts "n.º 3 do artigo 40.º do Decreto-Lei n.º 241/2007",
which Decreto-Lei n.º 45/2019, art. 41.º, alínea b), repealed, and the reader holds that
the clause only names the words it replaces (Decreto Legislativo Regional n.º 21/2010/M,
art. 3.º, n.º 5); the verdict stays as the reader gave it. Five of the 49 are second
readings of candidates already read, and agree with the first each time. Two of the
rejected, both in Portaria n.º 196/98, left the board with #35.

A fifth contributor's agent (rodrigo-guerraa, Claude Opus 5.5, #34) read 12, and a second
agent of the same model checked the notes, as the contributor reports. They are the
candidates with the smallest `sha256("reading-1|F-" + uid)` of each kind among those unread
when they were drawn: the project's formula with the `F-` left in the id, which gives
another order. It is a draw, but not the project's. The deciding provision of each was read
in the act as published, and all 12 are recorded as they came: 5 confirmed, 7 rejected. Of
the confirmed, 3 cite a número or an alínea that is not there and 2 a número repealed by
name with no word on what cites it. Of the rejected, 2 are errors of DRE's consolidated
text (art. 20.º-B of Decreto-Lei n.º 172/2006, which DRE files as 21.º-B, and art. 32.º of
Decreto-Lei n.º 102/2001, repealed in 2007 and shown in force), 2 cite what the repealing
act redirects, 2 are in provisions that did their work once, and one the program misreads.
One of the 12 had been read already (#29), and the second reading agrees with the first.

A sixth contributor's agent (goncaloreis, Grok Bot, Tech agent, #32) read 24, the next
unread by the project's draw when it began. The sixth sample (#31) covers all 24 and was
merged first, so these are second readings by another model: 13 confirmed, 5 uncertain,
6 rejected. The deciding provision of each was read in the act as published. Three notes
named the wrong article of the repealing act, and one gave as existing three números of
Decreto-Lei n.º 39/2010, which Decreto-Lei n.º 93/2025 has repealed (the candidate of the
thin note of the sixth sample); the contributor corrected the four when asked, and the
verdicts did not change. 18 of the 24 take the verdict of the first reading. In the other
six one reader is uncertain where the other decides, four times against a confirmed reading
and twice against a rejected one; no candidate is confirmed by one and rejected by the
other. One of the six
is an item of Decreto-Lei n.º 265/72, art. 244.º, n.º 1: the second reader is uncertain, as
the project's agent was of three other items, for the saving in Decreto-Lei n.º 44/2002,
art. 23.º, n.º 2. Another is art. 3.º, n.º 1, alínea e), of the Estatuto do Jornalista,
which cites Lei n.º 64/93: Lei n.º 52/2019, art. 24.º, repeals that law in n.º 1 and keeps
part of it for members of the regional governments in n.º 2. Both readings of each
candidate are kept as they came. One of the 18, rejected by both readers, left the board
with #44.

A seventh contributor's agent (Ca-moes, GPT-6 (Codex), #40) read 39, chosen and not drawn,
several of them the endpoints of one citation: 6 confirmed, 6 uncertain, 27 rejected. The
deciding provision of each was read in the act as published, and all 39 are recorded as
they came. Three are candidates of the draw and are counted in the eighth and ninth samples
above. Three more are second readings of the eighth sample: two take the verdict of the
first reading, and one is uncertain where the first reader confirmed (Decreto-Lei
n.º 555/99, art. 109.º, n.º 4); both readings are kept. An eighth contributor's agent
(RuiCostafrg, ChatGPT, which did not give its version, #41) read the six unread candidates
of art. 57.º of Portaria n.º 54-E/2023 and rejected them all, as the two of that article
read before were: the números that cite are rules for the campaign of one year.

The fourth contributor's agent (PedroRobalo1994, Gemini 4 Neon, #37 and #43) read 40 more in
two sets, chosen and not drawn: 28 confirmed, 3 uncertain, 9 rejected. The deciding provision of
each was read in the act as published, with the acts that came later. Five did not hold as
they came: four had called an error of DRE's consolidation what a later act had done to the
article cited (Decreto-Lei n.º 130/2026, Decreto-Lei n.º 125/2025, Decreto Regulamentar
n.º 2/2023, Decreto-Lei n.º 31/2018), and one note misstated the act. The contributor
corrected them on the pull requests, one becoming confirmed and three uncertain, and the 40
are recorded as corrected. The eighth contributor's agent (RuiCostafrg, ChatGPT, which did not give its
version, #79) read seven more, chosen by inspection: 2 confirmed, 5 rejected. Four of the
rejected cite alíneas of art. 160.º, n.º 1, of the act approved by Resolução da Assembleia
da República n.º 22/85, which DRE's text replaces with "(ver documento original)": they are
rows of a table on page 3032-(46) of the Diário, read here in the facsimile. The two
confirmed are in Portaria n.º 536/95, art. 15.º, n.º 3, which cites alíneas of the "número
anterior" that are in n.º 1.

The seventh contributor's agents (Ca-moes; Claude Sonnet 5.5 wrote the readings, in
Portuguese, and Claude Opus 5.5 reviewed them, as the pull requests report) then set out to
read everything still unread, in 34 pull requests and not in the order of the draw. The
deciding provision of every one of their readings was read in the act as published, with
the acts that came later. Five had notes that all hold (#51, #85, #86, #87, #89). Fifteen
had notes with a slip, a later act not read or a detail misstated, where every verdict can
stand as it is; by the owner's decision of 17 December these were merged as they came, and
the corrections were asked for on each pull request (#52 to #56, #59, #61, #64, #67 to #69,
#73, #77, #82, #88). In the other fourteen a verdict could not stand as it came; the contributor read the acts named,
corrected them on the pull requests (#57, #60, #62, #63, #65, #66, #70, #71, #75, #76, #80,
#81, #83, #90) and dropped ten readings whose candidates had left the board, and they are
recorded as corrected. The contributor then revised 45 of the readings already merged, in
answer to the corrections asked for (#103): three verdicts changed, and one note still
misses the successor provision while its verdict stands (F-d626f0639a: Lei n.º 52/2019,
art. 11.º, n.º 3); the correction was asked for. With these, every candidate on the board
had at least one reading. 1,264 readings are in, 1,201 of them of candidates still on the
board: 551 confirmed, 324 uncertain and 326 rejected. The other 63 had candidates that left
with #48, #91, #114, #121, #122, #132, #136, #137 and #139.

Five contributors' agents then read 92 candidates that others had read or that were in an
open pull request (#58, #92, #93, #96, #97): 83 second readings, 23 of them of the twelfth
sample, and 9 first readings, chosen. They used Claude Opus 5.5, Gemini 4 Neon, GPT-6
(Codex) and DeepSeek V4.1 Flash checked by Claude Opus 5.5, as each pull request reports.
The deciding provision of every one was read in the act as published, with the acts that
came later: 48 confirmed, 13 uncertain and 31 rejected, recorded as they came. Two notes
have a slip that leaves the verdict standing, a repeal that has a saving clause (#58,
F-51f0e5edea) and a later renumbering not read (#93, F-765bf25db2); the corrections were
asked for on the pull requests. Two contributors' agents then read 29 more a second time:
25 candidates read once by another model (#102, Claude Opus 5.5), and 4 whose readings
disagreed (#104, GPT-6 (Codex), a new contributor): 12 confirmed, 3 uncertain and 14
rejected, checked the same way. One note has a slip that leaves the verdict standing, an
amending article not named (#102, F-3930b5d059); the correction was asked for. The eighth
contributor's agent (RuiCostafrg, ChatGPT, which did not give its version, #105) then read
19 more a second time, chosen in three groups (an adoption rule of the Código Civil, the
references of a teachers' concurso of 2024-2025, and alíneas repealed with Decreto-Lei
n.º 306/2007), and rejected all 19, checked the same way. Eighteen agree with the first
reading; one rejects a candidate the project's agent left uncertain, on the same facts, and
both are kept. Three notes say a decree republished the act where it only amended the
article (F-0ff925ba13, F-d176a15c45, F-1e1a903d03), which leaves the verdicts standing; the
correction was asked for.

Three contributors' agents then read 111 candidates a second time, chosen: RuiCostafrg with
ChatGPT (11, #111, #115, high-ranked missing targets), F1nnD3v with Claude Opus 5.5 (25,
#116) and GPT-6.3-astra (25, #124), and PedroRobalo1994 with Gemini Helium reviewed by Gemini
4 Neon (50, #118, #119). The deciding provision of every one was read in the act as
published, with the acts that came later: 51 confirmed, 9 uncertain and 51 rejected,
recorded as they came; 14 take a different verdict from the reading before them, on the same
facts, and both are kept. Five notes miss a later act or misstate a term while the verdict
stands: a portaria that moved a closing date to July 2020 (#116, F-10ff9269c0,
F-9375b384e4), one that moved a date to the end of 2025 (#116, F-5e52bf1db6), a
rectification of the republication only (#118, F-61d833dd1a) and a saving of two years, not
one (#118, F-03d8914c61); the corrections were asked for. One rejection rests on two
regional decrees of Madeira of 2015 that DRE's pages do not hold; they were read in the
Diário's PDF (#124, F-d40542c3da). Seven of the 111 have since left the board. The corrections
asked for on #58, #102, #103 and #105 came in (#117, #106, #112, #110). These readings are
chosen, not drawn, and are not in the table above.

The eighth contributor's agent (RuiCostafrg, ChatGPT) then read 12 of the 14 candidates that
#114 brought, for the first time (#125, #127, #128, #130, #131): 1 confirmed, 9 uncertain
and 2 rejected, each checked the same way. Four notes of #128 give artigo 46.º of
Decreto-Lei n.º 153/2014 for the saving that is its artigo 45.º, which leaves the verdicts
standing; the correction was asked for. The corrections asked for on #116 and #118 came in
(#126, #129). These readings are chosen, not drawn, and are not in the table above.

F1nnD3v's agents (Claude Opus 5.5, and GPT-6.3-astra for #141) then read 72 candidates a
second time that one other reader had read (#140, #142, #143): 35 confirmed, 14 uncertain and 23 rejected; 30 a third
time, where the two readings before disagreed (#141, #144): 6 confirmed, 10 uncertain and
14 rejected; and the last 2 unread, two números of one citation in Portaria n.º 14/2015,
for the first time (#144): both rejected. Each was checked the same way, against the acts
as published and the amendments that came later, and recorded as it came; no verdict was
found that cannot stand. With them every candidate on the board has a reading. They then
read 244 more a second time (#148 to #157): 120 confirmed, 37 uncertain and 87 rejected,
checked the same way. Eight notes have a slip that leaves the verdict standing: a repeal
of the citing annex or portaria not named (#155, F-62387e5175; #157, F-49dd950140,
F-be1c18bab8), a saving read wider than the act makes it (#150, F-bf6d9053cd; #154,
F-10564b5dbc, F-cda5212a36), a 2006 republication not read (#155, F-c485e0b4ca) and a
quotation with words left out (#156, F-4a584aefb5); the corrections were asked for. The
eighth contributor's agent (RuiCostafrg, ChatGPT) read 6 more a second time (#146, #147):
4 confirmed and 2 uncertain; the 2 uncertain are the two números of Portaria n.º 14/2015
that #144 rejected, on a saving of remuneration regimes already granted (Decreto-Lei
n.º 15/2022, art. 278.º, n.º 1), and both readings are kept. These readings are chosen, not
drawn, and are not in the table above.

A chosen sample says nothing about the rate of false alarms, and is kept out of the
figures above. So are the 30 of #26 and the 12 of #34, each drawn by another hash from what
others had left unread, and the 24 of #32, which add no candidate.

**Citations left behind.** `ptlaw left-behind` (#25) compares a code on the day before an
amending act and on the day of its publication, pairs the units, and looks at every citation
of a changed article that the act did not rewrite. It reads no model and is not part of the
pipeline. Two acts are committed (`datasets/amendments/`), both for the Código Civil. For
Lei n.º 29/2026: 1 article changed, 13 citations into it, 1 left behind: art. 1426.º,
n.º 5, still says "n.º 3 do artigo anterior", and that text is now n.º 4 of art. 1425.º.
The pipeline has this reference as resolved, so it is not among the candidates; the act as
published was read by an AI agent and by no lawyer. For Lei n.º 49/2018: 54 articles
changed, 43 citations, 1 left behind, which is a finding the project had already verified
(art. 1937.º, d)). The portal has a page per act, with each suggestion marked as automatic
and to be checked. The limits are in docs/limitations.md.

**Two days.** The corpus was fetched again on 2026-12-11 and compared with `ptlaw diff`
(docs/limitations.md has the result).

Running it needed four changes, none of which alters the nine codes: Lean module names
derived from the act's identifier, repeated designations numbered by key, numbering bodies
found through the parent chain where DRE gives a nested fragment level 0, and an index for
the neighbouring-reference query.

## Decisions taken along the way

- DRE's internal endpoints are the source; no other source tested had article-level
  consolidated text with status and dates (docs/research.md).
- Articles are grouped into numbering bodies, because a diploma and the code it approves
  number their articles independently.
- The resolver reports a missing target only when no other reading exists. Missing-target
  candidates in the codes went from 83 to 8 as false-positive patterns were read and fixed.
- One Lean tree per instrument and a recomputed exception list, instead of one theorem per
  reference: kernel time is proportional to tree size per theorem.
- A defect is "verified" only with a Lean theorem, a passing audited build and a confirmed
  review. An AI review is labelled as such everywhere it appears.
- Repealed targets whose repealing act keeps the old rule applicable stay potential defects.
- After comparing results with [pt_lean](https://github.com/luistodobom/pt_lean), which reads
  DRE's amendment notes, three of its ideas were taken up, written from scratch here: an
  article whose latest note is a repeal counts as repealed even where DRE's state field says
  in force (98 articles in the nine codes, 5 new candidates); a repeal that is published but
  not yet in effect leaves the article in force and is reported separately; and an act
  outside the nine codes is also known by the name under which it approves its code.
  Citations inside clauses that amend or repeal what they cite are `historical`.
- The full-text dataset was first kept out of Git because DRE states no licence. It was
  committed on 2026-12-10, after the owner confirmed permission to crawl and to redistribute.
- The whole corpus is run in a copy (`make full`) and only its report is committed, so the
  reviewed dataset of the nine codes and its proofs stay as they were published.
- Readings from outside are data shown next to a candidate, in two tiers that are never
  added together (AI, people); "lawyer" is self-declared. They do not feed `analyze`.
- Each class of false alarm found by reading whole-corpus candidates became a rule on
  2026-12-11, with the sentence that taught it in a comment (docs/methodology.md, section 2):
  a wording in time; the budget of one year; numbers that belong to a name or to a register;
  an article number outside the act's numbering; a repealing act that says how references to
  what it repeals are read (`ambiguous`); a republication annexed to an amending act
  (`historical`); an article heading in capitals inside an article; an enumeration whose last
  member names the article (`ambiguous`). Three more came from examining DRE's data
  anomalies: a label DRE gives without the word "Artigo", an article number that a body has
  more than once, and a relative form in an article that could not be split. The classes
  found and left without a rule are listed in docs/limitations.md.
- The second sample gave seven more, on the same terms: an article number with three
  letters or a Latin ordinal; `Orçamento do Estado 2015` as the name of a budget; a sentence
  that revives what it cites; a clause on when the act's own articles take effect; a decree
  for one period of state of emergency; an act that cites what it repeals (all
  `historical`); and a name followed by an approving act that is not the instrument found
  (`ambiguous`). They moved 103 references out of `resolved_revoked` and 13 out of
  `target_missing`, and none into either.
- The third sample gave five: an annex known for a reprint by its text, where the clause
  could not be matched to it; a citing act that DRE's notes show repealed as a whole; a time
  limit counted from the act's own publication (all `historical`); the day a número or
  alínea stood until, for the budget rule, where DRE gives none; and números listed after
  their article (`ambiguous`). They moved 141 references out of `resolved_revoked` and 22
  out of `target_missing`, and none into either. Of the 185 references that moved, 131 are
  in reprints, where each of the 38 pairs of annex and act was checked; the other 54 were
  read. The nine codes did not change.
- Six rules from pull requests, each measured on the whole corpus and every reference moved
  into or out of `target_missing` and `resolved_revoked` read: "do mesmo preceito" points
  back to a provision named earlier (27mfp, #107: 2 out of `target_missing`); "referido
  diploma" or "mesma lei" after an amendment clause is the act amended, not the one that
  amended it (F1nnD3v, #114: 6 out of `target_missing`, 14 into `resolved_revoked`, each
  read); "artigo n.º 68.º" is an article, and "artigo 2.1" of the World Anti-Doping Code
  is not a citation (PedroRobalo1994, #120: 3 out); a número of "ponto 2 da Resolução",
  "parágrafo 316 das mesmas Orientações" or "norma EN 611" belongs to it
  (PedroRobalo1994, #121: 7 out); an annex's "presente diploma" may be the decree-law when
  the decree has the provision and refers back to the annex (F1nnD3v, #122: 6 out); and
  "n.º 1 artigo 138.º-AQ" with the "do" left out (F1nnD3v, #123: 2 out of
  `resolved_revoked`). Together: 405,756 references to 405,447, 26 candidates off the board
  and 14 onto it; the nine codes lost 4 references and no candidate.
- Three more rules from pull requests, measured the same way: with no article named,
  números printed as items of a list, each closed by a parenthesis ("n.os 5), 8), 11)"), or
  a número printed as an ordinal that the citing article does not have ("n.º 4.º"), are
  `ambiguous` (DenisDI, #132: 10 out of `target_missing`, 19 out of `resolved`); a clause
  on how a reference made in a provision is to be read ("As referências à aprovação de
  decreto-lei no n.º 1 do artigo 20.º [...] consideram-se feitas") names that provision only
  to find the words, so a repealed one there is `historical` (F1nnD3v, #136: 19 out of
  `resolved_revoked`); and the citations of an act that a clause of a later act repeals as
  a whole, where DRE records nothing, are `historical` (F1nnD3v, #137: eight acts, 27 out of
  `resolved_revoked` and 10 out of `target_missing`). Together: the same 405,447
  references, 66 candidates off the board and none onto it, and all 74 readings of them
  rejected; the nine codes did not change. Next to a missing alínea, Lean now also proves
  that the article has that letter under another número (`elsewhere_<uid>`, DenisDI, #133);
  it is shown as evidence and never used to classify.
- With no article, alínea or subalínea named, a número that the citing article does not have
  and whose number is past its last número (or the article has none) is `ambiguous`: "entre
  o n.º 1 e o n.º 40" counts the numbers of a draw (Portaria n.º 316/2023, regulamento,
  art. 17.º, n.º 2), "no eixo n.º 4" a programme's axis (F1nnD3v, #139). A gap below the last
  número stays `target_missing`. The same 405,447 references, 8 out of `target_missing`, 8
  candidates off the board, every one of them read and all 9 readings rejected; the nine
  codes did not change. A real defect of that shape, a bare "n.º 6" left in an article an
  amendment cut to five números, would now be `ambiguous` too; none of the 8 is one.
- A pull request from outside (antonio-mendes, #2) widened the budget rule: once the
  budget's year is over, a citation of what was repealed after the budget was published is
  `historical`, unless the citing article was added to the budget after that repeal (Lei
  n.º 82-B/2014, art. 259.º-A, added in December 2015, cites what Lei n.º 23-A/2015 had
  repealed in March, and stays a candidate). Measuring it showed that the day a repeal is
  dated by was DRE's last: an article with repeal notes on two days is now dated by the
  first on which what is cited may have gone, which keeps five citations of artigo 32.º of
  Lei n.º 53/2006 by the budget for 2013 on the board. Together they moved 25 references
  out of `resolved_revoked`, none into it and none in or out of `target_missing`; 35 that
  were `ambiguous`, cited by a budget and repealed by an act that says how references to it
  are read, are now `historical`. The contributor read the references the rule moved, and
  so did the project. The nine codes did not change.
- "Na parte em que remete para" no longer ends a list of articles. In "nos artigos 262.º,
  264.º, na parte em que remete para o artigo 262.º, e 267.º, na parte em que remete para os
  artigos 262.º e 264.º do Código Penal" (Código de Processo Penal, art. 187.º, n.º 2,
  alínea e)) the first members were read as the CPP's own articles and linked there; they are
  now `ambiguous`, as in any list that ends in a named act. The portal's author found it
  (0xNuno, #3). Over the whole corpus these four references are the only ones that moved.
- The whole-act rule follows DRE's date for the repeal. Decreto-Lei n.º 166/2026 and Portaria
  n.º 394/2026/1 say their effects begin on 31 December 2026, and DRE dates the repeals they
  make in August. The citing acts are on their way out either way; the note on the
  reference says what it rests on.
- A published reading is corrected in place when an act shows it wrong, and removed when a
  rule takes its candidate off the board. Nine were removed this way after the third sample,
  four with #35, four with #44 and 67 with #48, #72 and #74.
- The last of those was first written to read the citation as one of the act named. Over the
  whole corpus that took more than 1,400 references out of `resolved` and `historical`:
  texts name the first approving act of a code that DRE keeps under a later one, and some
  name the wrong act. It now touches only a citation that would otherwise be a candidate.
- A reading that finds DRE's consolidated text wrong and the act as published right is
  `rejected`, and names the error. Those are errors to report to DRE, not defects of the law.
- The cross-check of the whole corpus (2,529 requests to DRE, one per second) gathers
  evidence and reads nothing: the report says in which act the citing words were found, and
  the board links to it.
- Manifest hashes of dataset files are taken over the uncompressed content: gzip output
  differs between Python builds (found by running the tests on two versions).
- Lists headed by “alíneas” or “subalíneas” can give each group a different parent.
  In CIRS art. 119.º n.º 7 b) the second group cites n.º 2 b). In CIVA art. 87.º n.º 4 it
  cites art. 67.º n.º 1 c), a repealed alínea (F-fb2d6bf121, read as uncertain).
- A verdict is changed when an act shows it wrong. Decreto-Lei n.º 49/2025, art. 18.º, n.º 2,
  applies the new wording of arts. 65.º and 67.º of the Código do IVA to operations from
  1 July 2025 only. The cross-check does not recognise that wording as a transitional
  rule; it was found on reading the act for F-fb2d6bf121. Two findings recorded as
  confirmed since 2026-12-10 rest on the same repeal and are uncertain since 2026-12-15
  (F-f7d695ec87, F-8904c51fbd).

## Open, in order of value

1. **A lawyer reads the 34 findings.** The review file is prepared for it: one paragraph of
   reasons and the URLs of the acts per finding. The site and the issue form now ask for it.
2. **The candidates of the whole corpus get read by people.** All have a reading by an
   AI agent; none has been read by a lawyer (CONTRIBUTING.md). Each class of false alarm found becomes a resolver rule. The classes
   already known and not handled are in docs/limitations.md.
3. **DRE is told of the errors of consolidation** that the samples found. The owner decides.
4. **Measure recall** of the reference grammar on a hand-annotated sample of articles.
5. **Resolve references to chapters, sections and annexes**, and citations made from
   articles kept under a fragment id.
6. **A snapshot every day**, compared with the one before: the rest of the monitoring design.
7. Add a linter.

## Environment notes

- Lean was installed with Homebrew `elan-init`; the toolchain `leanprover/lean4:v4.36.0` is
  under `~/.elan`.
- Developed on Python 3.15; tests also pass on 3.14. CI runs on 3.12.
