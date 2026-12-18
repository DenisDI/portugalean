# Static analysis of Portuguese legislation: snapshot 2026-12-10

Source: Diário da República Eletrónico (diariodarepublica.pt), Legislação Consolidada. Text as in force on 2026-12-10, plus wordings already published for a later date.

> The findings are statements about the text of the law: a provision cites something that is not there, or that is repealed.
> They are not legal conclusions. The cross-check was made by an AI agent reading the acts as published; no lawyer has reviewed it.

## Numbers

| | |
|---|---:|
| Instruments ingested | 9 of 6120 consolidated diplomas listed by DRE |
| Provisions (articles, números, alíneas, subalíneas, containers) | 28,467 |
| Articles | 6,065 |
| References extracted | 12,809 |
| Resolved to a provision in force | 9,402 |
| Resolved to a repealed provision | 26 |
| Target does not exist | 8 |
| Ambiguous | 807 |
| Unresolved (other instruments, EU law, unsupported patterns) | 2,480 |
| Historical (the citing article is itself repealed, the clause amends or repeals what it cites, or it cites a wording in time) | 86 |
| Defect candidates | 34 |
| of which: repealed target | 26 |
| of which: nonexistent target | 8 |
| Verified structural defects | 22 |
| Candidates with a kernel-checked Lean theorem | 34 |

Findings by classification:

| Classification | Count |
|---|---:|
| unsupported pattern | 2,138 |
| ambiguous reference | 807 |
| external reference | 253 |
| missing source data | 89 |
| valid historical reference | 86 |
| verified structural defect | 22 |
| potential defect | 12 |

## Coverage

| Instrument | Articles | Provisions | References | Resolved | Encoded in Lean |
|---|---:|---:|---:|---:|---:|
| [Código Civil - CC](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1966-34509075) | 2,405 | 6,945 | 1,181 | 987 | 6,455 |
| [Código do Imposto sobre o Rendimento das Pessoas Coletivas - CIRC](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-64205634) | 186 | 1,855 | 1,931 | 1,084 | 1,809 |
| [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167) | 215 | 1,749 | 1,972 | 1,112 | 1,716 |
| [Código do IVA - Código do Imposto sobre o Valor Acrescentado](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2008-34500675) | 167 | 1,471 | 1,697 | 894 | 1,423 |
| [Código Penal - CP](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1995-34437675) | 445 | 2,281 | 1,011 | 879 | 2,178 |
| [Código de Processo Civil - CPC](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2013-34580575) | 1,155 | 5,145 | 1,614 | 1,465 | 4,924 |
| [Código de Processo Penal - CPP](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1987-34570075) | 581 | 3,299 | 1,270 | 1,120 | 3,181 |
| [Constituição da República Portuguesa - CRP](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-aprovacao-constituicao/1976-34520775) | 296 | 1,565 | 217 | 191 | 1,514 |
| [Código do Trabalho - CT](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2009-34546475) | 615 | 4,157 | 1,916 | 1,670 | 4,005 |

Catalog headers fetched: 6065 of 6120. A citation of an instrument outside the nine is never reported as broken.

## Formal verification

- Lean toolchain `leanprover/lean4:v4.36.0`; build and axiom audit passed.
- 128 theorems audited; axioms used: `Classical.choice`, `Quot.sound`, `propext`.
- 27,205 provisions encoded (1,262 are not: structural containers such as chapters and annexes, and 0 provisions whose designation the key cannot hold); for each instrument Lean proves that identifiers are unique, that every unit has its parent, and that every encoded reference outside a recomputed list of exceptions points at a provision in force.
- References that could not be encoded: 0.

## Review

- 34 defect candidates compared with the acts as published: 12 uncertain, 22 confirmed.
- Reviewer: AI agent (Claude), reading the acts as published in the Diário da República; not reviewed by a lawyer.
- Sample of resolved references read against source and target: 40 checked, 40 correct, 0 incorrect.
- The same reading on every consolidated diploma: 60 checked, 59 correct, 1 incorrect.
- To contest a finding, open an issue with its `F-` id: https://github.com/microchipgnu/portugalean/issues/new?template=contest-finding.yml

## Defect candidates, ranked

### 1. Artigo 10.º-A, n.º 6 (CIRS)

- **Finding** `F-1052728494`: verified structural defect (nonexistent target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo I > Secção I > Artigo 10.º-A > n.º 6 (`pt/lei/82-e/2014#b1/art-10-A/n-6`), article wording of 2020-03-31
- **Text**: 6 - O sujeito passivo que tiver exercido a opção pela modalidade de pagamento do imposto prevista na alínea b) do n.º 3 deve enviar, anualmente, por transmissão eletrónica de dados, no prazo fixado na ⟦alínea b) do n.º 1 do artigo 60.º⟧, a declaração de modelo oficial referida no número anterior e, sendo devido, efetuar o pagamento do imposto dentro do mesmo prazo, acrescido dos juros vencidos
- **Resolution**: target_missing, method implicit_same_instrument, confidence high. Artigo 10.º-A, n.º 6 cites "alínea b) do n.º 1 do artigo 60.º", but alínea b) of n.º 1 not found in artigo 60.
- **Dates**: citing article 2020-03-31, target article 2022-06-27: target changed after the citing article was last amended.
- **As published**: citing words found in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085); [Decreto-Lei n.º 41/2016](https://diariodarepublica.pt/dr/detalhe/decreto-lei/41-2016-75069302) prints the número as `6 - ...`.
  - Target in [Lei n.º 71/2018](https://diariodarepublica.pt/dr/detalhe/lei/71-2018-117537583): repeal clause: "É revogado o n.º 7 do artigo 60.º do EBF."
- **Formal evidence**: `PtLaw.Data.Cirs.absent_1052728494` (kernel-checked)
- **Review** (confirmed, 2026-12-10): CIRS art. 10.º-A n.º 6 cites 'alínea b) do n.º 1 do artigo 60.º'. Printed so in the Código do IRS as republished by Lei n.º 82-E/2014; Decreto-Lei n.º 41/2016 prints the número as unchanged. Art. 60.º n.º 1 lost its alíneas when Lei n.º 42/2016 (art. 190.º) set a single filing period.

### 2. Artigo 73.º, n.º 7 (CIRS)

- **Finding** `F-4dac235a80`: verified structural defect (nonexistent target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo III > Artigo 73.º > n.º 7 (`pt/lei/82-e/2014#b1/art-73/n-7`), article wording of 2024-12-31
- **Text**: …clientes, escrituradas a qualquer título, exceto na parte em que haja lugar a tributação em sede de IRS na esfera do respetivo beneficiário, bem como os encargos da mesma natureza, que não sejam dedutíveis nos termos da ⟦alínea f) do n.º 1 do artigo 42.º do Código do IRC⟧, suportados por sujeitos passivos que apresentem prejuízo fiscal no exercício a que os mesmos respeitam.
- **Resolution**: target_missing, method named_instrument, confidence high. Artigo 73.º, n.º 7 cites "alínea f) do n.º 1 do artigo 42.º do Código do IRC", but alínea f) of n.º 1 not found in artigo 42.
- **Dates**: citing article 2024-12-31, target article 2014-01-16: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085); [Lei n.º 45-A/2024](https://diariodarepublica.pt/dr/detalhe/lei/45-a-2024-901667918) prints the número as `7 - [...]`; [Lei n.º 42/2016](https://diariodarepublica.pt/dr/detalhe/lei/42-2016-105637672) prints the número as `7 - ...`.
- **Formal evidence**: `PtLaw.Data.Circ.absent_4dac235a80` (kernel-checked)
- **Review** (confirmed, 2026-12-10): CIRS art. 73.º n.º 7 cites 'alínea f) do n.º 1 do artigo 42.º do Código do IRC'. Printed so in the republication by Lei n.º 82-E/2014; Lei n.º 42/2016 and Lei n.º 45-A/2024 print the número as unchanged. Art. 42.º of the Código do IRC as republished by Lei n.º 2/2014 ('Reconstituição de jazidas') has only alíneas a) and b) in its n.º 1, on another subject. The rule on non-deductible expenses that the sentence describes moved elsewhere in the IRC code when it was renumbered; which provision is now meant is a legal question.

### 3. Artigo 1102.º, n.º 1, alínea c) (CPC)

- **Finding** `F-51a6997ab0`: verified structural defect (nonexistent target)
- **Source**: [Código de Processo Civil - CPC](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2013-34580575), Diploma > Anexo > Livro V > Título XVI > Capítulo II > Secção I > Artigo 1102.º > n.º 1 > alínea c) (`pt/lei/41/2013#b1/art-1102/n-1/al-c`), article wording of 2019-09-13
- **Text**: c) Apresentar o compromisso de honra do fiel exercício das suas funções nos termos da ⟦alínea e) do n.º 2⟧ e do n.º 3 do artigo 1097.º
- **Resolution**: target_missing, method shared_head, confidence high. Artigo 1102.º, alínea c) cites "alínea e) do n.º 2", but alínea e) of n.º 2 not found in artigo 1097; nor in artigo 1102, the only other reading.
- **Dates**: citing article 2019-09-13, target article 2019-09-13: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Lei n.º 117/2019](https://diariodarepublica.pt/dr/detalhe/lei/117-2019-124680589).
- **Formal evidence**: `PtLaw.Data.Cpc.absent_51a6997ab0` (kernel-checked)
  - The article has an alínea with this letter under another número; this says nothing about what the text meant: `PtLaw.Data.Cpc.elsewhere_51a6997ab0` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código de Processo Civil art. 1102.º n.º 1 c) cites 'alínea e) do n.º 2 e do n.º 3 do artigo 1097.º'. Printed so in Lei n.º 117/2019 and not amended since. Art. 1097.º n.º 2 has alíneas a) to c); the compromisso de honra is alínea e) of n.º 3. Art. 1102.º n.º 2, the only other reading, has no alíneas either.

### 4. Artigo 285.º, n.º 14 (CT)

