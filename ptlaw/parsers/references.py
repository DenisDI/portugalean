"""Find legislative references in Portuguese legal text. Deterministic, no AI.

Portuguese law cites from the small to the large,

    alínea b) do n.º 3 do artigo 15.º do Código do Trabalho

or, in newer drafting, from the large to the small,

    artigo 15.º, n.º 3, alínea b)

and leaves out whatever the context supplies ("n.º 2" means n.º 2 of this
article; "artigo anterior" the article before this one).

The work is split in two:

1. ``tokenize`` finds the atoms: article lists, número lists, alínea lists,
   relative forms ("número anterior") and mentions of instruments (codes, numbered
   acts, EU acts, "presente Código", "mesmo diploma").
2. ``build_citations`` joins atoms into chains using the words between them
   ("do", "da", ","), and records what was *not* said, so that the resolver can
   decide whether context may fill it in.

Nothing is resolved here. This module never looks at the corpus; it only reports
what the text says, with character offsets into the text it was given.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from ptlaw.parsers import eurlex

# --------------------------------------------------------------------- atoms

_ORD = r"(?:\.\s?[ºo°]|[º°])"
# "artigos 230.º-EEEE a 230.º-IIII" (Portaria 86/2026/1, art. 2.º).
# Short suffixes include the Latin ordinals of treaties, as in "artigo
# 6.º-ter da Convenção da União de Paris" (Código da Propriedade Industrial, art. 231.º).
_SUFFIX = r"(?:-(?:[A-Za-z]{1,3}|(?-i:[A-Z]{4}))(?![A-Za-zÀ-ÿ]))"
# "artigo 3.º -B" (Lei n.º 77/2017, annex, art. 3.º-A) and "artigo 121.º- L"
# (Lei n.º 23/2007, art. 121.º-I). A heading can also start "Artigo 5.º - A presente lei".
# Require capitals and a citation boundary for the spaced spelling.
_SPACED_SUFFIX = (
    r"(?-i:(?:[^\S\r\n]+-[^\S\r\n]*|-[^\S\r\n]+)[A-Z]{1,3})"
    r"(?=[^\S\r\n]*(?:$|[,.;:)»\]]|<br\b)"
    r"|\s+(?:d[ao]s?|de|d(?:est|ess|aquel)[ea]|n[oa]s?|e|em|ou|a|até|aditad[oa]s?)\b)"
)
_ARTNUM = rf"\d{{1,4}}{_ORD}(?:{_SUFFIX}|{_SPACED_SUFFIX})?"
_SPACED_ARTICLE = rf"\d{{1,4}}{_ORD}{_SPACED_SUFFIX}"
# "referido artigo 67.º" (CIRC 75.º-A) and "citado artigo 11 .º" (DL 121/2002,
# art. 24.º). A bare digit can start the next paragraph, or a decimal label.
_PRINTED_ORDINAL = (
    rf"\d{{1,4}}(?:[^\S\r\n]*\.(?:[^\S\r\n]?[º°]|(?-i:o))|[º°])"
    rf"(?:{_SUFFIX}|{_SPACED_SUFFIX})?(?![\w/-]|\.\d)"
)
_PRINTED_ARTICLE = re.compile(rf"[^\S\r\n]+(?P<number>{_PRINTED_ORDINAL})", re.IGNORECASE)
# In a list every further element must carry the ordinal mark, or a bare number
# after "e" would be swallowed ("artigo 5.º e 30 dias").
_LIST_SEP = r"(?:\s*,\s*(?:e\s+|ou\s+)?|\s+e\s+|\s+ou\s+|\s+a\s+|\s+até\s+(?:ao\s+)?)"
_ARTICLE_CONTINUATION = re.compile(
    rf"{_LIST_SEP}(?:\d{{1,4}}[^\S\r\n]*{_ORD}|seg(?:uintes\b|s?\.))"
    r"|\s*\((?-i:[A-Z]{2,})\)"
    r"|\s+d[ao]s?\s+(?:referid|citad|mesm)[oa]s?\s+(?-i:[A-Z]{2,})\b",
    re.IGNORECASE,
)
_DASH = r"[-\u2010-\u2015\u2212]"
# Detect a long suffix left outside the match. With a space or a different
# dash require an ordinal and capitals or an isolated label.
# "Artigo 4 - XVII, XXI" (DL 375/1974, art. 18.º) and "Artigo 5.º - Objetivos"
# are headings.
_UNREAD_SUFFIX = re.compile(
    rf"-[A-Za-z]{{4}}|(?<=[º°oO])[^\S\r\n]*{_DASH}[^\S\r\n]*(?:[A-Z]{{4}}|[a-z]{{4}}(?=$|[,.;:)»]))"
)
_ORDINAL_ITEM = re.compile(
    rf"(?<!\d){_PRINTED_ORDINAL}(?![^\S\r\n]*/\d|\s*{_DASH}\s*[a-z]|\s+(?:bis|ter|quater)\b)",
    re.IGNORECASE,
)

# Keep the digit in "519-F2/79" with the act number (Decreto-Lei n.º 116/2008, artigo 27.º).
_ACT_SUFFIX = r"-[A-Z]{1,2}\d*"

# "no artigo n.º 68.º, n.º 5 do RRC" (Diretiva n.º 3/2026, art. 10.º, n.º 2),
# "nos artigos n.os 219.º a 225.º" (Decreto-Lei n.º 86-A/2010, annex, art. 217.º, alínea a)),
# "artigo n.º 14 do Decreto Legislativo Regional n.º 3/2015/A".
# Exclude "artigo n.º 1 do artigo 63.º" (Decreto-Lei n.º 102-D/2020, annex, art. 90.º;
# Decreto-Lei n.º 152-D/2017, art. 90.º), where "n.º 1" belongs to the following article.
_ART = re.compile(
    rf"\b(?P<head>artigos?|arts?\.(?:\s?[ºo°]s?)?)\s+(?:n\.\s?[ºo°]s?\s+(?!\d{{1,4}}\s+d[oa]s?\s+(?:artigos?\b|arts?\.)))?"
    rf"(?P<list>(?:{_ARTNUM}|\d{{1,4}}(?![\d/]|\.\d|(?:{_SUFFIX}|{_ACT_SUFFIX})/){_SUFFIX}?)(?:{_LIST_SEP}{_ARTNUM})*)"
    rf"(?P<open>\s+e\s+seguintes)?",
    re.IGNORECASE,
)
_ART_UNICO = re.compile(r"\bartigo\s+único\b", re.IGNORECASE)

# Not a número: "n.º 35/2014" (an act), "n.os 22-A/2007" (acts in a plural list: "Leis
# n.os 22-A/2007, de 29 de Junho, 66-A/2007 ..."), "n.º 7.3" (a decimal label: "ação n.º 7.3").
# "artigos 90.º, n.º 1, e 90.º- B": leave the entire next article for the
# plural head, even when a space separates its ordinal and its suffix.
_NUMVAL = rf"(?!{_SPACED_ARTICLE})\d{{1,3}}(?:\.[ºo°])?\)?(?![\d/]|{_ACT_SUFFIX}\b|\.\d|\s?\d{{3}}\b)"
# A noun right before "n.º" owns the number: "2.ª série, n.º 43", "medida n.º 7", "verba
# n.º 26 da Tabela", "declaração modelo n.º 3", "Decretos-Leis n.os 93-A/76", "Eixo
# prioritário n.º 1", "Diário do Governo, n.º 122". Every word here was read in a sentence
# of the consolidated corpus where the number was not a número of an article.
_NUMBER_OWNERS = re.compile(
    r"(?:\b(?:leis?|decretos?(?:-leis?)?|portarias?|despachos?|avisos?|regulamentar(?:es)?|normativos?|ministros|"
    r"república|governo|rec?tificação|orgânica|regulamentos?|resoluç(?:ão|ões)|recomendaç(?:ão|ões)|série|"
    r"(?:sub)?a[cç]{1,2}(?:ão|ões)|medidas?|verbas?|modelos?|oficial|tabelas?|anexos?|mapas?|quadros?|(?:sub)?programas?|"
    r"prioritário|área|operaç(?:ão|ões)|exemplar|acta|ata|baliza|internacional|contabilidade|contabilísticas?|"
    r"fitossanitárias|regional|processos?|ofícios?|circular(?:es)?|normas?|dire[c]?triz(?:es)?|"
    # "a sul com a estrada nacional n.º 119" (Decreto-Lei n.º 151/94, art. 1.º); "continuando pela
    # estrada municipal n.º 540"; "O boné de pala do padrão n.º 2 é idêntico ao descrito no artigo
    # 55.º" and "conforme figura n.º 178" (Portaria n.º 1445-A/95, arts. 56.º and 187.º)
    r"estradas?\s+(?:nacional|nacionais|municipal|municipais)|padr(?:ão|ões)|figuras?|"
    # "Uniforme n.º 1 ou uniforme de representação"; "A ficha n.º 1 ao pessoal técnico superior";
    # "as condições da publicação n.º 16, 2.ª edição, do Comité"; "respectivo apêndice n.º 1";
    # "No que se refere ao ensaio n.º 1"; "dos contingentes n.os 1 a 5 e 10 a 14 referidos no anexo
    # IV"; "o painel n.º 1 indica se a via está «aberta»"; "nas normas portuguesas n.os 776, 777";
    # "aos níveis remuneratórios n.os 79, 68, 47 e 39 da tabela remuneratória única"; "Nas fichas de
    # notação n.os 1, 2, 3 e 4"; "definida a sul pela bóia n.º 1"; "anexo n.º 16, volume n.º 1, parte
    # II"; "no saco n.º 1 e no saco n.º 2"; "partes pertencentes ao grupo n.º 1"
    r"uniformes?|fichas?|publicaç(?:ão|ões)|apêndices?|ensaios?|contingentes?|painel|painéis|portuguesas?|"
    r"remuneratórios?|notação|bóias?|volumes?|sacos?|grupos?)|ONU|NIMF)[\s,(«]*$",
    re.IGNORECASE,
)
# A name right before "n.º" owns the number too: "O Regimento de Infantaria n.º 14" (Decreto
# Regulamentar n.º 11/2015, art. 59.º), "na Base Aérea n.º 4", "do Regulamento UNECE n.º 48",
# "(Convenção n.º 188)", "sito na Rua da Junqueira, n.os 20 a 40", "publicado no Boletim do
# Trabalho e Emprego, n.º 22", "(JO, n.º 140, de 8.6.1977". Not the words that open a sentence
# about a número ("O n.º 1 não é aplicável", "[Anterior n.º 5]", "(Antigo n.º 2.)"), not a
# roman numeral ("anexo I, n.º 3", which stays ambiguous), not the letter of an article
# ("nos artigos 90.º, n.º 1, 90.º-A, n.º 1, e 90.º-B, n.º 2"), and not the act an article was
# just said to belong to ("decorrente do artigo 41.º do RJOC, n.os 1, 4 e 5").
_NAME_BEFORE_NUMBER = re.compile(
    r"(?<![\wÀ-ÿ.\-])(?!(?:Os?|As?|N[oa]s?|Aos?|D[oa]s?|Pel[oa]s?|E|Ou|Anterior(?:es)?|Antigos?|Ac?tua(?:l|is)|Novos?|[IVXLCDM]+)[\s,(«]*$)"
    r"[A-ZÀ-Ý][\wÀ-ÿ-]*[\s,(«]*$"
)
# The name rule skips the Roman numeral in "Avenida João XXI, n.º 63" (Decreto-Lei
# n.º 43-B/2024, art. 16.º) and cannot see past "até ao" in the boundary description
# "Rua do Dr. Azevedo Neves até ao n.º 90" (Lei n.º 37/97, art. 4.º).
_STREET_BEFORE_NUMBER = re.compile(
    r"\b(?:Rua|Avenida)(?:\s+(?:d[aeo]s?|e|[A-ZÀ-Ý][\w-]*\.?))+(?:,\s*|\s+até\s+ao\s+)$"
)
# In "artigo 23.º- B, n.º 3" the B belongs to the article. Its plural
# head may be several list items away.
_SPACED_ARTICLE_END = re.compile(rf"{_SPACED_ARTICLE}[\s,]*$")
_ARTICLE_OF_A_NAME = re.compile(
    rf"\bart(?:igos?|s?\.)\s+(?:{_ARTNUM}|[\d.ºo°\-A-Z]+)\s+d[aeo]s?\s+[^,;.]{{1,40}},\s*$", re.IGNORECASE
)
# A número of an article is a citation whatever stands before it: "«ANEXO 7 Bancos (N.º 7 do
# artigo 4.º, n.º 3 do artigo 55.º" (Resolução da Assembleia da República n.º 22/85).
_OF_AN_ARTICLE = re.compile(r"\s*,?\s*d[eo]s?\s+art(?:igos?|s?\.)\s", re.IGNORECASE)
# The labels of a list that began with an owned number: "dos padrões n.º 1: fita com 0,040 m de
# largura e quatro cordões; n.º 2: fita com 0,016 m de largura e dois cordões; n.º 3: fita ..."
# (Portaria n.º 1445-A/95, art. 175.º).
_NEXT_LABEL = re.compile(r"[^.\n]{0,120}[;,]\s*(?:e\s+)?")
# An alínea of a numbered technical norm: "nos termos das normas JAR-OPS 1.340, alínea d), e
# 3.340, alíneas b) e d)" (Decreto-Lei n.º 289/2003, art. 21.º).
_NORM_NUMBER = re.compile(r"\b\d{1,2}\.\d{2,4},\s*$")
# An entry in a register: "inscrito no livro modelo n.º 26 da 1.ª Repartição de Finanças de Castelo
# Branco sob o n.º 85" (Decreto-Lei n.º 151/94, art. 1.º), "descrito sob o n.º 43 do livro modelo
# n.º 26" (Decreto-Lei n.º 62/93, art. 1.º). Not "as licenças indicadas sob os n.os 1), 2) ... da
# alínea ss) do n.º 1 do artigo 10.º" (Decreto-Lei n.º 265/72, art. 244.º), which cites.
_REGISTER_ENTRY = re.compile(r"\b(?:descrit|inscrit|registad)[oa]s?\b[^;]{0,400}\bsob\s+os?\s*$", re.IGNORECASE)
# "inscrito na matriz predial urbana da freguesia de Alcântara sob o artigo n.º 452"
# (Decreto-Lei n.º 20/2012, art. 12.º): the register entry itself is called an artigo.
_MATRIZ_ENTRY = re.compile(r"\bmatriz\s+predial\b[^;]{0,120}\bsob\s+o\s+artigo\s+$", re.IGNORECASE)
_ORDINAL_NUMBER = re.compile(r"\d+\.[ºo°]")
_SUFFIXED_ARTICLE = re.compile(rf"\d{{1,4}}{_ORD}{_SUFFIX}")
_SAME_PROVISION = re.compile(r"(?:\s*,\s*|\s+)(?:(?:amb[oa]s|tod[oa]s)\s+)?do\s+mesmo\s+preceito\b", re.IGNORECASE)
# Portaria 57/2015, art. 4.º: "n.os 2, 3 e 3-A do mesmo preceito".
# Only this explicit owner distinguishes 3-A here from the start of an act number.
_QUALIFIED_NUM = r"\d{1,3}(?:-[A-Za-z])?"
# Portaria 218/2014, art. 9.º: "nº 2 do mesmo artigo 5º". A bare nº
# can also number an act or an address. Require the article in this form.
_SHORT_NUM = rf"nº(?=\s+\d{{1,3}}\s+do\s+(?:mesmo|referido)\s+artigo[^\S\r\n]+{_PRINTED_ORDINAL})"
# DRE places the space inside the superscript (Decreto-Lei n.º 108/2026, annex,
# art. 6.º), after it or in a second tag (Lei n.º 41/2024, annex, art. 7.º).
# Match the abbreviation in place so offsets still refer to the original text.
_NUM = re.compile(
    rf"(?<![A-Za-zÀ-ÿ])(?:(?P<head>n\.\s?[ºo°]s?|números?|{_SHORT_NUM})\s+"
    r"|(?P<sup>n\.\s?<sup>\s*[ºo°]s\s*</sup>(?:\s*<sup>\s+</sup>)?)\s*)"
    rf"(?:(?P<qualified>{_QUALIFIED_NUM}(?:{_LIST_SEP}{_QUALIFIED_NUM})*)(?={_SAME_PROVISION.pattern})|"
    rf"(?P<list>{_NUMVAL}(?:{_LIST_SEP}{_NUMVAL})*))(?P<open>\s+e\s+seguintes)?",
    re.IGNORECASE,
)
# Numbers of a table or annex, or a list ending in "13.º e os anexos iv e v
# do Decreto ..." (DRR n.º 26/2024/M, art. 26.º). Reading the intervening
# superscript alone would make 13.º look like a local article.
_OTHER_NUMBERING = re.compile(
    r"\s*,?\s*(?:d[oa]s?\s+(?:anexos?|secç(?:ão|ões)|quadros?|cláusulas?|tabelas?)|(?:e|ou)\s+(?:os?\s+)?anexos?)\b",
    re.IGNORECASE,
)

_ALVAL = r"[a-z]{1,2}\)"
_AL = re.compile(
    rf"\b(?P<head>alíneas?)\s+(?P<list>{_ALVAL}(?:{_LIST_SEP}{_ALVAL})*)(?P<open>\s+e\s+seguintes)?", re.IGNORECASE
)
_SUBVAL = r"(?:[ivxl]{1,6}|\d{1,2})\)"
_SUB = re.compile(rf"\b(?P<head>subalíneas?)\s+(?P<list>{_SUBVAL}(?:{_LIST_SEP}{_SUBVAL})*)", re.IGNORECASE)

# Between two explicit parents, the second list need not repeat "alíneas"
# (CIVA art. 87.º n.º 4: "alíneas a) do n.º 2 do artigo 65.º e c) do n.º 1 do artigo 67.º").
_NEXT_GROUP = r"(?:\s*,\s*(?:(?:e|ou)\s+)?|\s+(?:e|ou)\s+)"
_CONTINUATION = {
    "alinea": re.compile(rf"{_NEXT_GROUP}(?P<list>{_ALVAL}(?:{_LIST_SEP}{_ALVAL})*)\s+dos?\s+", re.IGNORECASE),
    "sub": re.compile(rf"{_NEXT_GROUP}(?P<list>{_SUBVAL}(?:{_LIST_SEP}{_SUBVAL})*)\s+das?\s+", re.IGNORECASE),
}

# "artigo anterior", "números anteriores", "alínea seguinte"
_REL_POS = re.compile(
    r"\b(?P<level>artigos?|números?|n\.\s?[ºo°]s?|alíneas?)\s+(?P<which>anterior(?:es)?|seguintes?|precedentes?|antecedentes?|subsequentes?)\b",
    re.IGNORECASE,
)
# "presente artigo", "mesmo número", "referida alínea", "deste artigo"
_REL_DEM = re.compile(
    r"\b(?:(?P<dem>presente|mesm[oa]|referid[oa]|citad[oa]|aludid[oa]|dit[oa])\s+(?P<level>artigo|número|alínea)"
    r"|(?P<prep>d?este|neste|d?esse|nesse|daquele|naquele|d?esta|nesta|d?essa|nessa|daquela|naquela)\s+(?P<level2>artigo|número|alínea))\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------- instruments

_MONTHS = "janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro"
_DATE = rf"(?:,?\s+de\s+(?P<day>\d{{1,2}})(?:\.º)?\s+de\s+(?P<month>{_MONTHS})(?:\s+de\s+(?P<dyear>\d{{4}}))?)?"
# A publication issue carries a date: "Boletim do Trabalho e Emprego (BTE), n.º 24, de 29 de
# junho de 2019" (Portaria n.º 252/2019, art. 1.º), "n.º 41, de 8 de novembro de 2019, n.º 2,
# de 15 de janeiro de 2021, e n.º 39, de 22 de outubro de 2021" (Portaria n.º 259/2022,
# art. 1.º), "Diário da República, I.P, n.º 101, de 27 de maio de 2019" (Portaria n.º 37-A/2021,
# art. 22.º). A número of an article is not dated; stop before "a" / "até" / "em diante" so a
# dated period after a real citation ("n.º 2, de 1 de janeiro de 2020 a 31 de dezembro de 2020")
# stays untouched.
_ISSUE_DATE = re.compile(
    rf"\s*,\s*de\s+(?:\d{{1,2}}(?:\.º)?\s+de\s+(?:{_MONTHS})\s+de\s+\d{{4}}|\d{{1,2}}\.\d{{1,2}}\.\d{{4}})\b"
    r"(?!\s+(?:a|até|em\s+diante)\b)",
    re.IGNORECASE,
)

# National numbered acts. Longest type names first.
ACT_TYPES = (
    ("Lei Constitucional", "leiconst"),
    ("Lei Orgânica", "leiorg"),
    ("Decreto Legislativo Regional", "declegreg"),
    ("Decreto Regulamentar Regional", "decregulreg"),
    ("Decreto Regulamentar", "decregul"),
    ("Decreto-Lei", "dec-lei"),
    ("Decreto Lei", "dec-lei"),
    ("Decreto do Presidente da República", "decpresrep"),
    ("Resolução do Conselho de Ministros", "resolconsmin"),
    ("Resolução da Assembleia da República", "resolassrep"),
    ("Despacho Normativo", "despnorm"),
    ("Portaria", "port"),
    ("Decreto", "dec"),
    ("Lei", "lei"),
)
_ACT_TYPE_ALT = "|".join(re.escape(name).replace(r"\ ", r"\s+") for name, _ in ACT_TYPES)
_ACT = re.compile(
    rf"\b(?P<type>{_ACT_TYPE_ALT})\s+n\.\s?[ºo°]\s*"
    rf"(?P<number>(?:\d{{1,3}}[ .]\d{{3}}|\d{{1,6}})(?:{_ACT_SUFFIX})?)"
    r"(?:/(?P<year>\d{2,4})(?:/(?P<region>[AM])|/(?P<series>[12]))?)?(?![\w/]|-[A-Z])"
    + _DATE,
    re.IGNORECASE,
)

# A broken opening tag must never run into the next tag (DL 152/2009, art. 4.º).
_EU = re.compile(
    r"\b(?P<type>Regulamento(?:\s+Delegado|\s+de\s+Execução)?|Diretiva|Directiva|Decisão-Quadro|Decisão(?:\s+de\s+Execução)?)"
    r"(?:\s+do\s+(?:Conselho|Parlamento\s+Europeu(?:\s+e\s+do\s+Conselho)?))?"
    r"\s*(?:\((?P<domain>CE|UE|CEE|Euratom|UE,\s*Euratom|CE,\s*Euratom|CECA)\))?\s*(?:n\.\s?[ºo°]\s*)?"
    rf"(?:<a\b[^<>]*>\s*|(?P<damaged>{eurlex.DAMAGED_OPEN}))?"
    rf"(?P<number>{eurlex.NUMBER})(?(damaged){eurlex.CLOSE}|(?:\s*</a>)?)",
    re.IGNORECASE,
)

# Named instruments. The name runs over capitalised words and the small words that
# join them; it stops at the first lower-case word that is not such a joiner.
_NAME_JOIN = r"(?:d[aeo]s?|e|em|sobre|n[ao]s?|para|com|[ao]s?|à|ao|às|aos)"
_NAME_HEADS = r"(?:Código|Estatuto|Lei|Regime|Regulamento|Tratado|Convenção|Constituição|Decreto|Decreto-Lei|Portaria|Diretiva|Directiva)"
_NAME_WORD = rf"(?!{_NAME_HEADS}\b)(?:[A-ZÀ-Ý][\wÀ-ÿ\-]*)"
_NAMED = re.compile(
    rf"\b(?P<name>(?:Código|Estatuto|Lei\s+Geral|Lei\s+de|Lei\s+d[ao]s?|Lei\s+Orgânica\s+d[aeo]s?|Regime\s+Geral|Regime\s+Jurídico|Regime\s+d[aeo]s?|"
    rf"Regulamento\s+d[aeo]s?|Regulamento\s+Geral|Tratado|Convenção|Carta|Protocolo|Acordo|Constituição|Orçamento\s+d[eo]\s+Estado|"
    rf"Tabela\s+Geral|Pauta|Sistema\s+de\s+Normalização|Plano\s+Oficial|Organização\s+Tutelar|Reforma\s+Agrária)"
    rf"(?:\s+(?:{_NAME_JOIN}\s+)*{_NAME_WORD})*)"
)

# "presente Código", "este diploma", "desta lei"
_SELF = re.compile(
    r"\b(?:(?:presente|deste|neste|este|desta|nesta|esta)\s+(?P<kind>código|diploma|lei|decreto-lei|decreto|estatuto|regulamento|regime)|novo\s+(?P<kind2>código))\b",
    re.IGNORECASE,
)
# "mesmo Código", "referido diploma", "citada lei", "daquele Código"
_ANAPHOR = re.compile(
    r"\b(?:(?:mesm[oa]|referid[oa]|citad[oa]|aludid[oa]|dit[oa]|respetiv[oa]|respectiv[oa])\s+|(?:daquel[ea]|naquel[ea]|d?ess[ea]|ness[ea])\s+)"
    r"(?P<kind>código|diploma|lei|decreto-lei|decreto|estatuto|regulamento|regime|diretiva|directiva|convenção|tratado|portaria"
    r"|resolução|despacho|deliberação|acordo|protocolo|aviso)\b",
    re.IGNORECASE,
)

LEVELS = {"sub": 0, "alinea": 1, "numero": 2, "artigo": 3}

_LIST_THEN_OF = re.compile(r"\s*,?\s*d[oa]s?\s+(?:(?:presente|mesmo|referido)\s+)?(?:artigos?|arts?\.|números?|n\.)", re.IGNORECASE)
# A further article of a plural head, after the números or instrument of the one before:
# "artigos 135.º, n.os 2 e 3, e 136.º, n.º 2"
_BARE_ARTICLE = re.compile(rf"(?<![\wÀ-ÿ.])(?P<list>{_ARTNUM}(?:{_LIST_SEP}{_ARTNUM})*)")
_BETWEEN_ARTICLES = re.compile(r"\s*,?\s*(?:e|ou)?\s*", re.IGNORECASE)


def fold(text: str) -> str:
    """Lower-case and strip accents: how instrument names are compared."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return re.sub(r"\s+", " ", "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")).strip()


