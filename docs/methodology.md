# Methodology

How a sentence in a code becomes a finding, and what stands behind each claim.

## 1. From text to references

DRE's consolidated text has no links from a citation to the provision it cites. References
are found by a grammar written for Portuguese legislative drafting
(`ptlaw/parsers/references.py`). No statistical or language model is involved at any step.

The grammar reads:

- ascending chains: `alínea b) do n.º 3 do artigo 15.º do Código do Trabalho`;
- descending chains: `artigo 116.º, n.os 1 e 2`;
- lists and ranges at every level: `artigos 240.º a 242.º`, `alíneas a) a j), p) e q)`;
- lists across instruments. In `artigos 130.º do Código do IRC e 129.º do Código do IRS`
  (CIVA, art. 78.º, n.º 16), the second citation starts at `129.º`. Each group names
  its own instrument and keeps its own números and alíneas.
- relative forms: `número anterior`, `artigo seguinte`, `presente artigo`, `mesmo diploma`,
  also `precedente`, `antecedente`, `subsequente`;
- instruments: the nine codes by their names and acronyms, numbered acts
  (`Lei n.º 34/2009, de 14 de julho`), EU acts, named instruments, and the anaphors
  `o Código`, `o referido diploma`;
- shared heads: in `alínea e) do n.º 2 e do n.º 3 do artigo 1097.º` the first chain takes
  its article from the second.
- A plural label can introduce groups with different parents. In `alíneas a) do n.º 2 do
  artigo 65.º e c) do n.º 1 do artigo 67.º`, the second citation starts at `c)`. In
  `subalíneas ii) da alínea a) e v) e vi) da alínea c)`, both `v)` and `vi)` belong to
  `c)`. A new group needs a comma, `e` or `ou` and an explicit parent of its own.
- An alínea does not contain alíneas. In `alínea i) da alínea a) do artigo 54.º` and
  `alíneas i) das alíneas a) e b)`, the first label, when it is a roman numeral, is read as
  a subalínea of the second (Portaria n.º 196/98, art. 55.º).
- A `do` left out. In `referidos no n.º 1 artigo 138.º-AQ` (RGICSF, art. 145.º-X, n.º 16) the
  número belongs to the article that follows.

It records the exact words and their offsets in the article, and what the text leaves
unsaid. It never looks at the corpus.

The tests in `tests/test_numbered_articles.py` start with the source. For CIRC 75.º-A
they compare the full ordered list of citations with the saved references, including
the citing paragraph, repeated text, targets and the open set `números anteriores`.
A separate scan of the nine codes looks for `artigo` or `artigos` followed by a printed
ordinal such as `67.º`, an optional suffix and a possible range. It checks each number's
value and character positions inside the parsed citation. This check can find a missing
number even when every reference that reached Lean is valid.

## 2. Resolution

`ptlaw/analysis/pipeline.py` decides what each citation points at. Its rule is that a
target is reported missing only when the text leaves no other reading. Each reference ends
in one status:

| Status | Meaning |
|---|---|
| `resolved` | the named provision exists and is in force |
| `resolved_revoked`, `resolved_suspended` | it exists and is marked repealed or suspended |
| `target_missing` | the instrument is in the corpus, the provision is not in it |
| `ambiguous` | the text does not determine the target, or the act that repealed the target says how references to it are to be read |
| `not_ingested` | a numbered national act that is not in the corpus |
| `external_named` | an instrument cited by a name that is not in the corpus |
| `eu` | a European Union act |
| `historical` | the citing article is itself repealed, an approving law speaks of the code as it then stood, the clause amends or repeals what it cites, it cites a wording in time, the budget of one year or a decree for one period of emergency cites what was in force then, the sentence revives what it cites or belongs to the act that repeals it, the sentence sets a time limit counted from the act's own publication, DRE's notes show the citing act repealed as a whole, or the citing text is a republication annexed to an amending act |
| `unsupported` | a pattern recognised and deliberately not resolved |
| `unverifiable_structure` | the target article could not be split reliably, or its number falls in a gap of DRE's data for that act |
| `parser_error` | the resolver failed on the article (none in the current run) |

Rules that keep false positives out, each found by reading real cases:

- **Not ingested is not broken.** Only references into one of the ingested instruments can
  be `target_missing` or `resolved_revoked`. A test enforces this.