- **Finding** `F-77c758b3d2`: verified structural defect (nonexistent target)
- **Source**: [Código do Trabalho - CT](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2009-34546475), Diploma > Anexo > Livro I > Título II > Capítulo V > Secção I > Artigo 285.º > n.º 14 (`pt/lei/7/2009#b1/art-285/n-14`), article wording of 2023-04-03
- **Text**: 14 - Aos trabalhadores das empresas ou estabelecimentos transmitidos ao abrigo do presente artigo aplica-se o disposto na ⟦alínea m) do n.º 1 do artigo 3.º⟧ e no artigo 498.º
- **Resolution**: target_missing, method implicit_same_instrument, confidence high. Artigo 285.º, n.º 14 cites "alínea m) do n.º 1 do artigo 3.º", but alínea m) of n.º 1 not found in artigo 3.
- **Dates**: citing article 2023-04-03, target article 2023-04-03: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Lei n.º 18/2021](https://diariodarepublica.pt/dr/detalhe/lei/18-2021-161091058); [Lei n.º 13/2023](https://diariodarepublica.pt/dr/detalhe/lei/13-2023-211340863) prints the número as `14 - [...]`.
- **Formal evidence**: `PtLaw.Data.Ct.absent_77c758b3d2` (kernel-checked)
  - The article has an alínea with this letter under another número; this says nothing about what the text meant: `PtLaw.Data.Ct.elsewhere_77c758b3d2` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código do Trabalho art. 285.º n.º 14 cites 'alínea m) do n.º 1 do artigo 3.º'. Printed so in Lei n.º 18/2021; Lei n.º 13/2023 prints the número as unchanged. Art. 3.º n.º 1 has no alíneas; the list with an alínea m) is in n.º 3.

### 5. Artigo 72.º, n.º 18, alínea a) (CIRS)

- **Finding** `F-8bd43ffcb1`: verified structural defect (nonexistent target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo III > Artigo 72.º > n.º 18 > alínea a) (`pt/lei/82-e/2014#b1/art-72/n-18/al-a`), article wording of 2025-12-30
- **Text**: …io ou região sujeitos a um regime fiscal claramente mais favorável, constante de lista aprovada por portaria do membro do Governo responsável pela área das finanças, quando não sujeitos a retenção na fonte nos termos da ⟦alínea b) do n.º 12 do artigo anterior⟧;
- **Resolution**: target_missing, method relative, confidence high. Artigo 72.º, alínea a) cites "alínea b) do n.º 12 do artigo anterior", but alínea b) of n.º 12 not found in artigo 71.
- **Dates**: citing article 2025-12-30, target article 2024-12-31: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085); [Lei n.º 82/2023](https://diariodarepublica.pt/dr/detalhe/lei/82-2023-835864042) prints the número as `18 - [...]`; [Lei n.º 56/2023](https://diariodarepublica.pt/dr/detalhe/lei/56-2023-222477692) prints the número as `18 - [...]`; [Lei n.º 21/2023](https://diariodarepublica.pt/dr/detalhe/lei/21-2023-213498830) prints the número as `18 - [...]`.
  - Target in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085): repeal clause: "a) Os n.os 8 e 12 do artigo 2.º, os n.os 7 e 9 do artigo 5.º, a alínea c) do n.º 6 do artigo 10.º, o n.º 1 do artigo 14.º, os n.os 9, 11, 12 e 13 do artigo 28.º, o n.º 7 do artigo 31.º, os n.os 7 e 8 do artigo 33.º, o n.º 5 do artigo 53.º, os n.os 2, 3, 5 e 6 "
- **Formal evidence**: `PtLaw.Data.Cirs.absent_8bd43ffcb1` (kernel-checked)
  - The article has an alínea with this letter under another número; this says nothing about what the text meant: `PtLaw.Data.Cirs.elsewhere_8bd43ffcb1` (kernel-checked)
- **Review** (confirmed, 2026-12-10): CIRS art. 72.º n.º 18 a) cites 'alínea b) do n.º 12 do artigo anterior'. The sentence was n.º 12 a) in the republication by Lei n.º 82-E/2014 and has only been renumbered since (Lei n.º 2/2020: '18 - (Anterior n.º 17.)'; Lei n.º 12/2022: 'a) [Anterior alínea a) do n.º 17.]'). In 2014, art. 71.º n.º 12 was the 35 % withholding rule with alíneas a) to c); Lei n.º 71/2018 moved it to n.º 16 and Lei n.º 24-D/2022 to n.º 17. Today's art. 71.º n.º 12 has no alíneas.

### 6. Artigo 463.º, n.º 3 (CT)

- **Finding** `F-9ed284142f`: verified structural defect (nonexistent target)
- **Source**: [Código do Trabalho - CT](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2009-34546475), Diploma > Anexo > Livro I > Título III > Subtítulo I > Capítulo I > Secção III > Subsecção IV > Artigo 463.º > n.º 3 (`pt/lei/7/2009#b1/art-463/n-3`), article wording of 2009-02-12
- **Text**: 3 - O resultado apurado nos termos da ⟦alínea e) do número anterior⟧ é arredondado para a unidade imediatamente superior.
- **Resolution**: target_missing, method relative, confidence high. Artigo 463.º, n.º 3 cites "alínea e) do número anterior", but alínea e) of n.º 2 not found in artigo 463.
- **Dates**: citing article 2009-02-12, target article 2009-02-12: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Código do Trabalho](https://diariodarepublica.pt/dr/detalhe/lei/7-2009-602073).
- **Formal evidence**: `PtLaw.Data.Ct.absent_9ed284142f` (kernel-checked)
  - The article has an alínea with this letter under another número; this says nothing about what the text meant: `PtLaw.Data.Ct.elsewhere_9ed284142f` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código do Trabalho art. 463.º n.º 3 cites 'alínea e) do número anterior'. Printed so in Lei n.º 7/2009 and never amended. N.º 2 has no alíneas; alínea e) is in n.º 1 (n.º 2 itself says 'alínea e) do número anterior' correctly).

### 7. Artigo 17.º-A, n.º 6 (CIRS)

- **Finding** `F-c9def3d678`: verified structural defect (nonexistent target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo I > Secção II > Artigo 17.º-A > n.º 6 (`pt/lei/82-e/2014#b1/art-17-A/n-6`), article wording of 2014-12-31
- **Text**: 6 - A opção referida nos números anteriores deve ser efetuada na declaração a que se refere o n.º 1 do artigo 57.º, a entregar nos prazos previstos na ⟦alínea a) do n.º 1 do artigo 60.º⟧, acompanhada dos documentos que comprovem as condições de que depende a aplicação deste regime.
- **Resolution**: target_missing, method implicit_same_instrument, confidence high. Artigo 17.º-A, n.º 6 cites "alínea a) do n.º 1 do artigo 60.º", but alínea a) of n.º 1 not found in artigo 60.
- **Dates**: citing article 2014-12-31, target article 2022-06-27: target changed after the citing article was last amended.
- **As published**: citing words found in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085).
  - Target in [Lei n.º 71/2018](https://diariodarepublica.pt/dr/detalhe/lei/71-2018-117537583): repeal clause: "É revogado o n.º 7 do artigo 60.º do EBF."
- **Formal evidence**: `PtLaw.Data.Cirs.absent_c9def3d678` (kernel-checked)
- **Review** (confirmed, 2026-12-10): CIRS art. 17.º-A n.º 6 cites 'alínea a) do n.º 1 do artigo 60.º'. Same cause as art. 10.º-A n.º 6: art. 60.º n.º 1 has had no alíneas since Lei n.º 42/2016.

### 8. Artigo 51.º, n.º 1, alínea b) (CIRC)

- **Finding** `F-e8237bdedc`: verified structural defect (nonexistent target)
- **Source**: [Código do Imposto sobre o Rendimento das Pessoas Coletivas - CIRC](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-64205634), Diploma > Anexo > Capítulo III > Secção II > Subsecção IX > Artigo 51.º > n.º 1 > alínea b) (`pt/lei/2/2014#b1/art-51/n-1/al-b`), article wording of 2023-12-29
- **Text**: b) A participação referida no ⟦número anterior⟧ tenha sido detida, de modo ininterrupto, durante o ano anterior à distribuição ou, se detida há menos tempo, seja mantida durante o tempo necessário para compl
- **Resolution**: target_missing, method relative, confidence high. Artigo 51.º, alínea b) cites "número anterior", but número 1 has no número anterior.
- **Dates**: citing article 2023-12-29, target article 2023-12-29: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Lei n.º 7-A/2016](https://diariodarepublica.pt/dr/detalhe/lei/7-a-2016-73958532); [Lei n.º 82-A/2023](https://diariodarepublica.pt/dr/detalhe/lei/82-a-2023-835959021) prints the número as `1 - [...]`.
  - Target in [Código do Imposto sobre o Rendimento das Pessoas Coletivas](https://diariodarepublica.pt/dr/detalhe/lei/2-2014-571007): repeal clause: "São revogados os n.os 10 e 11 do artigo 14.º, o n.º 5 do artigo 23.º, a alínea e) do n.º 1 do artigo 26.º, n.os 4 a 7 do artigo 30.º, os artigos 35.º, 36.º, 37.º e 38.º, o n.º 2 do artigo 41.º, o artigo 45.º, os n.os 4 e 7 do artigo 48.º, os n.os 11 e 12 do ar"
- **Formal evidence**: `PtLaw.Data.Circ.no_previous_numero_e8237bdedc` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código do IRC art. 51.º n.º 1 b) says 'a participação referida no número anterior'. Printed so in Lei n.º 7-A/2016 (art. 133.º); Lei n.º 82-A/2023 prints n.º 1 as unchanged. N.º 1 is the first número; the participation is described in alínea a) of the same número.

### 9. Artigo 1937.º, alínea d) (CC)

- **Finding** `F-179b0e8a3d`: verified structural defect (repealed target)
- **Source**: [Código Civil - CC](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1966-34509075), Diploma > Anexo > Livro IV > Título III > Capítulo II > Secção III > Subsecção II > Divisão II > Artigo 1937.º > alínea d) (`pt/dec-lei/47344/1966#b1/art-1937/al-d`), article wording of 1994-09-08
- **Text**: …pessoa, quaisquer liberalidades, por acto entre vivos ou por morte, se tiverem sido feitas depois da sua designação e antes da aprovação das respectivas contas, sem prejuízo do disposto para as deixas testamentárias no ⟦n.º 3 do artigo 2192.º⟧
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 1937.º, alínea d) cites "n.º 3 do artigo 2192.º"; the provision it points at (n.º 3) is repealed.
- **Dates**: citing article 1994-09-08, target article 2018-08-14: target changed after the citing article was last amended.
- **As published**: citing words found in [Código Civil](https://diariodarepublica.pt/dr/detalhe/decreto-lei/47344-1966-477358).
  - Target in [Lei n.º 49/2018](https://diariodarepublica.pt/dr/detalhe/lei/49-2018-116043536): prints `3 - (Revogado.)`; repeal clause: "a) O n.º 3 do artigo 1769.º e o n.º 3 do artigo 2192.º, ambos do Código Civil;"
- **Formal evidence**: `PtLaw.Data.Cc.repealed_179b0e8a3d` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código Civil art. 1937.º d) cites 'n.º 3 do artigo 2192.º'. Printed so in the Código Civil of 1966; Decreto-Lei n.º 227/94 prints alínea d) as unchanged. Lei n.º 49/2018 repealed art. 2192.º n.º 3 and moved its content to n.º 2; the same law changed the parallel citation in art. 2195.º b) to 'n.º 2 do artigo 2192.º' but left this one.