@dataclass
class Item:
    value: str  # "15", "10-A", "3", "b", "ii"
    start: int
    end: int
    range_role: str = ""  # "start" | "end" of an "a" range, else ""
    paren: bool = False  # written "7)": an item of an alínea, or a paren-style número


@dataclass
class Token:
    kind: str  # artigo | numero | alinea | sub | rel | inst
    start: int
    end: int
    items: list[Item] = field(default_factory=list)
    level: str = ""  # rel: artigo | numero | alinea
    which: str = ""  # anterior | seguinte | presente | anafora (also on "mesmo artigo 5.º")
    plural: bool = False
    open_ended: bool = False  # "e seguintes"
    inst: dict | None = None  # inst: {"class": ..., ...}


def complete_article_numbers(text: str, token: Token) -> bool:
    """Is each number complete enough to supply the owner of another citation?

    An item cut short before "-ter" cannot stand for the unsuffixed article.
    A singular "mesmo artigo 5.º" may also hide a list ending in another law.
    """
    if token.open_ended or _ARTICLE_CONTINUATION.match(text, token.end):
        return False
    for item in token.items:
        match = _ORDINAL_ITEM.match(text, item.start)
        if not match or match.end() != item.end:
            return False
    return True


def _article_value(raw: str) -> str:
    match = re.match(r"(\d+)\D*?(?:-\s*([A-Z]{1,4}))?$", raw.strip().upper())
    return match.group(1) + (f"-{match.group(2)}" if match and match.group(2) else "")