- **Keep the whole act number.** In `Decreto-Lei n.º 519-F2/79`, the number is `519-F2`.
  An explicit series (`Portaria n.º 328/2024/1`) or region (`4/2007/M`) must match both
  for resolution and for catalogue suggestions. If the series is omitted and both series
  match, the reference is `ambiguous`.
- **Any other plausible reading means `ambiguous`**: an article number that may belong to
  an instrument named later in the sentence, an alínea that may belong to a provision cited
  just before, an enumeration that ends in an instrument, a possessive (`na sua alínea b)`),
  a member of an enumeration that names no article while a later member does (`requisitos
  estabelecidos na alínea a), na subalínea i) da alínea b) e na alínea c) do n.º 4 do artigo
  anterior`, Portaria n.º 64/2009, art. 5.º: the first alínea is of that n.º 4 too).
- **A shared head lowers confidence**, unless the target is missing under both readings.
- **A repeated number identifies the article, but can leave the act unclear.**
  CIRC 75.º-A, n.º 2, cites artigo 67.º, then artigo 74.º, then
  `n.os 2 e 3 do referido artigo 67.º`. The two números belong to artigo 67.º.
  When the act is implicit, the resolver looks for one independently resolved citation
  with that number in the sentence or an enclosing introduction. Competing acts or
  uncertain ownership leave the citation ambiguous. A number after `deste artigo` must
  agree with the citing article.
- **A local article cannot anchor a citation in a different instrument or numbering body.**
  In Decreto-Lei n.º 157/2019, art. 10.º, “n.º 3 da Resolução do Conselho de Ministros
  n.º 13-A/2013” stays ambiguous even though art. 10.º has a n.º 3. An article explicitly
  shared by several números still anchors the whole list.
- **An annex with its own articles may cite the decree-law.** In Decreto-Lei n.º 240/2004,
  anexo I, art. 2.º, `n.º 4 do artigo 5.º do presente diploma` is in the decree: art. 5.º of
  the annex has no números. The decree is tried only when the annex lacks the provision, and
  it must have the whole citation in force. `Presente diploma` may also mean the annex, so the
  decree's article must refer back to that annex; if it does not, the reference is
  `ambiguous`. An article that DRE identifies without a label (Decreto-Lei n.º 61/2013,
  art. 6.º-D) gives `unverifiable_structure`.
- **Quoted text is not the law speaking.** Citations inside «…» (amending text quoted by an
  approving law) are `unsupported`. So is what follows an article heading printed inside an
  article, which is the new wording of another act given without quotation marks (`Artigo
  10.º`; `ARTIGO 10.º` in older acts).
- **Open sets are not enumerated.** `artigos 481.º e seguintes` counts as a reference to the
  first article only; plural relative forms (`números anteriores`) are `unsupported`.
- **Approving decrees speak of the past.** Their unqualified article numbers are
  `ambiguous`; their named references to the code are low confidence, and `historical`
  when the provision has since been repealed.