### 10. Artigo 412.º, n.º 4 (CPP)

- **Finding** `F-2ac533e518`: verified structural defect (repealed target)
- **Source**: [Código de Processo Penal - CPP](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1987-34570075), Diploma > CÓDIGO DE PROCESSO PENAL > Disposições preliminares e gerais > Parte II > Livro IX > Título I > Capítulo II > Artigo 412.º > n.º 4 (`pt/dec-lei/78/1987#b1/art-412/n-4`), article wording of 2015-04-14
- **Text**: 4 - Quando as provas tenham sido gravadas, as especificações previstas nas alíneas b) e c) do número anterior fazem-se por referência ao consignado na ata, nos termos do disposto no ⟦n.º 3 do artigo 364.º⟧, devendo o recorrente indicar concretamente as passagens em que se funda a impugnação.
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 412.º, n.º 4 cites "n.º 3 do artigo 364.º"; the provision it points at (n.º 3) is repealed.
- **Dates**: citing article 2015-04-14, target article 2021-12-21: target changed after the citing article was last amended.
- **As published**: citing words found in [Lei n.º 27/2015](https://diariodarepublica.pt/dr/detalhe/lei/27-2015-66970760).
  - Target in [Lei n.º 94/2021](https://diariodarepublica.pt/dr/detalhe/lei/94-2021-176235804): prints `3 - (Revogado.)`; repeal clause: "c) O n.º 3 do artigo 313.º, o artigo 315.º, a alínea a) do n.º 4 do artigo 340.º, o n.º 3 do artigo 364.º e o n.º 2 do artigo 419.º do Código de Processo Penal, aprovado pelo Decreto-Lei n.º 78/87, de 17 de fevereiro."
- **Formal evidence**: `PtLaw.Data.Cpp.repealed_2ac533e518` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código de Processo Penal art. 412.º n.º 4 cites 'n.º 3 do artigo 364.º'. Printed so in Lei n.º 27/2015. Lei n.º 94/2021 repealed art. 364.º n.º 3 (repeal clause and 'art. 364.º ... 3 - (Revogado.)') without touching art. 412.º.

### 11. Artigo 249.º, n.º 7 (CPC)

- **Finding** `F-43b8a3639f`: verified structural defect (repealed target)
- **Source**: [Código de Processo Civil - CPC](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2013-34580575), Diploma > Anexo > Livro II > Título I > Capítulo II > Secção II > Subsecção IV > Divisão I > Artigo 249.º > n.º 7 (`pt/lei/41/2013#b1/art-249/n-7`), article wording of 2024-11-07
- **Text**: …ra o efeito de a receber; nesse caso, ou no de a carta não ter sido entregue por ausência do destinatário, juntar-se-á ao processo o sobrescrito, presumindo-se a notificação feita no dia a que se refere a parte final do ⟦número anterior⟧.
- **Resolution**: resolved_revoked, method relative, confidence high. Artigo 249.º, n.º 7 cites "número anterior"; the provision it points at (n.º 6) is repealed.
- **Dates**: citing article 2024-11-07, target article 2024-11-07: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Decreto-Lei n.º 97/2019](https://diariodarepublica.pt/dr/detalhe/decreto-lei/97-2019-123513819); [Decreto-Lei n.º 87/2024](https://diariodarepublica.pt/dr/detalhe/decreto-lei/87-2024-895836368) prints the número as `7 - (Anterior n.º 2.)`.
  - Target in [Decreto-Lei n.º 87/2024](https://diariodarepublica.pt/dr/detalhe/decreto-lei/87-2024-895836368): prints `6 - (Revogado.)`; repeal clause: "c) A alínea c) do n.º 7 do artigo 144.º, os n.os 4, 5 e 6 do artigo 219.º, os n.os 2, 3 e 4 do artigo 246.º, o n.º 7 do artigo 247.º e o n.º 6 do artigo 249.º do Código de Processo Civil, na sua redação atual;"
- **Formal evidence**: `PtLaw.Data.Cpc.repealed_43b8a3639f` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código de Processo Civil art. 249.º n.º 7 says 'a parte final do número anterior'. The sentence was n.º 2 (Decreto-Lei n.º 97/2019) and pointed at n.º 1. Decreto-Lei n.º 87/2024 renumbered it ('7 - (Anterior n.º 2.)') and repealed n.º 6 in the same breath, so the número before it is now '6 - (Revogado.)'. The rule on the day of notification is in n.º 5.

### 12. Artigo 86.º-B, n.º 5 (CIRC)

- **Finding** `F-9ce9dc86b4`: verified structural defect (repealed target)
- **Source**: [Código do Imposto sobre o Rendimento das Pessoas Coletivas - CIRC](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-64205634), Diploma > Anexo > Capítulo III > Secção VII > Artigo 86.º-B > n.º 5 (`pt/lei/2/2014#b1/art-86-B/n-5`), article wording of 2022-12-30
- **Text**: 5 - Os coeficientes previstos nas alíneas a) e c) do n.º 1 e o limite previsto no ⟦n.º 2⟧ são reduzidos em 50 % e 25 % no período de tributação do início da atividade e no período de tributação seguinte, respetivamente.
- **Resolution**: resolved_revoked, method same_article, confidence high. Artigo 86.º-B, n.º 5 cites "n.º 2"; the provision it points at (n.º 2) is repealed.
- **Dates**: citing article 2022-12-30, target article 2022-12-30: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Código do Imposto sobre o Rendimento das Pessoas Coletivas](https://diariodarepublica.pt/dr/detalhe/lei/2-2014-571007); [Lei n.º 24-D/2022](https://diariodarepublica.pt/dr/detalhe/lei/24-d-2022-205557192) prints the número as `5 - ...`; [Lei n.º 2/2020](https://diariodarepublica.pt/dr/detalhe/lei/2-2020-130893436) prints the número as `5 - ...`; [Lei n.º 42/2016](https://diariodarepublica.pt/dr/detalhe/lei/42-2016-105637672) prints the número as `5 - ...`.
  - Target in [Lei n.º 71/2018](https://diariodarepublica.pt/dr/detalhe/lei/71-2018-117537583): repeal clause: "É revogado o n.º 2 do artigo 86.º-B do Código do IRC."
- **Formal evidence**: `PtLaw.Data.Circ.repealed_9ce9dc86b4` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código do IRC art. 86.º-B n.º 5 cites 'o limite previsto no n.º 2'. Printed so in the republication by Lei n.º 2/2014; four later acts print n.º 5 as unchanged. Lei n.º 71/2018 art. 265.º: 'É revogado o n.º 2 do artigo 86.º-B do Código do IRC.'

### 13. Artigo 7.º, n.º 3, alínea d) (CIRS)

- **Finding** `F-a0d9c3bac2`: verified structural defect (repealed target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo I > Secção I > Artigo 7.º > n.º 3 > alínea d) (`pt/lei/82-e/2014#b1/art-7/n-3/al-d`), article wording of 2020-03-31
- **Text**: d) Quanto ao ⟦n.º 7 do artigo 5.º⟧, ao apuramento do respetivo quantitativo.
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 7.º, alínea d) cites "n.º 7 do artigo 5.º"; the provision it points at (n.º 7) is repealed.
- **Dates**: citing article 2020-03-31, target article 2022-12-30: target changed after the citing article was last amended.
- **As published**: citing words found in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085).
  - Target in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085): prints `7 - (Revogado.)`; repeal clause: "a) Os n.os 8 e 12 do artigo 2.º, os n.os 7 e 9 do artigo 5.º, a alínea c) do n.º 6 do artigo 10.º, o n.º 1 do artigo 14.º, os n.os 9, 11, 12 e 13 do artigo 28.º, o n.º 7 do artigo 31.º, os n.os 7 e 8 do artigo 33.º, o n.º 5 do artigo 53.º, os n.os 2, 3, 5 e 6 "
- **Formal evidence**: `PtLaw.Data.Cirs.repealed_a0d9c3bac2` (kernel-checked)
- **Review** (confirmed, 2026-12-10): CIRS art. 7.º n.º 3 d) cites 'n.º 7 do artigo 5.º'. Lei n.º 82-E/2014 repealed art. 5.º n.º 7 and, in the same republication, prints both '7 - (Revogado.)' in art. 5.º and this citation in art. 7.º.

### 14. Artigo 479.º, n.º 1, alínea c) (CPP)

- **Finding** `F-dd16fc25a1`: verified structural defect (repealed target)
- **Source**: [Código de Processo Penal - CPP](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1987-34570075), Diploma > CÓDIGO DE PROCESSO PENAL > Disposições preliminares e gerais > Parte II > Livro X > Título II > Capítulo I > Artigo 479.º > n.º 1 > alínea c) (`pt/dec-lei/78/1987#b1/art-479/n-1/al-c`), article wording of 1995-11-28
- **Text**: c) A prisão fixada em dias é contada considerando-se cada dia um período de vinte e quatro horas, sem prejuízo do que no ⟦artigo 481.º⟧ se dispõe quanto ao momento da libertação.
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 479.º, alínea c) cites "artigo 481.º"; the provision it points at (Artigo 481.º) is repealed.
- **Dates**: citing article 1995-11-28, target article 2009-10-12: target changed after the citing article was last amended.
- **DRE repeal note for Artigo 481.º**: [Lei n.º 115/2009](https://diariodarepublica.pt/dr/detalhe/lei/115-2009-491690), Artigo 8.º, effective 2010-04-10.
- **As published**: citing words found in [Decreto-Lei n.º 317/95](https://diariodarepublica.pt/dr/detalhe/decreto-lei/317-1995-626590).
- **Formal evidence**: `PtLaw.Data.Cpp.repealed_dd16fc25a1` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código de Processo Penal art. 479.º n.º 1 c) cites 'artigo 481.º'. Printed so in Decreto-Lei n.º 317/95. Lei n.º 115/2009 art. 8.º n.º 2 a) repealed 'os artigos 476.º, 480.º a 486.º, ...' of the code.

### 15. Artigo 137.º, n.º 7 (CIRC)