def _items(text: str, offset: int, value_pattern: str, convert) -> list[Item]:
    """Split a matched list ("15.º a 20.º, 22.º e 25.º") into items with range roles."""
    items: list[Item] = []
    position = 0
    for match in re.finditer(value_pattern, text):
        separator = text[position : match.start()]
        raw = match.group(0)
        item = Item(convert(raw), offset + match.start(), offset + match.end(), paren=raw.endswith(")"))
        if items and re.fullmatch(r"\s+(?:a|até(?:\s+ao)?)\s+", separator, re.IGNORECASE):
            items[-1].range_role, item.range_role = "start", "end"
        items.append(item)
        position = match.end()
    return items


def name_at(text: str, position: int) -> str | None:
    """The instrument name that starts at ``position``, as far as a citation of it is read."""
    match = _NAMED.match(text, position)
    return match.group("name") if match else None


def known_names_pattern(names: dict[str, str]) -> re.Pattern | None:
    """Compile the names the caller knows (name -> its key), longest first.

    Accents are matched loosely so that "Código do Processo Penal" in older
    spelling still finds "Código de Processo Penal" only if listed as such.
    """
    if not names:
        return None
    ordered = sorted(names, key=len, reverse=True)
    alternatives = "|".join(re.escape(name).replace(r"\ ", r"\s+") for name in ordered)
    return re.compile(rf"(?<![\wÀ-ÿ])(?:{alternatives})(?![\wÀ-ÿ])")