- **A clause that changes what it cites is not a reference to today's text.** `São revogados
  os artigos 14.º a 18.º-A ... do Decreto Legislativo Regional n.º 5/2003/A`, `Os artigos
  162.º ... e 173.º do Decreto-Lei n.º 314/78 ... passam a ter a seguinte redacção`, and
  anything under a heading such as `Norma revogatória` or `Alteração ao ...`: a repealed or
  missing target there is `historical`. `na sua redação atual` does not make a clause amending.
- **Names outside the nine codes come from the acts themselves.** An instrument is known by
  DRE's designation and by the name under which its own summary or first articles approve
  it (`Aprova o Código de Procedimento e de Processo Tributário`), never from a sentence
  that speaks of another act (`... que aprova o Código ...`). Such a name means what the act
  annexes, not the decree's own articles. Names are compared without the letters the 1990
  spelling agreement dropped (`Infracções`, `Infrações`). A name carried by two instruments
  means the one that still has articles in force; if both or neither do, it is `ambiguous`.
- **A wording in time is not today's text.** `artigo 35.º da Lei n.º 6/2006, de 27 de
  fevereiro, na redação que lhe foi conferida pela Lei n.º 31/2012`, a provision the sentence
  itself calls repealed (`o revogado artigo 5.º`), a clause on how references are to be read
  (`Todas as referências e remissões ... para o n.º 5 do artigo 219.º do Código de Processo
  Civil consideram-se feitas para o n.º 14 do artigo 246.º`), and a citation of another act
  under a heading such as `Entrada em vigor`, `Produção de efeitos` or `Norma transitória`:
  a repealed or missing target there is `historical`. Within the same act only the clauses on entry into
  force count; a transitional article that cites a repealed provision of its own act stays
  a candidate. A clause on how a reference made in the provision it cites is to be read
  names that provision to find the words it replaces: `As referências à aprovação de
  decreto-lei no n.º 1 do artigo 20.º, [...] e no artigo 148.º consideram-se feitas ao
  decreto-lei referido no número anterior` (Lei n.º 52/2008, art. 184.º, n.º 2). Where the
  citation follows `no` or `nos`, before the verb, a repealed target is `historical`; a
  missing one stays a candidate, since the clause may have the wrong number.
- **The budget of one year speaks of that year.** In `Orçamento do Estado para 2011`, in the
  budgets of the autonomous regions and in the acts that carry them out, a citation of
  another act's provision that stayed in force past the end of that year is `historical`:
  `suspendendo-se, durante o período referido no n.º 1, o disposto no n.º 9 do artigo 55.º da
  Lei n.º 12-A/2008, de 27 de Fevereiro` (Lei n.º 55-A/2010, art. 26.º; the provision was
  repealed in 2014). Once the year is over, so is a citation of a provision repealed after
  the budget was published: `Artigo 33.º do Decreto-Lei n.º 38/2013` (Lei n.º 2/2020,
  art. 299.º, published on 31 March 2020), which Decreto-Lei n.º 12/2020 repealed a week
  later. A provision already repealed when the budget was published or when a later-added
  article took effect, a missing one, and any citation in a budget whose year has not ended
  stay candidates. The same holds for a decree that regulates one declaration or renewal of a
  state of emergency (`Regulamenta o estado de emergência decretado pelo Presidente da
  República`), which lasts as long as that period, at most fifteen days (Lei n.º 44/86,
  art. 5.º, n.º 1): what it cites and was repealed more than thirty days after the decree
  is `historical`. DRE gives a número or an alínea no date of repeal. Where the article has
  one, that is the day; where it has none, the unit stood at least until the first act that
  changed the article took effect: n.º 2 of artigo 34.º of Lei n.º 73/2013, cited by the
  budgets of 2015 to 2018, has one note, of Lei n.º 51/2018, in force from 2019. DRE's day
  is that of the last repeal. An article it notes as repealed on two days was repealed
  twice, or in parts, and the day is then the first on which what is cited may have gone:
  the first repeal note for a part of the article; for the article itself, the first of the
  repeal notes that nothing follows but other repeals. Artigo 32.º of Lei n.º 53/2006 was
  repealed by Lei n.º 64-B/2011 from 2012 and again, with the whole law, by Lei
  n.º 80/2013; the budget for 2013 (Lei n.º 66-B/2012, art. 34.º) cites it after the first
  and stays a candidate.
- **A time limit counted from the act itself orders something once.** `As portarias referidas
  no artigo 16.º, no n.º 4 do artigo 47.º [...] são publicadas no prazo de 60 dias após a
  publicação da presente lei` (Lei n.º 52/2008, art. 184.º, n.º 3; Lei n.º 62/2013 repealed
  those articles five years later). Where the sentence has such a limit, counted from the
  publication or entry into force of `a presente lei` or `o presente decreto-lei`, and what
  it cites was repealed more than the limit and a year after the citing act was published,
  the reference is `historical`. A limit counted from another act (`a partir da data da
  publicação da portaria referida no número anterior`, Decreto-Lei n.º 111/91, art. 5.º), a
  fixed day (`Até 30 de maio de 2021 é publicado`) and a missing target are not covered.
- **DRE's notes may show the whole citing act repealed.** `É revogada a Portaria n.º 207/2017,
  de 11 de julho` (Portaria n.º 281/2026/1, art. 16.º), and DRE marks every article of that
  portaria repealed but one, on which it records the same repeal in a note. Where every
  article that DRE shows in force carries, as its newest note, a repeal by one and the same
  act, with effect by the day of the snapshot, a repealed or missing target cited from the
  act is `historical`. An act of which only some articles were repealed (Decreto-Lei
  n.º 91/2009) and an act repealed with no note on the article left (Decreto-Lei n.º 306/2007,
  art. 31.º) are not covered.
- **A sentence may know that what it cites is repealed.** It revives it: `são repristinados,
  durante o ano de 2014, o n.º 2 do artigo 65.º da Lei n.º 16/2001` (Lei n.º 83-C/2013,
  art. 225.º). It says when the act's own articles begin to apply: `O disposto nos artigos
  3.º a 11.º entra em vigor 60 dias após a data de publicação do presente diploma`
  (Decreto-Lei n.º 312/90, art. 14.º). Or it belongs to the very act that repeals what it
  cites, as a rule of transition or a statement of what the act does: `mantêm-se as previstas
  nos artigos 18.º e 20.º do Decreto-Lei n.º 73/2013` (Decreto-Lei n.º 45/2019, art. 38.º,
  whose art. 41.º repeals that decree). Or it cites a list of números only for as long as
  another provision keeps them in force: `nos n.os 4 a 8 do artigo 5.º do Decreto-Lei
  n.º 10-A/2020, de 13 de março, enquanto estes vigorarem por força do n.º 3 do artigo 3.º do
  Decreto-Lei n.º 15/2024` (Decreto-Lei n.º 54/2024, art. 27.º, n.º 2). All four are
  `historical`. The third is known from DRE's note on the repealed article, which names the
  repealing act.
- **A name may be followed by the act that approved the thing named.** `artigo 27.º da Lei
  Orgânica de Bases da Organização das Forças Armadas (LOBOFA), aprovada pela Lei Orgânica
  n.º 2/2021` (Decreto-Lei n.º 187/2014, art. 2.º): the name is also that of the law of 2009,
  which the one of 2021 repealed. When the act so named is not the instrument the name was
  matched to, a repealed or missing target is `ambiguous`. A citation that resolves is left
  as it is: texts name the first approving act of a code that DRE keeps under a later one
  (`Código Penal, aprovado pelo Decreto-Lei n.º 400/82`), and some name the wrong act.
- **Keep the whole suffix.** In `artigos 118.º-CC a 118.º-HH` (Portaria n.º 268/2025/1),
  `CC` is part of the article label. The parser also keeps `6.º-ter` in the Paris
  Convention and both ends of `230.º-EEEE a 230.º-IIII` (Portaria n.º 86/2026/1).
  Some four-letter labels have only a fragment id in the snapshot. Their presence
  prevents a missing-target claim even where no indexed target can be assigned.
- **Keep EU links within their own tags.** A damaged opening tag in Decreto-Lei
  n.º 152/2009, art. 4.º, used to swallow citations up to a later link. The parser
  recognises the damaged EUR-Lex format only with a delimited number. The quotation
  retains the exact source characters. `90/435/CEE` in CIRC 53.º keeps all three letters.
  The portal uses the same number and tag patterns to preserve the printed label in
  the article, search text and previews, including `2011/96/CE` in CIRC 95.º.
- **The repealing act may say what becomes of references.** `Todas as referências aos
  diplomas ora revogados entendem-se feitas para as correspondentes normas da presente lei`
  (Lei n.º 35/2014, art. 42.º, n.º 3); `As remissões legais e regulamentares para os diplomas
  identificados no artigo seguinte consideram-se feitas para o presente decreto-lei`
  (Decreto-Lei n.º 102-D/2020, art. 16.º). A citation of an article that DRE records as
  repealed by an act with such a clause is `ambiguous`: which provision takes its place, and
  whether one does, the clause leaves to the reader. The note names the clause. A clause may
  also name the act by its number: `As remissões constantes de disposições legais,
  regulamentares ou administrativas para o Decreto-Lei n.º 94-B/98, de 17 de abril,
  consideram-se feitas para as correspondentes normas do RJASR` (Lei n.º 147/2015,
  art. 33.º). It counts for the act it names, as a whole, and only for articles that this
  same act repealed. If another act had repealed the article before, the clause does not
  reach it and the citation stays as it is (Decreto-Lei n.º 94-B/98, art. 178.º, repealed by
  Decreto-Lei n.º 72/2008). An act named as the amendment of another (`alterado pela Lei
  n.º 21/2008`) is not redirected, and neither is a clause on references to an article, to a
  term of the old act, to some cases only, or that reads them as references to what the act
  changes in another one (`as correspondentes disposições legais decorrentes das alterações
  introduzidas pelo presente decreto-lei`). The resolver leaves clauses that describe
  a regime through its approving act to the cross-check below. Without a repeal note
  it cannot connect a cited article to a repealing act.
- **A republication is the other act at that date.** `É republicado, em anexo ao presente
  decreto-lei, ..., o Decreto-Lei n.º 555/99, de 16 de dezembro, com a redação atual`
  (Decreto-Lei n.º 136/2014, art. 10.º). Where an act has one such clause and one annex, the
  clause names an act that is in the corpus, and the annex has that act's articles, a
  repealed or missing target cited from the annex is `historical`: today's text is in the act
  itself, where the same citation is judged. Where there are several annexes or clauses, or
  the clause names the act before the verb (`O Decreto-Lei n.º 168/97, de 4 de Julho, [...] é
  republicado em anexo`, Decreto-Lei n.º 57/2002, art. 5.º), the text decides: an annex is
  the reprint of an act numbered in a sentence that says what is republished when nine in
  ten of its articles have their number in that act, at least three and two in five begin
  with the same words there, no other act so named comes to half of that, and the act has a
  wording as late as the annex's or no article in force. An annex that the act adds to
  another and reprints with it counts too (anexo II of Decreto-Lei n.º 64/2016, added to
  Decreto-Lei n.º 61/2013 and printed again in anexo III). The last condition leaves out an
  act that an earlier reprint named: Lei n.º 72/2013 reprints the Código da Estrada and names
  Decreto-Lei n.º 44/2005, and it is under the law of 2013 that DRE keeps the code.
- **The owner may come after the citation.** `n.º 5 do artigo 3.º da Orgânica da AIMA, I. P.`,
  `artigo 53.º, n.º 1, da Lei Postal`, `e no artigo 386.º, ambos do CCP`: the provision
  belongs to what is named after it. If that is not a recognised instrument the reference is `external_named`.
- **Numbers that are not provisions are not citations.** Entries of a register (`descrito
  sob o n.º 43 do livro modelo n.º 26`, `inscrito na matriz predial urbana sob o artigo 6475
  da freguesia da Sé`), roads (`a sul com a estrada nacional n.º 119`), patterns and figures
  (`O boné de pala do padrão n.º 2`, `conforme figura n.º 178`), things with a name (`O
  Regimento de Infantaria n.º 14`, `na Base Aérea n.º 4`, `do Regulamento UNECE n.º 48`),
  addresses (`sito na Rua da Junqueira, n.os 20 a 40`), issues of a journal (`publicado no
  Boletim do Trabalho e Emprego, n.º 22`, and any number followed by the date of its issue:
  `(BTE), n.º 24, de 29 de junho de 2019`), and the alíneas of a numbered technical norm (`nos
  termos das normas JAR-OPS 1.340, alínea d), e 3.340, alíneas b) e d)`). A número that the
  sentence gives to the act, not to the article, is `ambiguous`: `o despacho a que se refere
  o n.º 2 da presente portaria`.
- **In a list of articles each followed by its números, a número belongs to the article
  before it.** `nos artigos 10.º, 12.º, n.º 2, 14.º, n.º 1, 20.º, 21.º, 22.º, 24.º, 25.º,
  n.os 4, 6 e 8, 33.º, n.º 2, e 36.º, n.º 2` (Decreto-Lei n.º 106/98, art. 32.º): the grammar
  gives `n.os 4, 6 e 8` to artigo 33.º, which has two números; they are of artigo 25.º. A
  missing número that stands between two articles of such a list, with commas on both
  sides, is `ambiguous`.
- **An article number outside the act's numbering is not a missing article.** Past the last
  article of an act that the sentence does not name, the number belongs to something else:
  `ambiguous`. Inside a gap of DRE's data for the act: `unverifiable_structure`. A sentence
  that names the act and an article past its end stays `target_missing`.
- **A repealed parent explains a missing child.** `alínea a) do n.º 2` where n.º 2 is
  repealed is a reference to a repealed provision, not to a missing one.
- **Unreliable structure is not evidence.** If the structure parser saw an irregularity in
  the target article, a missing unit there is `unverifiable_structure`. So is a relative form
  that falls outside every número found in such an article (`- 1 - A dotação ... sem prejuízo
  do disposto no número seguinte`, Decreto-Lei n.º 373/84, art. 12.º), and a citation of an
  article that DRE's data holds under a label without the word (` 18.º-A`, in Lei n.º 45/2011).
- **An article number that a body has twice is not one article.** Portaria n.º 996/98 annexes
  seven tables of fees, each numbered from artigo 1.º; Lei n.º 101/2015 has an `Artigo 2.º` in
  the decree it republishes and another in the statute annexed to that decree. A citation of
  such a number from another article is `ambiguous`.

## 3. Classification

`ptlaw/analysis/findings.py` turns statuses into the categories of the brief.

| Classification | From |
|---|---|
| verified structural defect | `target_missing`, `resolved_revoked` or `resolved_suspended`, when all four conditions below hold |
| potential defect requiring legal review | the same statuses, when any condition fails |
| valid historical reference | `historical` |
| ambiguous reference | `ambiguous` |
| external reference | `eu`, `external_named` |
| missing source data | `not_ingested`, `unverifiable_structure`, and data anomalies |
| unsupported reference pattern | `unsupported` |
| parser error | `parser_error` |
| rejected after review | a defect candidate that the review found wrong; it stays visible |

A finding is a **verified structural defect** only if:

1. the resolver's confidence is high;
2. the citation writes the target out, or cites nothing else (a provision in the middle of
   a range such as `alíneas a) a d)` is only implied);
3. a Lean theorem states the fact, and the Lean build that contains it passed the check
   (`build/lean_check.json` carries the hash of the manifest it checked; a stale result
   does not count);
4. a review with verdict `confirmed` is on file.

"Structural defect" means: a provision in force cites something that does not exist, or
that is repealed, in the same snapshot. It says nothing about the legal effect. Courts and
lawyers routinely read past such slips.

Candidates are ranked: verified before potential; missing targets before repealed ones;
high confidence before lower; single citations before list members.

Other analyses in the report:

- **Data anomalies**: identifier formats that differ from the label, articles marked in
  force whose text is "(Revogado.)", entry into force earlier than the wording's own date,
  wordings not yet in force on the snapshot date, irregular numbering, a malformed ELI.
- **Circular references**: strongly connected components of the article graph. Reported as
  measurements; mutual citation is ordinary drafting.
- **References affected by amendments**: resolved references whose target article has a
  newer wording than the citing article (1,560 in the current run). A review queue, not a
  list of defects.

## 4. Cross-check against the acts as published

The consolidated text has no legal value; the Diário da República as published does. For
every defect candidate, `python -m ptlaw crosscheck` fetches the acts that wrote the citing
article and the target article (from DRE's amendment notes) and records in
`build/crosscheck.json`:

- the latest act that prints the citing sentence: the citation, with up to 90 characters
  before it and 60 after, must appear inside the citing article as that act prints it;
- how every later act prints the citing número (`[...]`, `...`, `(Anterior n.º 2.)`): a
  later act printing other words would contradict the consolidated text;
- the target article as the amending acts print it, any line that shows the target as
  `(Revogado.)`, and any repeal clause that names the article;
- lines of the repealing act that may keep the repealed rule alive (transitional clauses),
  and certain clauses on references to a regime named through its approving act.

The report links the single DRE repeal note for a revoked article even without a
cross-check. For example, article 3 of Decreto Legislativo Regional n.º 15/2021/M
repealed Decreto Legislativo Regional n.º 13/2010/M. The consolidated snapshot lacks
the 2021 act. Its published annex, article 61, directs references to the SERAM regime
to equivalent provisions. The cross-check quotes that clause under `possible_redirects`
when the approving act's type, number, year and regional or series suffix match.
The amendment named after it is a different act.

The search covers the first regime in the two forms seen there and in Decreto-Lei
n.º 91/2018, article 2(1). It uses the cited instrument's principal numbering body.
In Decreto-Lei n.º 317/2009 the regime is in the annex, and the approving decree
has articles of its own with the same repeal note. The reader decides whether the
clause applies and whether an equivalent provision exists. No verdict, resolution
or Lean theorem depends on this evidence.

A reviewer then reads that evidence and records a verdict in `datasets/reviews/<as-of>.json`:

| Verdict | Meaning |
|---|---|
| `confirmed` | the citation is printed in an official act, no later printing changes it, the target is missing or repealed in the official text, and no transitional rule keeps it alive |
| `uncertain` | the structural fact holds, but the repealing act keeps the repealed rule applicable to some cases, or does not name the provision it is taken to repeal, so the reference may still be doing its job |
| `rejected` | the finding is wrong: the sentence was misread, it cites the provision on purpose, or the consolidated text is wrong where the act as published is right |

For snapshot 2026-12-10 an AI agent reviewed the 34 candidates. It confirmed 22,
marked 12 uncertain and rejected none. The cross-check found the citing words for all
34 in acts as published. Each verdict in
`scripts/make_reviews.py` has a paragraph of reasons.

For the whole corpus the same evidence was gathered for every candidate (2,529 requests to
DRE at one per second). The report names, for each candidate, the act in which its words
were found: 2,054 of the 2,410 on the board. AI agents have read it for every candidate, thirteen
samples of 952 candidates in all among them, and their readings are in `datasets/reviews/contributed/`
(PROGRESS.md has the result). Those readings are shown on the board and are not an input to `analyze`.

Two patterns were removed during the review because reading them showed they were not
defects: an approving law listing the articles it repeals (now `historical`), and a
possessive reference (`na sua alínea d)`, now `ambiguous`).

A sample of resolved references was also read: the 40 with the smallest
`sha256("sample-1|" + uid)`, source sentence against target text. All 40 point at the
provision the sentence means; one is coarser than what is written (an article where the
text names one of its alíneas).

## 5. Lean

### What is encoded

For each instrument, Lean stores every article, número, alínea, subalínea and item as a
`Node` (key, status, date of the wording) in a binary search tree ordered by a number
computed from the key. It also stores the citing provisions and pairs of reference id
and target key. A relative citation without a target key can use a separate proof
about its source.

The nine codes have 27,205 encoded provisions. The 1,262 structural containers are left
out because the resolver does not resolve references to chapters or sections.
`Artigo único` is article 0. Four-letter alíneas such as `llll)` and `viii)` fit in
the alínea field. The latter is distinct from subalínea `viii)`. The manifest counts
designations that cannot be encoded in `provisions_not_encodable`.

### What is proved, per instrument

| Theorem | Statement |
|---|---|
| `tree_wf` | the tree is a search tree with all keys in range |
| `keys_unique` | no two provisions have the same key |
| `parents_exist` | every número, alínea and subalínea has its parent in the tree |
| `sources_exist` | every provision that contains a citation exists |
| `exceptions_eq` | the list of references that do not land on a provision in force, **recomputed by Lean from the data**, equals the list the pipeline claims |
| `refs_resolve` | every reference not on that list points at a provision that exists and is in force |
| `no_previous_numero_<uid>` | the citing provision exists inside a número and the article has no earlier positive número |
| `no_next_numero_<uid>` | the source is inside a número and no higher número occurs in the same article |
| `no_previous_alinea_<uid>` | the source is inside an alínea and no earlier alínea occurs under the same parent |
| `no_previous_article_<uid>` | the citing article has no suffix and no lower article number occurs in its numbering body |
| `no_numeros_<uid>`, `no_alineas_<uid>` | the entire citing article lacks the indicated level |
| `absent_<uid>` | no provision of the instrument has the key the citation names |
| `elsewhere_<uid>` | next to `absent_<uid>` for a missing alínea: the same article has an alínea with that letter under another número (or under the article itself). This says nothing about what the text meant |
| `repealed_<uid>`, `suspended_<uid>` | the cited provision exists and has that status |

For a standalone “número anterior” in n.º 1 (CIRC art. 51.º n.º 1 b)), there is no
target key. A zero in the número field designates the article level. The generator
records the source key separately and uses `sources_exist` to prove that it occurs
in the tree. Lean checks that the key belongs to n.º 1 and proves there is no
positive número below 1. This works inside an alínea or subalínea as well.

For “número seguinte”, Lean checks every key in the same body, article and suffix.
A repealed n.º 3 still counts even if n.º 2 is missing. For “alínea anterior” in a),
the comparison is limited to the same parent. If the source has no enclosing número
or alínea, the generator only claims absence when the entire article lacks that level.
Lean checks these bounds over the encoded provisions, including the citing key.

The generator checks the citation span and requires a single relative expression.
In the direction of the citation, a new paragraph inside the source must start
at a recognised unit. An unlabelled paragraph or a § can otherwise be mistaken
for part of the same número. The generator also skips signs of unsplit numbering,
possible references to a subalínea and phrases such as “primeiro número subsequente”
in the press law. Document order and the meaning of the words remain outside
the proof. A structural proof alone cannot confirm a defect.

For references with target keys, `exceptions_eq` ties the findings to the data. If the
pipeline left out a broken reference or listed a sound one, the kernel would compute a
different list and the build would fail. The tests do exactly that to a copy of the data
and expect the failure.

Two general theorems of the model state the other direction (#30). `mem_exceptions_iff`:
a row is on the recomputed list exactly when some reference with that id has that lookup
result and the result is not "in force". `target_of_mem_exceptions`: in a well-formed tree,
a row marked missing names a key that no provision has, and a row marked revoked or
suspended names a provision that exists with that status. They speak of the encoded data,
not of whether the citation is a defect.

### Two days (opt-in)

`make lean-diff OLD=old.sqlite NEW=new.sqlite` checks what `ptlaw diff OLD NEW` reports
as regressions (`references.regressions`) the way `exceptions_eq` checks the findings. It is
not part of `make check`: it runs when someone compares two databases. The generator
(`python -m ptlaw lean --diff`, `generate_diff` in `ptlaw/verification/leangen.py`) writes one
file per instrument to `build/lean-diff/`, and `scripts/check_lean.py --diff` runs the source
guard, the kernel and the axiom audit on each.

Only the instruments in which some provision changed key or status are written. The generator
decides this in Python, by comparing the two lists of keys and statuses; `regressions_eq_nil`
is why that is safe: when every lookup gives the same answer on both days, no citation can
regress. A file holds the instrument as two trees, `old` and `new`, the
previously resolved citations into it that are still made on the new day, each with the key
its target had on the old day, and the list `ptlaw diff` reports. Lean proves:

| Theorem | Statement |
|---|---|
| `old_wf`, `new_wf` | both trees are search trees with all keys in range |
| `regressions_eq` | the citations whose target was in force on the old day and is not on the new one (gone, repealed or suspended), **recomputed by Lean from the two trees**, are the list the diff reports |
| `nothing_missed` | every such citation is on the list |
| `nothing_extra` | every citation on the list is such a citation |

A list that leaves out a regression, or adds a citation whose target did not change, does not
build; the tests do both to a generated file. A citation is paired across the days as the diff
pairs it: same citing unit, same words, same target coordinates, and the same uid or a match
that is unique both ways. Only citations the resolver checked again on the new day (resolved,
or a candidate) are kept. One it reads otherwise (historical: its own article repealed, an
amending clause, a text that speaks of the past; ambiguous; unverifiable structure) is left
out, because that is a reading, not a fact of the trees, and the diff does not alarm on it. The limits are
in docs/limitations.md (The proofs).

Nothing generated by the two-day check is committed: it depends on the two databases given,
and the repository holds one day. The tests build a second day from the fixture and run the
kernel on it, so CI checks the generator and the theorems without network.

### Trust boundary

Checked by the Lean kernel: the statements above, about the generated data.

Not checked by Lean, and therefore trusted:

- that the data matches DRE's consolidated text (the normalizer and structure parser);
- that DRE's consolidated text matches the Diário da República (addressed by the
  cross-check, for defect candidates only);
- that the grammar read each citation correctly (addressed by the review and the sample);
- that the key encoding in `leangen.py` is faithful (tests check that ids round-trip
  through keys and that keys are unique; `Key.code_inj` is proved in Lean);
- for the two-day check: which citations are put in `refs` (the pairing and the readings left
  out), which instruments are skipped as unchanged, and which instrument and old reference
  each reported regression belongs to (`generate_diff`);
- Lean's kernel and the three axioms it reports.

### How the proofs are kept honest

`scripts/check_lean.py` runs three checks and fails unless all pass:

1. a source guard: no `sorry`, `admit`, `axiom`, `native_decide`, `unsafe`, `opaque`,
   `implemented_by`, `extern`, `partial` or `csimp` anywhere under `verification/`;
2. `lake build` with the pinned toolchain (`leanprover/lean4:v4.36.0`, no dependencies);
3. `#print axioms` for all 132 theorems: only `propext`, `Classical.choice` and `Quot.sound`
   may appear, which are the axioms `decide` and `omega` rely on.

Data theorems are closed by `decide +kernel`, which evaluates in the kernel itself and
adds no axiom. No AI output is an input to any proof.

## 6. Reproducing

```
make all          # fetch from DRE (cached afterwards), then the whole pipeline
make reviews      # cross-check against the acts as published, record verdicts, re-classify
make test
```

The repository includes everything needed for an offline run. `make test` uses the
fixture and the nine-code snapshot. `make check` checks the committed Lean data.
`make offline` rebuilds the database, proofs and reports from the snapshot.

`make full-offline` can show DRE repeal notes from the snapshot alone. The published
clauses need the full corpus's own cross-check. To refresh them, run
`python -m ptlaw crosscheck` inside `build/full` after the full build, then
`make full-pipeline` from the project root. The cross-check uses DRE for uncached acts.