- **Finding** `F-debfa12fc4`: verified structural defect (repealed target)
- **Source**: [Código do Imposto sobre o Rendimento das Pessoas Coletivas - CIRC](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-64205634), Diploma > Anexo > Capítulo VIII > Artigo 137.º > n.º 7 (`pt/lei/2/2014#b1/art-137/n-7`), article wording of 2014-01-16
- **Text**: …e erro imputável aos serviços, são liquidados juros indemnizatórios nos termos do artigo 43.º da Lei Geral Tributária. 7 - A faculdade referida no n.º 1 é igualmente aplicável ao pagamento especial por conta previsto no ⟦artigo 106.º⟧, nos termos e com os fundamentos estabelecidos no artigo 133.º do Código de Procedimento e de Processo Tributário.
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 137.º, n.º 7 cites "artigo 106.º"; the provision it points at (Artigo 106.º) is repealed.
- **Dates**: citing article 2014-01-16, target article 2022-06-27: target changed after the citing article was last amended.
- **DRE repeal note for Artigo 106.º**: [Lei n.º 12/2022](https://diariodarepublica.pt/dr/detalhe/lei/12-2022-185224662), Artigo 329.º, effective 2022-06-28.
- **As published**: citing words found in [Código do Imposto sobre o Rendimento das Pessoas Coletivas](https://diariodarepublica.pt/dr/detalhe/lei/2-2014-571007).
  - Target in [Lei n.º 12/2022](https://diariodarepublica.pt/dr/detalhe/lei/12-2022-185224662): repeal clause: "c) A subalínea 1) da alínea b) do n.º 1 e a alínea d) do n.º 2 do artigo 90.º, o artigo 93.º, o n.º 2 e as alíneas b) e c) do n.º 3 do artigo 102.º e o artigo 106.º do Código do IRC;"; transitional clause: "a) A revogação é aplicável a partir, inclusive, dos períodos de tributação que se iniciem em ou após 1 de janeiro de 2022;"
  - Target in [Lei n.º 119/2019](https://diariodarepublica.pt/dr/detalhe/lei/119-2019-124793094): repeal clause: "a) Os n.os 4 e 5 do artigo 106.º do Código do IRC;"
- **Formal evidence**: `PtLaw.Data.Circ.repealed_debfa12fc4` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código do IRC art. 137.º n.º 7 cites 'pagamento especial por conta previsto no artigo 106.º'. Lei n.º 12/2022 art. 329.º repealed art. 106.º and expressly leaves it out of the rule that keeps the other repealed provisions in force ('com exceção do artigo 106.º'). Whether n.º 7 still matters for payments made before 2022 is a legal question.

### 16. Artigo 102.º-A, n.º 1 (CIRS)

- **Finding** `F-ff76cf04cd`: verified structural defect (repealed target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo V > Artigo 102.º-A > n.º 1 (`pt/lei/82-e/2014#b1/art-102-A/n-1`), article wording of 2014-12-31
- **Text**: 1 - Verificando-se, na liquidação anual de IRS, que foi retido ou pago por conta imposto superior ao devido, determinado em função do rendimento líquido total e das deduções à coleta previstas no ⟦artigo 79.º⟧, os sujeitos passivos têm direito a uma remuneração sobre a diferença, que corresponde a 72 % da taxa de referência EURIBOR a 12 meses, a 31 de dezembro do ano
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 102.º-A, n.º 1 cites "artigo 79.º"; the provision it points at (Artigo 79.º) is repealed.
- **Dates**: citing article 2014-12-31, target article 2023-12-29: target changed after the citing article was last amended.
- **As published**: citing words found in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085).
  - Target in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085): prints `(Revogado.)`; repeal clause: "a) Os n.os 8 e 12 do artigo 2.º, os n.os 7 e 9 do artigo 5.º, a alínea c) do n.º 6 do artigo 10.º, o n.º 1 do artigo 14.º, os n.os 9, 11, 12 e 13 do artigo 28.º, o n.º 7 do artigo 31.º, os n.os 7 e 8 do artigo 33.º, o n.º 5 do artigo 53.º, os n.os 2, 3, 5 e 6 "
- **Formal evidence**: `PtLaw.Data.Cirs.repealed_ff76cf04cd` (kernel-checked)
- **Review** (confirmed, 2026-12-10): CIRS art. 102.º-A n.º 1 cites 'deduções à coleta previstas no artigo 79.º'. The republication by Lei n.º 82-E/2014 prints this citation and, in the same text, 'Artigo 79.º ... (Revogado.)'.

### 17. Artigo 45.º, n.º 1 (Código do Imposto sobre o Valor Acrescentado)

- **Finding** `F-0532df0083`: verified structural defect (repealed target)
- **Source**: [Código do IVA - Código do Imposto sobre o Valor Acrescentado](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2008-34500675), Diploma > Anexo IV > Capítulo V > Secção III > Artigo 45.º > n.º 1 (`pt/dec-lei/102/2008#b1/art-45/n-1`), article wording of 2025-03-27
- **Text**: 1 - O registo das operações mencionadas na alínea a) do n.º 2 do artigo anterior deve ser efectuado após a emissão das correspondentes facturas, até à apresentação das declarações a que se referem os ⟦artigos 41.º ou 43.º⟧, se enviadas dentro do prazo legal, ou até ao fim desse prazo, se essa obrigação não tiver sido cumprida.
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 45.º, n.º 1 cites "artigos 41.º ou 43.º"; the provision it points at (Artigo 43.º) is repealed.
- **Dates**: citing article 2025-03-27, target article 2025-03-27: citing article amended on or after the date of the target's current version.
- **DRE repeal note for Artigo 43.º**: [Lei n.º 66-B/2012](https://diariodarepublica.pt/dr/detalhe/lei/66-b-2012-632448), Artigo 199.º, effective 2013-04-01.
- **As published**: citing words found in [Código do IVA](https://diariodarepublica.pt/dr/detalhe/decreto-lei/102-2008-449902); [Decreto-Lei n.º 197/2012](https://diariodarepublica.pt/dr/detalhe/decreto-lei/197-2012-174548) prints the número as `1 - ...`.
  - Target in [Lei n.º 66-B/2012](https://diariodarepublica.pt/dr/detalhe/lei/66-b-2012-632448): repeal clause: "São revogados o n.º 33 do artigo 9.º e o artigo 43.º do Código do IVA."
- **Formal evidence**: `PtLaw.Data.Civa.repealed_0532df0083` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código do IVA art. 45.º n.º 1 cites 'artigos 41.º ou 43.º'. Printed so in the republication by Decreto-Lei n.º 102/2008; Decreto-Lei n.º 197/2012 prints n.º 1 as unchanged. Lei n.º 66-B/2012 art. 199.º: 'São revogados o n.º 33 do artigo 9.º e o artigo 43.º do Código do IVA.' DRE's state field still marks art. 43.º as in force and shows its old wording; its amendment note records the repeal. Art. 41.º remains.

### 18. Artigo 48.º, n.º 1 (Código do Imposto sobre o Valor Acrescentado)

- **Finding** `F-0a62535224`: verified structural defect (repealed target)
- **Source**: [Código do IVA - Código do Imposto sobre o Valor Acrescentado](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2008-34500675), Diploma > Anexo IV > Capítulo V > Secção III > Artigo 48.º > n.º 1 (`pt/dec-lei/102/2008#b1/art-48/n-1`), article wording of 2025-03-27
- **Text**: …to das operações mencionadas nas alíneas b) e c) do n.º 2 do artigo 44.º deve ser efetuado após a receção das correspondentes faturas e guias ou notas de devolução, até à apresentação das declarações a que se referem os ⟦artigos 41.º ou 43.º⟧, se enviadas dentro do prazo legal, ou até ao fim desse prazo, se essa obrigação não tiver sido cumprida.
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 48.º, n.º 1 cites "artigos 41.º ou 43.º"; the provision it points at (Artigo 43.º) is repealed.
- **Dates**: citing article 2025-03-27, target article 2025-03-27: citing article amended on or after the date of the target's current version.
- **DRE repeal note for Artigo 43.º**: [Lei n.º 66-B/2012](https://diariodarepublica.pt/dr/detalhe/lei/66-b-2012-632448), Artigo 199.º, effective 2013-04-01.
- **As published**: citing words found in [Decreto-Lei n.º 197/2012](https://diariodarepublica.pt/dr/detalhe/decreto-lei/197-2012-174548).
  - Target in [Lei n.º 66-B/2012](https://diariodarepublica.pt/dr/detalhe/lei/66-b-2012-632448): repeal clause: "São revogados o n.º 33 do artigo 9.º e o artigo 43.º do Código do IVA."
- **Formal evidence**: `PtLaw.Data.Civa.repealed_0a62535224` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código do IVA art. 48.º n.º 1 cites 'artigos 41.º ou 43.º'. Printed so in Decreto-Lei n.º 197/2012 of August 2012. Lei n.º 66-B/2012 art. 199.º repealed art. 43.º of the code that December and did not amend art. 48.º. Art. 41.º remains.

### 19. Artigo 145.º, n.º 4, alínea b) (CPC)

- **Finding** `F-234249c1d0`: verified structural defect (repealed target)
- **Source**: [Código de Processo Civil - CPC](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2013-34580575), Diploma > Anexo > Livro II > Título I > Capítulo I > Secção II > Artigo 145.º > n.º 4 > alínea b) (`pt/lei/41/2013#b1/art-145/n-4/al-b`), article wording of 2019-07-26
- **Text**: b) Quando o ato processual seja praticado por uma das formas previstas nas ⟦alíneas a) a c) do n.º 7 do artigo anterior⟧, através da junção do documento comprovativo do prévio pagamento ou da concessão do benefício do apoio judiciário.
- **Resolution**: resolved_revoked, method relative, confidence high. Artigo 145.º, alínea b) cites "alíneas a) a c) do n.º 7 do artigo anterior"; the provision it points at (alínea c)) is repealed.
- **Dates**: citing article 2019-07-26, target article 2024-11-07: target changed after the citing article was last amended.
- **As published**: citing words found in [Decreto-Lei n.º 97/2019](https://diariodarepublica.pt/dr/detalhe/decreto-lei/97-2019-123513819).
  - Target in [Decreto-Lei n.º 87/2024](https://diariodarepublica.pt/dr/detalhe/decreto-lei/87-2024-895836368): repeal clause: "c) A alínea c) do n.º 7 do artigo 144.º, os n.os 4, 5 e 6 do artigo 219.º, os n.os 2, 3 e 4 do artigo 246.º, o n.º 7 do artigo 247.º e o n.º 6 do artigo 249.º do Código de Processo Civil, na sua redação atual;"
  - Target in [Decreto-Lei n.º 97/2019](https://diariodarepublica.pt/dr/detalhe/decreto-lei/97-2019-123513819): repeal clause: "São revogados o n.º 5 do artigo 131.º, o n.º 3 do artigo 144.º, o n.º 6 do artigo 145.º, os n.os 5 a 7 do artigo 148.º, o n.º 2 do artigo 153.º, os n.os 2 e 3 do artigo 159.º, o artigo 161.º, os n.os 3 e 5 do artigo 163.º, o n.º 2 do artigo 169.º, o n.º 5 do a"
- **Formal evidence**: `PtLaw.Data.Cpc.repealed_234249c1d0` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código de Processo Civil art. 145.º n.º 4 b) cites 'alíneas a) a c) do n.º 7 do artigo anterior'. Printed so in Decreto-Lei n.º 97/2019. Decreto-Lei n.º 87/2024 repealed alínea c) of art. 144.º n.º 7 and did not amend art. 145.º. Alíneas a) and b) remain.