def _article_between_instruments(text: str, tokens: list[Token], index: int, match: re.Match) -> bool:
    # "artigos 130.º do Código do IRC e 129.º do Código do IRS" (CIVA, art. 78.º,
    # n.º 16). Only the plural head carries over. Each group names its own instrument.
    if index < 2 or index == len(tokens) or tokens[index - 1].kind != "inst":
        return False
    between = text[tokens[index - 1].end : match.start()]
    if not between.strip() or not _BETWEEN_ARTICLES.fullmatch(between):
        return False

    # Either group can have qualifiers before its instrument (Portaria n.º 261/95,
    # art. 32.º and Decreto-Lei n.º 343/98, art. 20.º).
    left = index - 2
    while left > 0 and tokens[left].kind in ("numero", "alinea", "sub"):
        left -= 1
    head = tokens[left]
    if head.kind != "artigo" or not head.plural:
        return False

    def names_instrument(end: int, position: int) -> bool:
        level = LEVELS["artigo"]
        for token in tokens[position:]:
            gap = text[end : token.start]
            if token.kind == "inst":
                return bool(_OF.fullmatch(gap))
            if LEVELS.get(token.kind, level) >= level or not _COMMA.fullmatch(gap):
                return False
            level, end = LEVELS[token.kind], token.end
        return False

    return names_instrument(head.end, left + 1) and names_instrument(match.end(), index)


def _next_label(text: str, end: int, match: re.Match) -> bool:
    return end >= 0 and text.startswith(":", match.end()) and bool(_NEXT_LABEL.fullmatch(text, end, match.start()))


def tokenize(text: str, known: re.Pattern | None = None) -> list[Token]:
    """All atoms in ``text``, in order, without overlaps (earlier and longer wins).

    ``known`` (from ``known_names_pattern``) marks names the caller can resolve;
    they take precedence over the generic name pattern.
    """
    found: list[Token] = []

    if known is not None:
        # "artigos 118.º-CC a 118.º-HH" (Portaria 268/2025/1, art. 2.º):
        # a code name inside a complete suffix would suppress the entire range.
        names = list(known.finditer(text))
        suffixes = {m.end() for m in _ORDINAL_ITEM.finditer(text) if "-" in m[0]} if names and "-" in text else set()
        for match in names:
            if match.end() in suffixes:
                continue
            found.append(Token("inst", match.start(), match.end(), inst={"class": "known", "text": match.group(0)}))

    for match in _ACT.finditer(text):
        found.append(Token("inst", match.start(), match.end(), inst=_act_info(match)))
    for match in _EU.finditer(text):
        if match["damaged"]:
            name = text[match.start():match.start("damaged")] + match["number"]
        else:
            name = re.sub(r"<[^>]+>", "", match.group(0))
        found.append(Token("inst", match.start(), match.end(), inst={
            "class": "eu", "type": fold(match.group("type")), "number": match.group("number"),
            "text": name,
        }))  # fmt: skip
    for match in _NAMED.finditer(text):
        name = match.group("name")
        # A bare "Lei de" / "Regime do" with nothing capitalised after it is prose.
        if not re.search(r"\s[A-ZÀ-Ý]|^(?:Constituição|Código|Tratado|Convenção|Carta|Estatuto)\b", name):
            continue
        # "o Código", with no name, points back at a code mentioned before.
        info = {"class": "anaphor", "kind": "codigo", "text": name} if name == "Código" else {"class": "named", "text": name}
        found.append(Token("inst", match.start(), match.start() + len(name), inst=info))
    for match in _SELF.finditer(text):
        found.append(Token("inst", match.start(), match.end(), inst={"class": "self", "kind": fold(match.group("kind") or match.group("kind2")), "text": match.group(0)}))
    for match in _ANAPHOR.finditer(text):
        found.append(Token("inst", match.start(), match.end(), inst={"class": "anaphor", "kind": fold(match.group("kind")), "text": match.group(0)}))

    for match in _ART.finditer(text):
        offset = match.start("list")
        if not re.match(_ARTNUM, match.group("list")) and _MATRIZ.search(text, max(0, match.start() - 160), match.start()):
            continue
        items = _items(match.group("list"), offset, rf"{_ARTNUM}|\d{{1,4}}{_SUFFIX}?", _article_value)
        plural = fold(match.group("head")) in ("artigos", "arts.")
        found.append(Token("artigo", match.start(), match.end(), items, plural=plural, open_ended=bool(match.group("open"))))
    for match in _ART_UNICO.finditer(text):
        found.append(Token("artigo", match.start(), match.end(), [Item("unico", match.start(), match.end())]))
    needs_article: dict[int, int] = {}
    pending: re.Match | None = None
    owned_until = -1  # where the last number that belonged to a noun or a name ended
    for match in _NUM.finditer(text):
        before = max(0, match.start() - 40), match.start()
        owner = _NAME_BEFORE_NUMBER.search(text, *before)
        if owner and not _OF_AN_ARTICLE.match(text, match.end()) and (suffix := _SPACED_ARTICLE_END.search(text, *before)):
            needs_article[match.start()] = suffix.start()
            owner = None
        elif pending and _next_label(text, pending.end(), match):
            # In "lote 13.º- B, n.º 3: ...; n.º 4: ..." the next label
            # depends on the same possible article as the first one.
            needs_article[match.start()] = needs_article[pending.start()]
        pending = match if match.start() in needs_article else None
        if (
            _NUMBER_OWNERS.search(text, *before)
            or _REGISTER_ENTRY.search(text, max(0, match.start() - 420), match.start())
            or _MATRIZ_ENTRY.search(text, max(0, match.start() - 160), match.start())
            or (_STREET_BEFORE_NUMBER.search(text, *before) and not _OF_AN_ARTICLE.match(text, match.end()))
            or (
                owner
                and not _ARTICLE_OF_A_NAME.search(text, max(0, match.start() - 90), match.start())
                and not _OF_AN_ARTICLE.match(text, match.end())
            )
            or _ISSUE_DATE.match(text, match.end())
            or _next_label(text, owned_until, match)
        ):
            owned_until = match.end()
            continue
        if match["sup"] and _OTHER_NUMBERING.match(text, match.end()):
            continue
        if match["qualified"]:
            items = _items(match["qualified"], match.start("qualified"), _QUALIFIED_NUM, str.upper)
            found.append(Token("numero", match.start(), match.end(), items))
            continue
        plural = match["sup"] is not None or match["head"].lower().endswith("s")
        listing = match.group("list")
        if not plural and not _LIST_THEN_OF.match(text, match.end("list")):
            # A singular head introduces one number ("n.º 1 e 2 anos" must not read
            # 2), unless the list visibly belongs to an article: "n.º 1 ou 2 do artigo".
            listing = re.match(_NUMVAL, listing).group(0)
        items = _items(listing, match.start("list"), _NUMVAL, lambda raw: re.match(r"\d+", raw).group(0))
        # "n.os 2 e 3, e 136.º": an ordinal after plain numbers is the next article.
        # In "n.os 2.º e 3.º, e 121.º-B" both lists use ordinals. Check the
        # source for the suffix because _NUMVAL can match just "121".
        first_is_ordinal = bool(_ORDINAL_NUMBER.match(text, items[0].start))
        for position, item in enumerate(items[1:], 1):
            if _SUFFIXED_ARTICLE.match(text, item.start) or bool(_ORDINAL_NUMBER.match(text, item.start)) != first_is_ordinal:
                items = items[:position]
                break
        if items and items[-1].range_role == "start":
            items[-1].range_role = ""
        end = items[-1].end
        whole = end == match.start("list") + len(listing)
        found.append(Token("numero", match.start(), match.end() if whole else end, items, open_ended=whole and bool(match.group("open"))))
    for match in _AL.finditer(text):
        if _NORM_NUMBER.search(text, max(0, match.start() - 12), match.start()):
            continue
        items = _items(match.group("list"), match.start("list"), _ALVAL, lambda raw: raw[:-1].lower())
        plural = match["head"].lower().endswith("s")
        found.append(Token("alinea", match.start(), match.end(), items, plural=plural, open_ended=bool(match.group("open"))))
    for match in _SUB.finditer(text):
        items = _items(match.group("list"), match.start("list"), _SUBVAL, lambda raw: raw[:-1].lower())
        found.append(Token("sub", match.start(), match.end(), items, plural=match["head"].lower().endswith("s")))

    for match in _REL_POS.finditer(text):
        level = _level_of(match.group("level"))
        which = "anterior" if fold(match.group("which")).startswith(("anterior", "precedente", "antecedente")) else "seguinte"
        plural = fold(match.group("which")).endswith("s") and fold(match.group("level")).rstrip(".").endswith(("s", "os"))
        found.append(Token("rel", match.start(), match.end(), level=level, which=which, plural=plural))
    for match in _REL_DEM.finditer(text):
        level = _level_of(match.group("level") or match.group("level2"))
        word = fold(match.group("dem") or match.group("prep"))
        here = word in ("presente", "deste", "neste", "este", "desta", "nesta", "esta")
        token = Token("rel", match.start(), match.end(), level=level, which="presente" if here else "anafora")
        if level == "artigo" and (number := _PRINTED_ARTICLE.match(text, match.end())):
            token.end = number.end()
            token.items = [Item(_article_value(number["number"]), number.start("number"), token.end)]
            if not here:  # "deste artigo 5.º" still refers to the citing article.
                token.kind = "artigo"
        found.append(token)

    # Resolve overlaps: instruments first (their "n.º 35/2014" is not a número), then
    # by position; a token wholly inside an accepted one is dropped.
    priority = {"inst": 1, "rel": 2, "artigo": 3, "numero": 3, "alinea": 3, "sub": 3}
    found.sort(
        key=lambda t: (
            0 if t.kind == "inst" and t.inst["class"] in ("known", "act", "eu") else priority[t.kind],
            t.start,
            -(t.end - t.start),
        )
    )
    accepted: list[Token] = []
    for token in found:
        if not any(token.start < other.end and other.start < token.end for other in accepted):
            accepted.append(token)
    accepted.sort(key=lambda t: t.start)

    # Articles of a plural head that come after the qualifiers of an earlier one.
    scan_from = 0
    while match := _BARE_ARTICLE.search(text, scan_from):
        scan_from = match.end()
        overlap = next((t for t in accepted if t.start < match.end() and match.start() < t.end), None)
        if overlap:
            # "2.º e 3.º, e 121.º-B" also matches as a single article list.
            # Resume after the números so the last article gets its own turn.
            if overlap.kind == "numero" and overlap.end < match.end():
                scan_from = overlap.end
            continue
        before = [t for t in accepted if t.end <= match.start()]
        # Walk back over the números/alíneas that qualify the previous article.
        position, cursor = len(before) - 1, match.start()
        while position >= 0 and before[position].kind in ("numero", "alinea", "sub"):
            if not _COMMA.fullmatch(text[before[position].end : cursor]) and not _BETWEEN_ARTICLES.fullmatch(text[before[position].end : cursor]):
                break
            cursor, position = before[position].start, position - 1
        head = before[position] if position >= 0 else None
        if (
            head is not None
            and head.kind == "artigo"
            and head.plural
            and position < len(before) - 1
            and _COMMA.fullmatch(text[head.end : cursor])
        ) or _article_between_instruments(text, accepted, len(before), match):
            items = _items(match.group("list"), match.start("list"), _ARTNUM, _article_value)
            token = Token("artigo", match.start(), match.end(), items, plural=True)
            accepted.append(token)
            accepted.sort(key=lambda t: t.start)
    # Only now do we know whether "90.º- B, n.º 2" continued an article
    # list. An earlier "artigos" alone does not make "lote 13.º- B" one.
    if needs_article:
        articles = {item.start for t in accepted if t.kind == "artigo" for item in t.items}
        accepted = [t for t in accepted if t.kind != "numero" or t.start not in needs_article or needs_article[t.start] in articles]
    for token, following in zip(accepted, accepted[1:]):
        if (
            token.kind == "numero"
            and (following.kind == "alinea" or (following.kind == "rel" and following.level == "alinea"))
            and _ITEM_OF.fullmatch(text[token.end : following.start])
        ):
            # "n.º 7) da alínea b)", "n.º 7 da mesma alínea": a numbered item of an
            # alínea, not a número (alíneas do not contain números).
            token.kind = "sub"
        elif (
            token.kind == "alinea"
            and following.kind == "alinea"
            and token.items
            and all(_ROMAN.fullmatch(item.value) for item in token.items)
            and _ALINEA_OF.fullmatch(text[token.end : following.start])
        ):
            # "alínea i) da alínea a) do artigo 54.º", "alíneas ii) a iv) da alínea a)",
            # "alíneas i) das alíneas a) e b)" (Portaria n.º 196/98, art. 55.º): items of an
            # alínea, written without "sub". An alínea does not contain alíneas.
            token.kind = "sub"
    return _continue_lists(text, accepted)