### 20. Artigo 5.º, n.º 7 (CT)

- **Finding** `F-4b178a6e73`: verified structural defect (repealed target)
- **Source**: [Código do Trabalho - CT](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2009-34546475), Diploma > Anexo > Livro I > Título I > Capítulo II > Artigo 5.º > n.º 7 (`pt/lei/7/2009#b1/art-5/n-7`), article wording of 2023-04-03
- **Text**: 7 - Constitui contra-ordenação grave a violação do disposto nos ⟦n.os 1, 3, 4 ou 5⟧.
- **Resolution**: resolved_revoked, method same_article, confidence high. Artigo 5.º, n.º 7 cites "n.os 1, 3, 4 ou 5"; the provision it points at (n.º 5) is repealed.
- **Dates**: citing article 2023-04-03, target article 2023-04-03: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Código do Trabalho](https://diariodarepublica.pt/dr/detalhe/lei/7-2009-602073).
  - Target in [Lei n.º 13/2023](https://diariodarepublica.pt/dr/detalhe/lei/13-2023-211340863): repeal clause: "a) O n.º 5 do artigo 5.º, os n.os 5 e 6 do artigo 127.º e o n.º 5 do artigo 433.º do Código do Trabalho;"
- **Formal evidence**: `PtLaw.Data.Ct.repealed_4b178a6e73` (kernel-checked)
- **Review** (confirmed, 2026-12-11): Código do Trabalho art. 5.º n.º 7 says 'a violação do disposto nos n.os 1, 3, 4 ou 5'. Printed so in Lei n.º 7/2009 and not amended since. Lei n.º 13/2023 art. 33.º: 'São revogados: a) O n.º 5 do artigo 5.º, os n.os 5 e 6 do artigo 127.º e o n.º 5 do artigo 433.º do Código do Trabalho'; its art. 2.º does not list art. 5.º among the articles it rewrites. Its art. 35.º n.º 1 ('Aplicação no tempo') keeps the earlier wording only for 'efeitos de factos ou situações anteriores'. N.os 1, 3 and 4 remain.

### 21. Artigo 92.º, n.º 3, alínea a) (CIRS)

- **Finding** `F-bf3e00b0f3`: verified structural defect (repealed target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo IV > Artigo 92.º > n.º 3 > alínea a) (`pt/lei/82-e/2014#b1/art-92/n-3/al-a`), article wording of 2023-12-29
- **Text**: a) A não afetação do imóvel à habitação do sujeito passivo ou do seu agregado familiar no prazo referido nas ⟦alíneas a), b) e c) do n.º 6 do artigo 10.º⟧;
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 92.º, alínea a) cites "alíneas a), b) e c) do n.º 6 do artigo 10.º"; the provision it points at (alínea c)) is repealed.
- **Dates**: citing article 2023-12-29, target article 2026-05-20: target changed after the citing article was last amended.
- **As published**: citing words found in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085).
  - Target in [Decreto-Lei n.º 97/2026](https://diariodarepublica.pt/dr/detalhe/decreto-lei/97-2026-1124493227): transitional clause: "4 - As alterações ao Código do IVA, introduzidas pelo artigo 4.º, a verba 2.42.1 da lista I anexa ao Código do IVA, aditada pelo artigo 8.º, o regime previsto nos artigos 10.º e 11.º, bem como o regime aprovado como anexo ii ao presente decreto-lei produzem ef"
  - Target in [Decreto-Lei n.º 57/2024](https://diariodarepublica.pt/dr/detalhe/decreto-lei/57-2024-887319191): repeal clause: "c) A alínea f) do n.º 5 do artigo 10.º do Código do IRS."
  - Target in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085): prints `c) (Revogada).`; repeal clause: "a) Os n.os 8 e 12 do artigo 2.º, os n.os 7 e 9 do artigo 5.º, a alínea c) do n.º 6 do artigo 10.º, o n.º 1 do artigo 14.º, os n.os 9, 11, 12 e 13 do artigo 28.º, o n.º 7 do artigo 31.º, os n.os 7 e 8 do artigo 33.º, o n.º 5 do artigo 53.º, os n.os 2, 3, 5 e 6 "
- **Formal evidence**: `PtLaw.Data.Cirs.repealed_bf3e00b0f3` (kernel-checked)
- **Review** (confirmed, 2026-12-10): CIRS art. 92.º n.º 3 a) cites 'alíneas a), b) e c) do n.º 6 do artigo 10.º'. The republication by Lei n.º 82-E/2014 prints this citation and, in art. 10.º n.º 6, 'c) (Revogada).' Alíneas a) and b) remain.

### 22. Artigo 90.º, n.º 10 (CIRC)

- **Finding** `F-e27f3b59f9`: verified structural defect (repealed target)
- **Source**: [Código do Imposto sobre o Rendimento das Pessoas Coletivas - CIRC](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-64205634), Diploma > Anexo > Capítulo V > Artigo 90.º > n.º 10 (`pt/lei/2/2014#b1/art-90/n-10`), article wording of 2022-06-27
- **Text**: 10 - Ao montante apurado nos termos das ⟦alíneas b) e c) do n.º 1⟧ apenas são feitas as deduções de que a administração fiscal tenha conhecimento e que possam ser efetuadas nos termos dos n.os 2 a 4.
- **Resolution**: resolved_revoked, method same_article, confidence high. Artigo 90.º, n.º 10 cites "alíneas b) e c) do n.º 1"; the provision it points at (alínea c)) is repealed.
- **Dates**: citing article 2022-06-27, target article 2022-06-27: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Código do Imposto sobre o Rendimento das Pessoas Coletivas](https://diariodarepublica.pt/dr/detalhe/lei/2-2014-571007); [Lei n.º 12/2022](https://diariodarepublica.pt/dr/detalhe/lei/12-2022-185224662) prints the número as `10 - ...`; [Lei n.º 114/2017](https://diariodarepublica.pt/dr/detalhe/lei/114-2017-114425586) prints the número as `10 - ...`.
  - Target in [Lei n.º 12/2022](https://diariodarepublica.pt/dr/detalhe/lei/12-2022-185224662): repeal clause: "c) A subalínea 1) da alínea b) do n.º 1 e a alínea d) do n.º 2 do artigo 90.º, o artigo 93.º, o n.º 2 e as alíneas b) e c) do n.º 3 do artigo 102.º e o artigo 106.º do Código do IRC;"; transitional clause: "a) A revogação é aplicável a partir, inclusive, dos períodos de tributação que se iniciem em ou após 1 de janeiro de 2022;"
  - Target in [Lei n.º 114/2017](https://diariodarepublica.pt/dr/detalhe/lei/114-2017-114425586): prints `c) (Revogada.)`; repeal clause: "É revogada a alínea c) do n.º 1 do artigo 90.º do Código do IRC."
  - Target in [Lei n.º 82-C/2014](https://diariodarepublica.pt/dr/detalhe/lei/82-c-2014-66022083): repeal clause: "São revogados o n.º 4 do artigo 28.º-C, a alínea d) do n.º 3 do artigo 75.º e o n.º 7 do artigo 90.º do Código do IRC."
- **Formal evidence**: `PtLaw.Data.Circ.repealed_e27f3b59f9` (kernel-checked)
- **Review** (confirmed, 2026-12-10): Código do IRC art. 90.º n.º 10 cites 'alíneas b) e c) do n.º 1'. Lei n.º 114/2017: 'É revogada a alínea c) do n.º 1 do artigo 90.º do Código do IRC'; that law and Lei n.º 12/2022 print n.º 10 as unchanged. Alínea b) remains.

### 23. Artigo 87.º, n.º 4 (Código do Imposto sobre o Valor Acrescentado)

- **Finding** `F-f7d695ec87`: potential defect (repealed target)
- **Source**: [Código do IVA - Código do Imposto sobre o Valor Acrescentado](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2008-34500675), Diploma > Anexo IV > Capítulo VI > Artigo 87.º > n.º 4 (`pt/dec-lei/102/2008#b1/art-87/n-4`), article wording of 2008-06-20
- **Text**: 4 - Se for demonstrado, sem margem para dúvidas, que foram praticadas omissões ou inexactidões no registo e na declaração a que se referem, respectivamente, as ⟦alíneas a) do n.º 2 do artigo 65.º⟧ e c) do n.º 1 do artigo 67.º, procede-se à tributação do ano em causa com base nas operações que o sujeito passivo presumivelmente efectuou, sem ter em conta o
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 87.º, n.º 4 cites "alíneas a) do n.º 2 do artigo 65.º"; the provision it points at (n.º 2) is repealed (alínea a) of n.º 2 not found: n.º 2 is repealed).
- **Dates**: citing article 2008-06-20, target article 2025-03-27: target changed after the citing article was last amended.
- **As published**: citing words found in [Código do IVA](https://diariodarepublica.pt/dr/detalhe/decreto-lei/102-2008-449902).
  - Target in [Decreto-Lei n.º 49/2025](https://diariodarepublica.pt/dr/detalhe/decreto-lei/49-2025-912653926): prints `2 - (Revogado.)`; repeal clause: "b) A alínea e) do n.º 1, a alínea d) do n.º 3 e o n.º 10 do artigo 29.º, as alíneas d) e e) do n.º 1 e os n.os 3, 4 e 5 do artigo 50.º, o n.º 2 do artigo 65.º e a alínea c) do n.º 1, n.os 6 e 7 do artigo 67.º do Código do IVA;"
- **Formal evidence**: `PtLaw.Data.Civa.repealed_f7d695ec87` (kernel-checked)
- **Review** (uncertain, 2026-12-15): Código do IVA art. 87.º n.º 4 cites 'alíneas a) do n.º 2 do artigo 65.º'. Printed so in the republication by Decreto-Lei n.º 102/2008 and not amended since. Decreto-Lei n.º 49/2025 repealed art. 65.º n.º 2 (art. 17.º b), and '2 - (Revogado.)'). Its art. 18.º n.º 2 makes arts. 65.º and 67.º 'na redação conferida pelo presente decreto-lei' applicable to operations 'realizadas a partir de 1 de julho de 2025', so the earlier wording still governs the operations before that day, the ones art. 87.º n.º 4 serves to assess. Recorded as confirmed until 2026-12-15, when the transitional rule was read with F-fb2d6bf121, the other citation of the same sentence.

### 24. Artigo 87.º, n.º 4 (Código do Imposto sobre o Valor Acrescentado)

- **Finding** `F-fb2d6bf121`: potential defect (repealed target)
- **Source**: [Código do IVA - Código do Imposto sobre o Valor Acrescentado](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2008-34500675), Diploma > Anexo IV > Capítulo VI > Artigo 87.º > n.º 4 (`pt/dec-lei/102/2008#b1/art-87/n-4`), article wording of 2008-06-20
- **Text**: 4 - Se for demonstrado, sem margem para dúvidas, que foram praticadas omissões ou inexactidões no registo e na declaração a que se referem, respectivamente, as alíneas a) do n.º 2 do artigo 65.º e ⟦c) do n.º 1 do artigo 67.º⟧, procede-se à tributação do ano em causa com base nas operações que o sujeito passivo presumivelmente efectuou, sem ter em conta o disposto no n.º 1 do artigo
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 87.º, n.º 4 cites "c) do n.º 1 do artigo 67.º"; the provision it points at (alínea c)) is repealed.
- **Dates**: citing article 2008-06-20, target article 2025-03-27: target changed after the citing article was last amended.
- **As published**: citing words found in [Código do IVA](https://diariodarepublica.pt/dr/detalhe/decreto-lei/102-2008-449902).
  - Target in [Decreto-Lei n.º 49/2025](https://diariodarepublica.pt/dr/detalhe/decreto-lei/49-2025-912653926): prints `c) (Revogada.)`; repeal clause: "b) A alínea e) do n.º 1, a alínea d) do n.º 3 e o n.º 10 do artigo 29.º, as alíneas d) e e) do n.º 1 e os n.os 3, 4 e 5 do artigo 50.º, o n.º 2 do artigo 65.º e a alínea c) do n.º 1, n.os 6 e 7 do artigo 67.º do Código do IVA;"
- **Formal evidence**: `PtLaw.Data.Civa.repealed_fb2d6bf121` (kernel-checked)
- **Review** (uncertain, 2026-12-15): Código do IVA art. 87.º n.º 4 cites 'c) do n.º 1 do artigo 67.º', after 'alíneas a) do n.º 2 do artigo 65.º'. Printed so in the republication by Decreto-Lei n.º 102/2008 and not amended since. Decreto-Lei n.º 49/2025 repealed alínea c), the yearly declaration of purchases by retailers of the special scheme (art. 17.º b), and 'c) (Revogada.)'). Its art. 18.º n.º 2 makes arts. 65.º and 67.º 'na redação conferida pelo presente decreto-lei' applicable to operations 'realizadas a partir de 1 de julho de 2025', so the earlier wording still governs the operations before that day, the ones art. 87.º n.º 4 serves to assess.