def _continue_lists(text: str, tokens: list[Token]) -> list[Token]:
    """Keep a plural head across successive groups, each with its own parent."""
    out: list[Token] = []
    head = ""
    for token in tokens:
        if head:
            previous = out[-1]
            left, right = _token_level(previous), _token_level(token)
            match = None
            if head == "alinea" and left in ("numero", "artigo") and right in ("numero", "artigo"):
                match = _CONTINUATION[head].fullmatch(text, previous.end, token.start)
            elif head == "sub" and previous.kind == "alinea" and previous.items and not previous.plural and right == "alinea":
                # "subalíneas iii) da alínea a) e vi) da alínea b)" (Decreto Regulamentar
                # Regional n.º 18/2015/A, art. 2.º). The first alínea token may include
                # "vi)" because it also fits the two-letter alínea pattern.
                match = _CONTINUATION[head].fullmatch(text, previous.items[0].end, token.start)
                if match:
                    previous.items = previous.items[:1]
                    previous.end = previous.items[0].end
            if match:
                pattern = _ALVAL if head == "alinea" else _SUBVAL
                items = _items(match["list"].lower(), match.start("list"), pattern, lambda raw: raw[:-1])
                # The omitted head is still plural, including on the third group.
                out.append(Token(head, match.start("list"), match.end("list"), items, plural=True))
            elif right == "inst" or LEVELS[right] <= LEVELS[left] or not _glue_is_of(text[previous.end:token.start], token):
                head = ""
        if token.kind in _CONTINUATION and token.plural and token.items and not token.open_ended:
            head = token.kind
        out.append(token)
    return out


def _level_of(word: str) -> str:
    word = fold(word)
    return "artigo" if word.startswith("art") else "alinea" if word.startswith("al") else "numero"


def _act_info(match: re.Match) -> dict:
    type_text = re.sub(r"\s+", " ", match.group("type"))
    acronym = next(acr for name, acr in ACT_TYPES if fold(name) == fold(type_text))
    number = re.sub(r"[ .]", "", match.group("number")).lower()
    year = match.group("year") or match.group("dyear")
    if year and len(year) == 2:
        # Two-digit years were used until 1999; the numbering restarted yearly.
        year = "19" + year
    return {
        "class": "act", "type": acronym, "number": number, "year": int(year) if year else None,
        # Açores and Madeira number their decrees independently: "n.º 12/2014/A".
        "region": (match.group("region") or "").lower(),
        "series": match.group("series") or "",
        "text": match.group(0),
    }  # fmt: skip


# -------------------------------------------------------------------- chains

# "do n.º 2 do seu artigo 58.º" (Decreto-Lei n.º 50/2019, art. 14.º): the possessive belongs to the chain.
_OF = re.compile(
    r"\s*,?\s*(?:(?:amb[oa]s|tod[oa]s)\s+)?(?:d[oa]s?|n[oa]s?|de|deste|desta|daquele|daquela|desse|dessa)\s+"
    r"(?:(?:presente|mesm[oa]|referid[oa]|citad[oa]|nov[oa]|seus?|suas?|respe[c]?tiv[oa]s?)\s+)?",
    re.IGNORECASE,
)
_COMMA = re.compile(r"\s*,\s*")
# "referidos no n.º 1 artigo 138.º-AQ" (Regime Geral das Instituições de Crédito, art. 145.º-X,
# n.º 16): the "do" before the article was left out. Not across a line break, where a heading may
# start, and only after a word like "no" or "da": in "artigo 5.º n.º 1 artigo 6.º" the number may
# belong to the article before it.
_DO_LEFT_OUT = re.compile(r"[^\S\r\n]+")
_INTRODUCED = re.compile(r"\b(?:d|n|a|pel)?[oa]s?\s+$", re.IGNORECASE)
# Strictly "da": "n.º 1, na alínea a) do n.º 2" is a número followed by a new chain.
_ITEM_OF = re.compile(r"\s+d[ao]\s+(?:(?:presente|mesm[oa]|referid[oa]|citad[oa])\s+)?|\s+(?:desta|dessa|daquela)\s+", re.IGNORECASE)
_ALINEA_OF = re.compile(r"\s+d[ao]s?\s+", re.IGNORECASE)
_ROMAN = re.compile(r"[ivxl]{1,6}", re.IGNORECASE)
_PART = re.compile(r"\b(?:primeira|segunda|terceira|última)\s+parte\s+d[oa]s?\b", re.IGNORECASE)
# "nos artigos 262.º, 264.º, na parte em que remete para o artigo 262.º, e 267.º, na parte em que
# remete para os artigos 262.º e 264.º do Código Penal" (Código de Processo Penal, art. 187.º,
# n.º 2, alínea e)): the qualifier does not end the list, and the act named at its end may own it all.
_INSOFAR = re.compile(r"\bna\s+parte\s+em\s+que\s+remetem?\s+para\b", re.IGNORECASE)
# What can own a provision: an instrument word, an acronym ("do RERE", "da LGT"), or a name
# ("n.º 5 do artigo 3.º da Orgânica da AIMA, I. P.", Decreto Regulamentar n.º 84/2007, art. 51.º;
# "regra n.º 10 do Regulamento Internacional para Evitar Abalroamentos no Mar", Decreto-Lei
# n.º 198/2006, art. 4.º).
_REF_ADJ = r"(?i:(?:referid|citad|mencionad|mesm|aludid|respetiv|respectiv)[oa]s?\s+)?"
_OWNER = (
    rf"(?:{_REF_ADJ}"
    r"(?i:regimes?|lei|decreto|diploma|código|estatutos?|regulamento|tratado|convenção|acordo|anexo|protocolo|diretiva|directiva|"
    r"portaria|despacho|carta|pacto|contrato|convenções)\b|[A-Z]{2,}\b)"
)
# External divisions written in lower case before an owner ("subalíneas i), iv), v) e vi) da
# alínea l) do ponto 2 da Resolução do Conselho de Ministros (RCM) n.º 101-A/2017", Portaria
# n.º 254/2017, art. 1.º, n.º 1; "alíneas a) e b) do parágrafo 316 das mesmas Orientações",
# Portaria n.º 402/2015, art. 4.º, n.º 1) and technical standards ("n.º 6 da norma EN611,
# parte 2", Decreto-Lei n.º 133/2006, art. 3.º, n.º 2).
# Exclude "anexo(s)" so a local annex citation ("n.º 1 do ponto 2 do Anexo I") stays
# ambiguous via pipeline._TABLE instead of being forced into EXTERNAL_NAMED.
_PONTO_OWNER = (
    rf"(?i:pontos?|parágrafos?)\s+\d+(?:\.\d+)*\s+(?i:d[oa]s?)\s+"
    rf"(?!{_REF_ADJ}(?i:anexos?)\b)(?:{_OWNER}|{_REF_ADJ}[A-ZÀ-Ý][\wÀ-ÿ-]+)"
)
_NORMA_OWNER = r"(?i:normas?)\s+(?-i:[A-Z]{2,})(?:\s*-\s*|\s+)?\d+"
_TAIL = re.compile(
    rf"\s+(?:(?i:amb[oa]s|tod[oa]s)\s+)?(?i:d[oa]s?)\s+(?P<what>(?:{_OWNER}|{_PONTO_OWNER}|{_NORMA_OWNER}|[A-ZÀ-Ý][\wÀ-ÿ-]+)[^,;.:()«»\n<]{{0,70}})"
)
# After a comma the owner of an article may still follow: "artigo 53.º, n.º 1, da Lei Postal"
# (Portaria n.º 216/2024/1, art. 3.º), "artigo 82.º-A, da LPCJP", "e no artigo 386.º, ambos do CCP"
# (Lei n.º 41/2015, art. 37.º). So may another clause: "o parecer referido no n.º 3 do artigo 12.º,
# da Direcção Regional de Educação do Algarve" (Portaria n.º 231/2011, art. 14.º), "quanto à
# alínea c), do IAPMEI, I. P." (Estatuto dos Benefícios Fiscais, art. 58.º-A). Without "ambos" or
# "todos", only an instrument word or an acronym counts, and only after a chain with an article.
_TAIL_AFTER_COMMA = re.compile(
    rf"\s*,\s+(?:(?P<all>(?i:amb[oa]s|tod[oa]s))\s+)?(?i:d[oa]s?)\s+(?P<what>(?:{_OWNER}|(?P<name>[A-ZÀ-Ý][\wÀ-ÿ-]+))[^,;.:()«»\n<]{{0,70}})"
)
# "inscrito na matriz predial urbana sob o artigo 6475 da freguesia da Sé" (Decreto-Lei n.º 62/93,
# art. 1.º): an entry of the land register, written without the ordinal mark of a law's articles.
_MATRIZ = re.compile(r"\bmatri(?:z|zes|ciais|cial)\b", re.IGNORECASE)
_SPACE = re.compile(r"\s*,?\s*")
# Words that coordinate two citations: "no n.º 1 e no n.º 3 do artigo 10.º"
_COORD = re.compile(
    r"\s*(?:,|;)?\s*(?:e|ou|bem\s+como|e\s+ainda|assim\s+como)?\s*(?:(?:n|d|pel)?[oa]s?|a[os]?|às?|com|em|para|por)?\s*",
    re.IGNORECASE,
)