### 25. Artigo 72.º-A, n.º 1 (CIRS)

- **Finding** `F-0062c1fd4d`: potential defect (repealed target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo III > Artigo 72.º-A > n.º 1 (`pt/lei/82-e/2014#b1/art-72-A/n-1`), article wording of 2024-08-07
- **Text**: 1 - Sobre a parte do rendimento coletável de IRS que resulte do englobamento nos termos do artigo 22.º, acrescido dos rendimentos sujeitos às taxas especiais constantes dos ⟦n.os 3, 4, 6 e 10 do artigo 72.º⟧, auferido por sujeitos passivos residentes em território português, que exceda, por sujeito passivo, o valor anual da retribuição mínima mensal garantida, inci
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 72.º-A, n.º 1 cites "n.os 3, 4, 6 e 10 do artigo 72.º"; the provision it points at (n.º 10) is repealed.
- **Dates**: citing article 2024-08-07, target article 2025-12-30: target changed after the citing article was last amended.
- **As published**: citing words found in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085).
  - Target in [Lei n.º 73-A/2025](https://diariodarepublica.pt/dr/detalhe/lei/73-a-2025-993270096): repeal clause: "c) O n.º 19 do artigo 72.º do Código do IRS;"
  - Target in [Lei n.º 82/2023](https://diariodarepublica.pt/dr/detalhe/lei/82-2023-835864042): prints `10 - (Revogado.)`; repeal clause: "b) Os n.os 8 a 12 do artigo 16.º, os n.os 10 e 12 do artigo 72.º, a alínea f) do n.º 1 do artigo 78.º-F, e os n.os 7 e 8 do artigo 81.º do Código do IRS;"; transitional clause: "3 - O disposto nos n.os 8 a 12 do artigo 16.º, no artigo 22.º, nos n.os 10 e 12 do artigo 72.º, dos n.os 4 a 8 do artigo 81.º, no n.º 8 do artigo 99.º e na alínea d) do n.º 1 do artigo 101.º do Código do IRS, na redação anterior à introduzida pela presente lei"
  - Target in [Lei n.º 56/2023](https://diariodarepublica.pt/dr/detalhe/lei/56-2023-222477692): transitional clause: "7 - O disposto nos n.os 2 a 5 do artigo 72.º do Código do IRS, na redação introduzida pela presente lei, aplica-se a novos contratos de arrendamento e respetivas renovações contratuais, bem como às renovações dos contratos de arrendamento em vigor verificadas "
- **Formal evidence**: `PtLaw.Data.Cirs.repealed_0062c1fd4d` (kernel-checked)
- **Review** (uncertain, 2026-12-10): CIRS art. 72.º-A n.º 1 cites n.º 10 of art. 72.º, repealed by Lei n.º 82/2023. That law's transitional rule keeps 'os n.os 10 e 12 do artigo 72.º ... na redação anterior' applicable to taxpayers already registered as non-habitual residents. The other números in the same list (3, 4, 6) exist but art. 72.º has been renumbered several times since this sentence was written.

### 26. Artigo 72.º, n.º 13 (CIRS)

- **Finding** `F-1da97549cd`: potential defect (repealed target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo III > Artigo 72.º > n.º 13 (`pt/lei/82-e/2014#b1/art-72/n-13`), article wording of 2025-12-30
- **Text**: 13 - Os rendimentos previstos nas alíneas c) a f) do n.º 1, com exceção do disposto no número seguinte, nos n.os 2 a 5 e nos ⟦n.os 9, 10 e 12⟧ podem ser englobados por opção dos respetivos titulares residentes em território português.
- **Resolution**: resolved_revoked, method same_article, confidence high. Artigo 72.º, n.º 13 cites "n.os 9, 10 e 12"; the provision it points at (n.º 10) is repealed.
- **Dates**: citing article 2025-12-30, target article 2025-12-30: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Lei n.º 21/2023](https://diariodarepublica.pt/dr/detalhe/lei/21-2023-213498830); [Lei n.º 82/2023](https://diariodarepublica.pt/dr/detalhe/lei/82-2023-835864042) prints the número as `13 - [...]`; [Lei n.º 56/2023](https://diariodarepublica.pt/dr/detalhe/lei/56-2023-222477692) prints the número as `13 - [...]`.
  - Target in [Lei n.º 73-A/2025](https://diariodarepublica.pt/dr/detalhe/lei/73-a-2025-993270096): repeal clause: "c) O n.º 19 do artigo 72.º do Código do IRS;"
  - Target in [Lei n.º 82/2023](https://diariodarepublica.pt/dr/detalhe/lei/82-2023-835864042): prints `10 - (Revogado.)`; repeal clause: "b) Os n.os 8 a 12 do artigo 16.º, os n.os 10 e 12 do artigo 72.º, a alínea f) do n.º 1 do artigo 78.º-F, e os n.os 7 e 8 do artigo 81.º do Código do IRS;"; transitional clause: "3 - O disposto nos n.os 8 a 12 do artigo 16.º, no artigo 22.º, nos n.os 10 e 12 do artigo 72.º, dos n.os 4 a 8 do artigo 81.º, no n.º 8 do artigo 99.º e na alínea d) do n.º 1 do artigo 101.º do Código do IRS, na redação anterior à introduzida pela presente lei"
  - Target in [Lei n.º 56/2023](https://diariodarepublica.pt/dr/detalhe/lei/56-2023-222477692): transitional clause: "7 - O disposto nos n.os 2 a 5 do artigo 72.º do Código do IRS, na redação introduzida pela presente lei, aplica-se a novos contratos de arrendamento e respetivas renovações contratuais, bem como às renovações dos contratos de arrendamento em vigor verificadas "
- **Formal evidence**: `PtLaw.Data.Cirs.repealed_1da97549cd` (kernel-checked)
- **Review** (uncertain, 2026-12-10): CIRS art. 72.º n.º 13 cites n.º 10 of the same article (Lei n.º 21/2023), repealed by Lei n.º 82/2023, which prints '13 - [...]'. The same law keeps n.os 10 and 12 applicable to taxpayers already registered as non-habitual residents.

### 27. Artigo 999.º (CPC)

- **Finding** `F-30559bec94`: potential defect (repealed target)
- **Source**: [Código de Processo Civil - CPC](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2013-34580575), Diploma > Anexo > Livro V > Título XV > Capítulo III > Artigo 999.º (`pt/lei/41/2013#b1/art-999`), article wording of 2013-06-26
- **Text**: Não cabe recurso do convite à alteração dos acordos previstos nos ⟦artigos 1776.º e 1777.º do Código Civil⟧.
- **Resolution**: resolved_revoked, method named_instrument, confidence high. Artigo 999.º cites "artigos 1776.º e 1777.º do Código Civil"; the provision it points at (Artigo 1777.º) is repealed.
- **Dates**: citing article 2013-06-26, target article 2008-10-31: citing article amended on or after the date of the target's current version.
- **DRE repeal note for Artigo 1777.º**: [Decreto-Lei n.º 272/2001](https://diariodarepublica.pt/dr/detalhe/decreto-lei/272-2001-621556), Artigo 21.º, effective 2002-01-01.
- **As published**: citing words found in [Código de Processo Civil](https://diariodarepublica.pt/dr/detalhe/lei/41-2013-497406).
  - Target in [Decreto-Lei n.º 272/2001](https://diariodarepublica.pt/dr/detalhe/decreto-lei/272-2001-621556): repeal clause: "a) O artigo 1777.º do Código Civil;"
- **Formal evidence**: `PtLaw.Data.Cc.repealed_30559bec94` (kernel-checked)
- **Review** (uncertain, 2026-12-10): Código de Processo Civil art. 999.º cites 'artigos 1776.º e 1777.º do Código Civil'. Printed so in Lei n.º 41/2013 and not amended since. Decreto-Lei n.º 272/2001 art. 21.º: 'São revogados: a) O artigo 1777.º do Código Civil', in force from 1 January 2002, twelve years before the code that cites it. Its art. 22.º keeps the earlier rules for cases pending on that date; whether any such case can still exist is not a question of text. DRE's state field still marks art. 1777.º as in force; its amendment note records the repeal. Art. 1776.º remains.

### 28. Artigo 1531.º, n.º 1 (CC)

- **Finding** `F-3a286b1821`: potential defect (repealed target)
- **Source**: [Código Civil - CC](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1966-34509075), Diploma > Anexo > Livro III > Título V > Capítulo III > Artigo 1531.º > n.º 1 (`pt/dec-lei/47344/1966#b1/art-1531/n-1`), article wording of 1966-11-25
- **Text**: 1. Ao pagamento das prestações anuais é aplicável o disposto nos ⟦artigos 1505.º e 1506.º⟧, com as necessárias adaptações.
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 1531.º, n.º 1 cites "artigos 1505.º e 1506.º"; the provision it points at (Artigo 1505.º) is repealed.
- **Dates**: citing article 1966-11-25, target article 1976-04-02: target changed after the citing article was last amended.
- **As published**: citing words found in [Código Civil](https://diariodarepublica.pt/dr/detalhe/decreto-lei/47344-1966-477358).
- **Formal evidence**: `PtLaw.Data.Cc.repealed_3a286b1821` (kernel-checked)
- **Review** (uncertain, 2026-12-10): Código Civil art. 1531.º n.º 1 (direito de superfície) cites 'artigos 1505.º e 1506.º'. Printed so in the Código Civil of 1966 and never amended. Art. 1505.º belongs to the chapter on enfiteuse. Decreto-Lei n.º 195-A/76 (art. 1.º: 'É abolida a enfiteuse a que se acham sujeitos os prédios rústicos') and Decreto-Lei n.º 233/76 (art. 1.º: 'É extinta a enfiteuse relativa a prédios urbanos'; 'Deixa de ser admissível a enfiteuse') abolished it without naming the articles and without a repeal clause. DRE's amendment notes record the article as repealed by those acts; its state field says in force. Whether the rule on the time and place of payment still applies to the direito de superfície through this citation is a legal question.

### 29. Artigo 81.º, n.º 10 (CIRS)

- **Finding** `F-494664459c`: potential defect (repealed target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo IV > Artigo 81.º > n.º 10 (`pt/lei/82-e/2014#b1/art-81/n-10`), article wording of 2023-12-29
- **Text**: …eliminar a dupla tributação celebrada por Portugal, seja aplicado o método do crédito de imposto no Estado da fonte não beneficiam do direito a crédito de imposto por dupla tributação jurídica internacional previsto nos ⟦n.os 1 e 8⟧.
- **Resolution**: resolved_revoked, method same_article, confidence high. Artigo 81.º, n.º 10 cites "n.os 1 e 8"; the provision it points at (n.º 8) is repealed.
- **Dates**: citing article 2023-12-29, target article 2023-12-29: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Lei n.º 2/2020](https://diariodarepublica.pt/dr/detalhe/lei/2-2020-130893436); [Lei n.º 82/2023](https://diariodarepublica.pt/dr/detalhe/lei/82-2023-835864042) prints the número as `10 - [...]`.
  - Target in [Lei n.º 82/2023](https://diariodarepublica.pt/dr/detalhe/lei/82-2023-835864042): prints `8 - (Revogado.)`; repeal clause: "b) Os n.os 8 a 12 do artigo 16.º, os n.os 10 e 12 do artigo 72.º, a alínea f) do n.º 1 do artigo 78.º-F, e os n.os 7 e 8 do artigo 81.º do Código do IRS;"; transitional clause: "3 - O disposto nos n.os 8 a 12 do artigo 16.º, no artigo 22.º, nos n.os 10 e 12 do artigo 72.º, dos n.os 4 a 8 do artigo 81.º, no n.º 8 do artigo 99.º e na alínea d) do n.º 1 do artigo 101.º do Código do IRS, na redação anterior à introduzida pela presente lei"
  - Target in [Lei n.º 2/2020](https://diariodarepublica.pt/dr/detalhe/lei/2-2020-130893436): repeal clause: "É revogado o n.º 6 do artigo 81.º do Código do IRS, na sua redação atual."; transitional clause: "2 - O disposto nos artigos 22.º, 72.º e 81.º do Código do IRS na redação anterior à introduzida pela presente lei continua a ser aplicável enquanto não estiver esgotado o período a que se referem os n.os 9 a 12 do artigo 16.º do Código do IRS, relativamente ao"
- **Formal evidence**: `PtLaw.Data.Cirs.repealed_494664459c` (kernel-checked)
- **Review** (uncertain, 2026-12-10): CIRS art. 81.º n.º 10 cites n.º 8 of the same article (Lei n.º 2/2020), repealed by Lei n.º 82/2023, which prints '10 - [...]' and keeps 'os n.os 4 a 8 do artigo 81.º ... na redação anterior' applicable to taxpayers already registered as non-habitual residents.

### 30. Artigo 72.º, n.º 13 (CIRS)

- **Finding** `F-5694c3d251`: potential defect (repealed target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo III > Artigo 72.º > n.º 13 (`pt/lei/82-e/2014#b1/art-72/n-13`), article wording of 2025-12-30
- **Text**: 13 - Os rendimentos previstos nas alíneas c) a f) do n.º 1, com exceção do disposto no número seguinte, nos n.os 2 a 5 e nos ⟦n.os 9, 10 e 12⟧ podem ser englobados por opção dos respetivos titulares residentes em território português.
- **Resolution**: resolved_revoked, method same_article, confidence high. Artigo 72.º, n.º 13 cites "n.os 9, 10 e 12"; the provision it points at (n.º 12) is repealed.
- **Dates**: citing article 2025-12-30, target article 2025-12-30: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Lei n.º 21/2023](https://diariodarepublica.pt/dr/detalhe/lei/21-2023-213498830); [Lei n.º 82/2023](https://diariodarepublica.pt/dr/detalhe/lei/82-2023-835864042) prints the número as `13 - [...]`; [Lei n.º 56/2023](https://diariodarepublica.pt/dr/detalhe/lei/56-2023-222477692) prints the número as `13 - [...]`.
  - Target in [Lei n.º 73-A/2025](https://diariodarepublica.pt/dr/detalhe/lei/73-a-2025-993270096): repeal clause: "c) O n.º 19 do artigo 72.º do Código do IRS;"
  - Target in [Lei n.º 82/2023](https://diariodarepublica.pt/dr/detalhe/lei/82-2023-835864042): prints `12 - (Revogado.)`; repeal clause: "b) Os n.os 8 a 12 do artigo 16.º, os n.os 10 e 12 do artigo 72.º, a alínea f) do n.º 1 do artigo 78.º-F, e os n.os 7 e 8 do artigo 81.º do Código do IRS;"; transitional clause: "3 - O disposto nos n.os 8 a 12 do artigo 16.º, no artigo 22.º, nos n.os 10 e 12 do artigo 72.º, dos n.os 4 a 8 do artigo 81.º, no n.º 8 do artigo 99.º e na alínea d) do n.º 1 do artigo 101.º do Código do IRS, na redação anterior à introduzida pela presente lei"
  - Target in [Lei n.º 56/2023](https://diariodarepublica.pt/dr/detalhe/lei/56-2023-222477692): transitional clause: "7 - O disposto nos n.os 2 a 5 do artigo 72.º do Código do IRS, na redação introduzida pela presente lei, aplica-se a novos contratos de arrendamento e respetivas renovações contratuais, bem como às renovações dos contratos de arrendamento em vigor verificadas "
- **Formal evidence**: `PtLaw.Data.Cirs.repealed_5694c3d251` (kernel-checked)
- **Review** (uncertain, 2026-12-10): CIRS art. 72.º n.º 13 cites n.º 12 of the same article. Same situation as n.º 10: repealed by Lei n.º 82/2023 and kept applicable by its transitional rule.

### 31. Artigo 90.º, n.º 9 (CIRC)

- **Finding** `F-848a2a8a6b`: potential defect (repealed target)
- **Source**: [Código do Imposto sobre o Rendimento das Pessoas Coletivas - CIRC](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-64205634), Diploma > Anexo > Capítulo V > Artigo 90.º > n.º 9 (`pt/lei/2/2014#b1/art-90/n-9`), article wording of 2022-06-27
- **Text**: 9 - Das deduções efetuadas nos termos das ⟦alíneas a) a d) do n.º 2⟧ não pode resultar valor negativo.
- **Resolution**: resolved_revoked, method same_article, confidence high. Artigo 90.º, n.º 9 cites "alíneas a) a d) do n.º 2"; the provision it points at (alínea d)) is repealed.
- **Dates**: citing article 2022-06-27, target article 2022-06-27: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Código do Imposto sobre o Rendimento das Pessoas Coletivas](https://diariodarepublica.pt/dr/detalhe/lei/2-2014-571007); [Lei n.º 12/2022](https://diariodarepublica.pt/dr/detalhe/lei/12-2022-185224662) prints the número as `9 - ...`; [Lei n.º 114/2017](https://diariodarepublica.pt/dr/detalhe/lei/114-2017-114425586) prints the número as `9 - ...`.
  - Target in [Lei n.º 12/2022](https://diariodarepublica.pt/dr/detalhe/lei/12-2022-185224662): prints `d) (Revogada.)`; repeal clause: "c) A subalínea 1) da alínea b) do n.º 1 e a alínea d) do n.º 2 do artigo 90.º, o artigo 93.º, o n.º 2 e as alíneas b) e c) do n.º 3 do artigo 102.º e o artigo 106.º do Código do IRC;"; transitional clause: "a) A revogação é aplicável a partir, inclusive, dos períodos de tributação que se iniciem em ou após 1 de janeiro de 2022;"
  - Target in [Lei n.º 114/2017](https://diariodarepublica.pt/dr/detalhe/lei/114-2017-114425586): repeal clause: "É revogada a alínea c) do n.º 1 do artigo 90.º do Código do IRC."
  - Target in [Lei n.º 82-C/2014](https://diariodarepublica.pt/dr/detalhe/lei/82-c-2014-66022083): repeal clause: "São revogados o n.º 4 do artigo 28.º-C, a alínea d) do n.º 3 do artigo 75.º e o n.º 7 do artigo 90.º do Código do IRC."
- **Formal evidence**: `PtLaw.Data.Circ.repealed_848a2a8a6b` (kernel-checked)
- **Review** (uncertain, 2026-12-10): Código do IRC art. 90.º n.º 9 cites 'alíneas a) a d) do n.º 2'. Lei n.º 12/2022 repealed alínea d) but art. 329.º n.º 2 b) keeps the repealed provisions (other than art. 106.º) 'em vigor até à cessação da produção dos respetivos efeitos'.

### 32. Artigo 78.º, n.º 6 (Código do Imposto sobre o Valor Acrescentado)

- **Finding** `F-8904c51fbd`: potential defect (repealed target)
- **Source**: [Código do IVA - Código do Imposto sobre o Valor Acrescentado](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2008-34500675), Diploma > Anexo IV > Capítulo V > Secção V > Artigo 78.º > n.º 6 (`pt/dec-lei/102/2008#b1/art-78/n-6`), article wording of 2014-12-31
- **Text**: 6 - A correcção de erros materiais ou de cálculo no registo a que se referem os artigos 44.º a 51.º e 65.º, nas declarações mencionadas no artigo 41.º e nas guias ou declarações mencionadas nas ⟦alíneas b) e c) do n.º 1 do artigo 67.º⟧ é facultativa quando resultar imposto a favor do sujeito passivo, mas só pode ser efectuada no prazo de dois anos, que, no caso do exercício do direito à deduç
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 78.º, n.º 6 cites "alíneas b) e c) do n.º 1 do artigo 67.º"; the provision it points at (alínea c)) is repealed.
- **Dates**: citing article 2014-12-31, target article 2025-03-27: target changed after the citing article was last amended.
- **As published**: citing words found in [Código do IVA](https://diariodarepublica.pt/dr/detalhe/decreto-lei/102-2008-449902); [Lei n.º 82-B/2014](https://diariodarepublica.pt/dr/detalhe/lei/82-b-2014-66016527) prints the número as `6 - ...`; [Lei n.º 66-B/2012](https://diariodarepublica.pt/dr/detalhe/lei/66-b-2012-632448) prints the número as `6 - ...`; [Decreto-Lei n.º 197/2012](https://diariodarepublica.pt/dr/detalhe/decreto-lei/197-2012-174548) prints the número as `6 - ...`.
  - Target in [Decreto-Lei n.º 49/2025](https://diariodarepublica.pt/dr/detalhe/decreto-lei/49-2025-912653926): prints `c) (Revogada.)`; repeal clause: "b) A alínea e) do n.º 1, a alínea d) do n.º 3 e o n.º 10 do artigo 29.º, as alíneas d) e e) do n.º 1 e os n.os 3, 4 e 5 do artigo 50.º, o n.º 2 do artigo 65.º e a alínea c) do n.º 1, n.os 6 e 7 do artigo 67.º do Código do IVA;"
- **Formal evidence**: `PtLaw.Data.Civa.repealed_8904c51fbd` (kernel-checked)
- **Review** (uncertain, 2026-12-15): Código do IVA art. 78.º n.º 6 cites 'alíneas b) e c) do n.º 1 do artigo 67.º'. Printed so in the republication by Decreto-Lei n.º 102/2008; five later acts print n.º 6 as unchanged. Decreto-Lei n.º 49/2025 repealed alínea c) (art. 17.º b), and 'c) (Revogada.)'). Alínea b) remains. Its art. 18.º n.º 2 makes arts. 65.º and 67.º 'na redação conferida pelo presente decreto-lei' applicable to operations 'realizadas a partir de 1 de julho de 2025', so the earlier wording still governs the operations before that day, and art. 78.º n.º 6 lets errors in their declarations be corrected for two years. Recorded as confirmed until 2026-12-15, when the transitional rule was read.

### 33. Artigo 101.º-B, n.º 4 (CIRS)

- **Finding** `F-d1009dbe49`: potential defect (repealed target)
- **Source**: [Código do IRS - Imposto sobre o Rendimento das Pessoas Singulares - CIRS](https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2014-70048167), Diploma > Anexo > Capítulo V > Artigo 101.º-B > n.º 4 (`pt/lei/82-e/2014#b1/art-101-B/n-4`), article wording of 2025-03-27
- **Text**: 4 - Não obstante o disposto na alínea b) do n.º 1 do artigo 71.º, nas situações previstas nos ⟦n.os 4 a 6 do artigo 81.º⟧, os rendimentos a que se aplicar o método de isenção estão dispensados de retenção na fonte.
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 101.º-B, n.º 4 cites "n.os 4 a 6 do artigo 81.º"; the provision it points at (n.º 6) is repealed.
- **Dates**: citing article 2025-03-27, target article 2023-12-29: citing article amended on or after the date of the target's current version.
- **As published**: citing words found in [Código do IRS](https://diariodarepublica.pt/dr/detalhe/lei/82-e-2014-66022085); [Decreto-Lei n.º 49/2025](https://diariodarepublica.pt/dr/detalhe/decreto-lei/49-2025-912653926) prints the número as `4 - [...]`; [Lei n.º 24-D/2022](https://diariodarepublica.pt/dr/detalhe/lei/24-d-2022-205557192) prints the número as `4 - ...`.
  - Target in [Lei n.º 82/2023](https://diariodarepublica.pt/dr/detalhe/lei/82-2023-835864042): repeal clause: "b) Os n.os 8 a 12 do artigo 16.º, os n.os 10 e 12 do artigo 72.º, a alínea f) do n.º 1 do artigo 78.º-F, e os n.os 7 e 8 do artigo 81.º do Código do IRS;"; transitional clause: "3 - O disposto nos n.os 8 a 12 do artigo 16.º, no artigo 22.º, nos n.os 10 e 12 do artigo 72.º, dos n.os 4 a 8 do artigo 81.º, no n.º 8 do artigo 99.º e na alínea d) do n.º 1 do artigo 101.º do Código do IRS, na redação anterior à introduzida pela presente lei"
  - Target in [Lei n.º 2/2020](https://diariodarepublica.pt/dr/detalhe/lei/2-2020-130893436): prints `6 - (Revogado.)`; repeal clause: "É revogado o n.º 6 do artigo 81.º do Código do IRS, na sua redação atual."; transitional clause: "2 - O disposto nos artigos 22.º, 72.º e 81.º do Código do IRS na redação anterior à introduzida pela presente lei continua a ser aplicável enquanto não estiver esgotado o período a que se referem os n.os 9 a 12 do artigo 16.º do Código do IRS, relativamente ao"
- **Formal evidence**: `PtLaw.Data.Cirs.repealed_d1009dbe49` (kernel-checked)
- **Review** (uncertain, 2026-12-10): CIRS art. 101.º-B n.º 4 cites 'n.os 4 a 6 do artigo 81.º'. Lei n.º 2/2020 repealed n.º 6 and keeps arts. 22.º, 72.º and 81.º 'na redação anterior' applicable to existing non-habitual residents.

### 34. Artigo 1531.º, n.º 1 (CC)

- **Finding** `F-ecf88700db`: potential defect (repealed target)
- **Source**: [Código Civil - CC](https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1966-34509075), Diploma > Anexo > Livro III > Título V > Capítulo III > Artigo 1531.º > n.º 1 (`pt/dec-lei/47344/1966#b1/art-1531/n-1`), article wording of 1966-11-25
- **Text**: 1. Ao pagamento das prestações anuais é aplicável o disposto nos ⟦artigos 1505.º e 1506.º⟧, com as necessárias adaptações.
- **Resolution**: resolved_revoked, method implicit_same_instrument, confidence high. Artigo 1531.º, n.º 1 cites "artigos 1505.º e 1506.º"; the provision it points at (Artigo 1506.º) is repealed.
- **Dates**: citing article 1966-11-25, target article 1976-04-02: target changed after the citing article was last amended.
- **As published**: citing words found in [Código Civil](https://diariodarepublica.pt/dr/detalhe/decreto-lei/47344-1966-477358).
- **Formal evidence**: `PtLaw.Data.Cc.repealed_ecf88700db` (kernel-checked)
- **Review** (uncertain, 2026-12-10): Código Civil art. 1531.º n.º 1 cites 'artigos 1505.º e 1506.º'. Same situation as art. 1505.º: art. 1506.º (solidarity of several senhorios or enfiteutas) is recorded by DRE as repealed by Decreto-Lei n.º 195-A/76 and Decreto-Lei n.º 233/76, which abolish enfiteuse without naming the article.

## Other results

Data anomalies in the source (not defects of the law):

| Rule | Count |
|---|---:|
| identifier format | 154 |
| status note conflict | 98 |
| status text conflict | 31 |
| entry into force before version | 14 |
| structure anomaly | 11 |
| not yet in force | 9 |
| duplicate unit | 1 |
| malformed eli | 1 |
| unreadable article label | 1 |

Circular references: 90 pairs of articles cite each other and the largest strongly connected component of the article graph has 92 articles. Mutual citation is ordinary drafting; these are measurements, not defects.

References affected by amendments: 1,560 resolved references point at an article whose current wording is newer than the citing article's. Most are harmless; they are the place to look for citations that still resolve but no longer mean what they did.

Repeals already published: 0 resolved references point at a provision that is in force on 2026-12-10 and whose repeal takes effect later. They are right today and will cite a repealed provision from that day on.

## Limitations

- The text analysed is DRE's consolidated text, an editorial product of INCM that has no legal value (Decreto-Lei n.º 83/2016, art. 2.º). An error in the consolidation shows up here as an error in the law. Each defect below was therefore compared with the acts as published.
- Nine instruments out of the consolidated diplomas DRE lists. A reference to anything else is reported as external or as missing source data, never as broken.
- Números, alíneas and subalíneas are cut out of each article's text by a parser, because DRE stores articles whole. Articles where the cut looked unreliable are excluded from missing-target findings.
- References are found by a hand-written grammar. Citations inside quoted amending text, open sets ('e seguintes', 'artigos anteriores') and forms the grammar does not know are reported as unsupported, not resolved. A citation the grammar does not see at all is not counted anywhere.
- A reference that resolves is not thereby correct: a citation that points at an existing but wrong provision is invisible to structural analysis.
- 'Repealed target' is a statement about text. Repealing acts often keep a repealed rule applicable to earlier facts; where the cross-check found such a clause, the finding stays a potential defect.
- The snapshot contains wordings already published but not yet in force on the snapshot date; they are listed under data anomalies.
- Whether an article is repealed comes from DRE's state field and, where the two disagree, from DRE's amendment notes: an article whose latest note is a repeal already in effect is treated as repealed, and one whose repeal takes effect after the snapshot date as in force. Both cases are listed under data anomalies.
- The cross-check and its verdicts were made by an AI agent reading official texts. No lawyer has reviewed them.
- Lean proves properties of the encoded dataset (existence, absence, status, uniqueness of identifiers). It does not prove that the dataset matches the Diário da República, nor that the reference parser read the sentence correctly.

Every finding, with its evidence, is in `findings.jsonl.gz` next to this file. To reproduce, see the README.