@dataclass
class Citation:
    """One chain as written, before any resolution."""

    start: int
    end: int
    artigo: Token | None = None
    numero: Token | None = None
    alinea: Token | None = None
    sub: Token | None = None
    inst: Token | None = None
    order: str = "ascending"  # or "descending": artigo 2.º, n.º 1, alínea a)
    shares_head_with_next: bool = False  # coordinated with a following chain that names more
    coordinated_with_next: bool = False  # joined to the next chain by "e", "ou", ","
    tail: str = ""  # "do regime jurídico ...": what the article belongs to, when not recognised
    tokens: list[Token] = field(default_factory=list)
    same_provision: bool = False  # "do mesmo preceito", possibly shared by a list

    def lowest(self) -> str:
        for level in ("sub", "alinea", "numero", "artigo"):
            if getattr(self, level) is not None:
                return level
        return "inst"

    def highest(self) -> str:
        for level in ("artigo", "numero", "alinea", "sub"):
            if getattr(self, level) is not None:
                return level
        return "inst"


def _token_level(token: Token) -> str:
    return token.level if token.kind == "rel" else token.kind


def build_citations(text: str, tokens: list[Token]) -> list[Citation]:
    citations: list[Citation] = []
    used = [False] * len(tokens)

    def glue(a: Token, b: Token) -> str:
        return text[a.end : b.start]

    def attaches_upward(index: int) -> bool:
        """Is token ``index`` followed by "do/da" + a higher-level token?"""
        if index + 1 >= len(tokens):
            return False
        here, nxt = tokens[index], tokens[index + 1]
        if nxt.kind == "inst":
            return False
        return LEVELS[_token_level(nxt)] > LEVELS[_token_level(here)] and bool(_glue_is_of(glue(here, nxt), nxt))

    index = 0
    while index < len(tokens):
        token = tokens[index]
        if used[index] or token.kind == "inst":
            index += 1
            continue
        citation = Citation(token.start, token.end, tokens=[token])
        setattr(citation, _token_level(token), token)
        used[index] = True
        last = index

        # Ascending: alínea -> número -> artigo, joined by "do/da".
        while last + 1 < len(tokens):
            nxt = tokens[last + 1]
            if nxt.kind == "inst" or used[last + 1]:
                break
            level, current = _token_level(nxt), _token_level(tokens[last])
            between = glue(tokens[last], nxt)
            if LEVELS[level] > LEVELS[current] and getattr(citation, level) is None and (
                _glue_is_of(between, nxt)
                or (level == "artigo" and _DO_LEFT_OUT.fullmatch(between) and _INTRODUCED.search(text, max(0, tokens[last].start - 8), tokens[last].start))
            ):
                setattr(citation, level, nxt)
                citation.tokens.append(nxt)
                used[last + 1] = True
                last += 1
                continue
            break

        # Descending: artigo 2.º, n.º 1, alínea a). Only when the chain so far is a
        # single level, and the next atom does not start a chain of its own.
        if len(citation.tokens) == 1:
            while last + 1 < len(tokens):
                nxt = tokens[last + 1]
                if nxt.kind in ("inst", "rel") or used[last + 1]:
                    break
                level, current = _token_level(nxt), _token_level(tokens[last])
                if (
                    LEVELS[level] < LEVELS[current]
                    and _COMMA.fullmatch(glue(tokens[last], nxt))
                    and not attaches_upward(last + 1)
                    and len(tokens[last].items) == 1
                ):
                    setattr(citation, level, nxt)
                    citation.tokens.append(nxt)
                    citation.order = "descending"
                    used[last + 1] = True
                    last += 1
                    continue
                break

        # The instrument, if named right after: "... do Código Civil".
        top = max(citation.tokens, key=lambda t: t.end)
        if last + 1 < len(tokens) and tokens[last + 1].kind == "inst" and not used[last + 1]:
            candidate = tokens[last + 1]
            between = text[top.end : candidate.start]
            if _OF.fullmatch(between) or (candidate.inst["class"] in ("self", "anaphor") and _SPACE.fullmatch(between)):
                citation.inst = candidate
                citation.tokens.append(candidate)
                used[last + 1] = True
                last += 1

        # "DO MESMO PRECEITO" can otherwise look like a capitalised act name.
        if citation.inst is None and citation.artigo is None and _SAME_PROVISION.match(text, top.end):
            citation.same_provision = True
        elif citation.inst is None and top.kind != "rel":
            # "artigo 22.º-A do regime jurídico das obras ...": the provision belongs to
            # something this parser cannot name. It is then not a provision of this law.
            tail = _TAIL.match(text, top.end)
            if tail is None:
                tail = _TAIL_AFTER_COMMA.match(text, top.end)
                if tail and not tail.group("all") and (tail.group("name") or citation.artigo is None or citation.artigo.kind != "artigo"):
                    tail = None
            if tail:
                citation.tail = tail.group("what").strip()

        citation.start = min(t.start for t in citation.tokens)
        citation.end = max(t.end for t in citation.tokens)
        citations.append(citation)
        index = last + 1

    # Coordination: a chain that stops below article level (or names no instrument),
    # directly joined to a following chain that goes further up, may share its head.
    for current, following in zip(citations, citations[1:]):
        # "... e na segunda parte da alínea d) ...": the qualifier does not break the list.
        between = _INSOFAR.sub(" ", _PART.sub(" ", text[current.end : following.start]))
        if len(between) <= 24 and _COORD.fullmatch(between):
            current.coordinated_with_next = True
            # "alíneas a) do n.º 2 e b) do artigo seguinte" (Decreto-Lei n.º 66/2011,
            # art. 12.º n.º 6). The parents are at different levels. The first
            # número may be local, so do not attach it to the following article.
            if current.alinea and current.alinea.plural and current.numero and following.alinea and not following.numero:
                continue
            goes_higher = LEVELS.get(following.highest(), 3) > LEVELS.get(current.highest(), 3)
            anchored = any(t.kind == "rel" for t in current.tokens)
            names_more = following.inst is not None and current.inst is None and not anchored
            starts_low = LEVELS.get(following.lowest(), 3) <= LEVELS.get(current.highest(), 3)
            if (goes_higher and starts_low) or (names_more and LEVELS.get(following.lowest(), 3) <= LEVELS.get(current.highest(), 3)):
                current.shares_head_with_next = True
    # "No n.º 2 e no n.º 3 do mesmo preceito": a single qualifier can
    # govern a whole list. Walk it once, stopping at an explicit owner.
    for i in reversed(range(len(citations) - 1)):
        current = citations[i]
        if current.coordinated_with_next and citations[i + 1].same_provision and not (
            current.artigo or current.inst or current.tail or any(t.kind == "rel" for t in current.tokens)
        ):
            current.same_provision = True
    return citations


def _glue_is_of(between: str, nxt: Token) -> bool:
    if _OF.fullmatch(between):
        return True
    # "n.º 2 deste artigo": the demonstrative is part of the next token.
    return nxt.which in ("presente", "anafora") and bool(_SPACE.fullmatch(between))
