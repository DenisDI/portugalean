"""Extract every reference from the corpus and resolve it against the corpus.

The parser (``ptlaw.parsers.references``) says what the text says. This module
decides what it points at, and is explicit about how it decided:

* ``method`` names the rule that produced the target;
* ``confidence`` is ``high`` only when every level of the target was written out
  or is fixed by an unambiguous relative form ("número anterior");
* whenever context could change the reading (another instrument named earlier in
  the sentence, an elliptical "n.º 2" after another article was cited), the
  reference is ``ambiguous`` and is never counted as a defect.

A reference whose target instrument is not in the corpus is ``not_ingested`` or
``external_named``: unknown is not the same as broken.
"""

from __future__ import annotations

import hashlib
import itertools
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from ptlaw import paths
from ptlaw.analysis import model as M
from ptlaw.corpus import BY_SLUG, CORPUS, NUMBERING_SINCE
from ptlaw.db import connect
from ptlaw.parsers.references import (
    _ACT, _ACT_SUFFIX, _MONTHS, _ORDINAL_NUMBER, _UNREAD_SUFFIX, ACT_TYPES, LEVELS, Citation, Token, _act_info, build_citations,
    complete_article_numbers, fold, known_names_pattern, name_at, tokenize,
)

_SENTENCE_END = re.compile(r"(?<=[\wÀ-ÿ\)»º])[.;]\s+(?=[A-ZÀ-Ý«])")
_UNIT_KEY = {"numero": "n", "alinea": "al", "subalinea": "sub", "item": "item"}
_POSSESSIVE = re.compile(r"\b(?:su[ao]s?|seus?|respe[c]?tiv[oa]s?)\s+$", re.IGNORECASE)
# A sentence that amends or repeals speaks of the act it changes, named or not: "São
# revogados os artigos 13.º-A, 13.º-B ..." (Decreto-Lei n.º 329-A/95, art. 3.º, of the
# Código de Processo Civil), "A nova redacção da alínea h) do n.º 1 do artigo 88.º"
# (Lei n.º 109-B/2001, art. 32.º, of the Código do IRC).
_AMENDING = re.compile(
    r"\b(?:(?:[ée]|são|ficam?|consideram-se)\s+(?:revogad|alterad|aditad|eliminad|suprimid|renumerad|republicad)[oa]s?"
    r"|revogam?(?:-se)?\b|reda[cç]{1,2}ão|aditamento)",
    re.IGNORECASE,
)
_TABLE = re.compile(r"\b(?:tabelas?|anexos?|quadros?|listas?|mapas?|colunas?)\b", re.IGNORECASE)
# "n.º 1 da base xiii da concessão" (DL 394-A/98, annex III, art. 10.º)
# and "n.º 4 das bases XI" (DL 94/2015, art. 25.º) use the bases' own numbering.
_OF_BASE = re.compile(r"\s+(?:da\s+base|das\s+bases)\s+[ivxlcdm]+\b", re.IGNORECASE)
# "nos termos fixados no despacho a que se refere o n.º 2 da presente portaria" (Portaria
# n.º 4/2019, art. 5.º-A); "na alínea d) do n.º 2.º desta portaria": older portarias number their
# provisions 1.º, 2.º with no "artigo", and the wording survives in acts that have articles.
_OF_THE_ACT = re.compile(r"\s*,?\s*(?:d[ao]\s+presente|dest[ae])\s+(?:portaria|despacho|diploma|decreto|lei|regulamento)\b", re.IGNORECASE)
_AMENDING_HEADING = re.compile(r"^\W*(?:revoga|altera|adita|republica)|\brevogat[óo]ri[ao]s?\b|\brevogad[ao]s?\b", re.IGNORECASE)
# The clause itself changes what it cites. Narrower than _AMENDING: "na sua redação atual"
# and "alterada e republicada pela Lei ..." sit in ordinary references too.
_OPERATIVE = re.compile(
    r"\b(?:(?:é|são|ficam?|consideram-se)\s+(?:revogad|alterad|aditad|eliminad|suprimid|renumerad|republicad)[oa]s?\b"
    r"|revogam?(?:-se)?\b|a\s+seguinte\s+reda[cç]{1,2}ão|as\s+seguintes\s+altera[cç][õo]es)",
    re.IGNORECASE,
)


# The citation names a wording in time, not today's text: "artigo 35.º da Lei n.º 6/2006, de 27 de
# fevereiro, na redação que lhe foi conferida pela Lei n.º 31/2012" (Decreto-Lei n.º 158/2006,
# art. 19.º-A); "n.º 9 do artigo 16.º do Código do IRS, na redação anterior à introduzida pela
# presente lei" (Lei n.º 82/2023, art. 236.º). "Na sua redação atual" is today's text and is not here.
_PINNED_WORDING = re.compile(
    r"\s*,?\s*(?:n?a|com\s+a|pela)\s+(?:sua\s+)?reda[cç]{1,2}ão\s+(?:que\s+lhes?\s+foi\s+)?"
    r"(?:dada|conferida|introduzida|anterior|origin[áa]ri?a|original|inicial|primitiva|(?:vigente|em\s+vigor)\s+(?:antes|até|à\s+data|em\s))",
    re.IGNORECASE,
)
# "são repristinados, durante o ano de 2014, o n.º 2 do artigo 65.º da Lei n.º 16/2001, de 22 de
# junho, [...] revogados pelo n.º 1 do artigo 130.º da Lei n.º 55-A/2010" (Lei n.º 83-C/2013,
# art. 225.º): the sentence revives what it cites, because it is repealed.
_REVIVES = re.compile(r"\brepristinad[oa]s?\b", re.IGNORECASE)
# DL 54/2024, art. 27.º: "n.os 4 a 8 do artigo 5.º ..., enquanto estes
# vigorarem por força do n.º 3 do artigo 3.º". The pronoun matters:
# "enquanto vigorarem as tarifas reguladas" (DL 140/2006, art. 40.º)
# limits the tariffs, not the provisions just cited.
_KEPT_IN_FORCE = re.compile(r"\s*,\s*enquanto\s+(?:estes|esses)\s+vigorarem\s+por\s+força\s+d[oa]s?\b", re.IGNORECASE)
# "O disposto nos artigos 3.º a 11.º entra em vigor 60 dias após a data de publicação do presente
# diploma." (Decreto-Lei n.º 312/90, art. 14.º, with no heading): the clause did its work when
# those articles began to apply, eleven years before they were repealed. So did "exceptuados os
# artigos 42.º, 43.º, 89.º e 90.º, que entram imediatamente em vigor" (Decreto-Lei n.º 519-F2/79,
# art. 96.º).
_TAKES_EFFECT = re.compile(r"\s*(?:,\s*que\s+)?entram?\s+(?:imediatamente\s+)?em\s+vigor\b", re.IGNORECASE)
# A decree that regulates one declaration or renewal of a state of emergency lasts as long as it
# does: "Regulamenta a renovação do estado de emergência efetuada pelo Decreto do Presidente da
# República n.º 41-A/2021, de 14 de abril" (Decreto n.º 7/2021, art. 1.º), and no such period can
# "prolongar-se por mais de quinze dias" (Lei n.º 44/86, art. 5.º, n.º 1). DRE shows most of these
# decrees in force. The pattern is their summary.
_EMERGENCY_DECREE = re.compile(
    r"^(?:Regulamenta\s+(?:a\s+(?:aplicação|prorrogação|renovação)\s+d)?o\s+estado\s+de\s+emergência|Procede\s+à\s+execução\s+da\s+declaração\s+do\s+estado\s+de\s+emergência)\b",
    re.IGNORECASE,
)
# After a name the text may say which act approved the thing named: "artigo 27.º da Lei Orgânica de
# Bases da Organização das Forças Armadas (LOBOFA), aprovada pela Lei Orgânica n.º 2/2021, de 9 de
# agosto" (Decreto-Lei n.º 187/2014, art. 2.º). The name alone is also that of the law of 2009,
# which the one of 2021 repealed. The act named does not say which instrument is meant: DRE keeps
# the Código Penal under Decreto-Lei n.º 48/95 and texts call it "aprovado pelo Decreto-Lei
# n.º 400/82", and some name the wrong act ("Código Civil, aprovado pelo Decreto-Lei n.º 67/75",
# Decreto-Lei n.º 116/2008, art. 4.º). So a citation that resolves is left alone, and one that
# does not is not called broken.
_APPROVED_BY = re.compile(r"\s*(?:\([^)]{1,40}\)\s*)?,?\s*aprovad[oa]s?\s+(?:em\s+anexo\s+)?(?:pel[oa]|ao|à)\s+", re.IGNORECASE)
# The acts that amended the one before them are named in passing: "Decreto-Lei n.º 64/2006, de 21 de
# março, alterado pelo Decreto-Lei n.º 113/2014, de 16 de julho, [...] n.os 2 e 3 do artigo 12.º do
# referido diploma" (Portaria n.º 181-D/2015, annex, art. 12.º) cites the decree-law of 2006. Only
# words that follow the act directly count. In "Código do IRC, relativo ao primeiro período de
# tributação [...] em vigor até à alteração promovida pela Lei n.º 30-G/2000, [...] artigo 7.º da
# referida lei" (Lei n.º 114/2017, art. 234.º) the law named last is the one meant.
# More amending acts may come in a list, some under a plural head that is not read as an act:
# "alterado pelos Decretos-Leis n.os 275-A/93, de 9 de Agosto, e 113/95, de 25 de Maio, pela Lei
# n.º 10-B/96, de 23 de Março, pelo Decreto-Lei n.º 190/96, de 9 de Outubro, e pela Lei
# n.º 55-B/2004" (Decreto-Lei n.º 29-A/2011, art. 2.º).
_BY_ACTS = (
    r"pel[oa]s?\s+(?:(?:Leis|Decretos-Leis|Portarias)\s+n\.\s?[ºo°]s\s"
    rf"(?:\d[\w/.-]*+|{_MONTHS}|de|e|[\s,])+\spel[oa]s?\s+)?"
)
_AMENDED_BY = re.compile(
    r"[\s,(]*(?:e\s+)?(?:(?:alterad|republicad)[oa](?:\s+e\s+republicad[oa])?"
    r"|(?:na|com\s+a)\s+redac?ção\s+(?:que\s+lhe\s+foi\s+)?(?:dada|conferida|introduzida|republicada)"
    rf"|com\s+as\s+alterações\s+introduzidas)\s+{_BY_ACTS}",
    re.IGNORECASE,
)
_AND_BY = re.compile(rf"[\s,]*(?:e\s+)?{_BY_ACTS}", re.IGNORECASE)
# "o revogado artigo 5.º": the text itself says what it cites is repealed.
_CALLED_REPEALED = re.compile(r"\b(?:já\s+)?revogad[oa]s?\s+$", re.IGNORECASE)
# An article that says from when, or to which facts, the act applies speaks of the law as it
# stood or as the act changed it: "Os alvarás e licenças que se encontrem nas situações previstas
# nos n.os 7 e 8 do artigo 38.º do Decreto-Lei n.º 35/2004" (Lei n.º 34/2013, art. 64.º, "Norma
# transitória"); "Os artigos 26.º, 28.º-A e 28.º-B vigoram até ao dia 31 de dezembro de 2020"
# (Decreto-Lei n.º 10-A/2020, art. 37.º-A, "Vigência"). The heading has to be about the act:
# "Informação na vigência do contrato" and "Produção de efeitos das penas" are about other things,
# and "Sobretaxa extraordinária [cessou vigência]" (Código do IRS, art. 72.º-A) is DRE's remark.
_TEMPORAL_HEADING = re.compile(
    r"^\W*(?:(?:entrada\s+em\s+vigor|produção\s+de\s+efeitos|(?:cessação\s+de\s+)?vigência|aplicação\s+no\s+tempo|eficácia)(?:\s*(?:,|e)\s*)?)+\W*$", re.IGNORECASE
)
_TRANSITIONAL_HEADING = re.compile(r"transit[óo]ri", re.IGNORECASE)
# The budget of one year, and the acts that carry it out: "Orçamento do Estado para 2011", "Normas
# de execução do Orçamento do Estado para 2016", "Orçamento da Região Autónoma dos Açores para o
# ano de 2021". Such an act is written for its year: "suspendendo-se, durante o período referido
# no n.º 1, o disposto no n.º 9 do artigo 55.º da Lei n.º 12-A/2008, de 27 de Fevereiro" (Lei
# n.º 55-A/2010, art. 26.º) cites a provision that stayed in force until 2014.
# DRE names one of them without the preposition: "Orçamento do Estado 2015" (Lei n.º 82-B/2014).
_BUDGET_YEAR = re.compile(r"\bOrçamento\b.*?\b(?:para\s+(?:o\s+ano\s+de\s+)?|do\s+Estado\s+)((?:19|20)\d\d)\b", re.IGNORECASE)
# "Todas as referências e remissões feitas em diplomas legais ou regulamentares para o n.º 5 do
# artigo 219.º do Código de Processo Civil consideram-se feitas para o n.º 14 do artigo 246.º do
# mesmo diploma" (Decreto-Lei n.º 87/2024, art. 12.º): the clause names the old provision on purpose.
_REFERENCES_TO = re.compile(r"\b(?:refer[êe]ncias|remiss[õo]es)\b[^;:]{0,200}?\b(?:para|a|ao|aos|à|às)\s+(?:[oa]s?\s+)?$", re.IGNORECASE)
# A clause may instead say how a reference made IN the provision it cites is to be read: "As
# referências à aprovação de decreto-lei no n.º 1 do artigo 20.º, no artigo 22.º, [...] e no artigo
# 148.º consideram-se feitas ao decreto-lei referido no número anterior" (Lei n.º 52/2008, art. 184.º,
# n.º 2, whose artigos 1.º a 159.º Lei n.º 62/2013 repealed); "a referência efetuada no n.º 5 do
# artigo 251.º da Lei Geral do Trabalho em Funções Públicas [...] considera-se feita ao reitor da UL"
# (Decreto-Lei n.º 141/2015, art. 6.º, n.º 1). It names the provision to find the words it replaces,
# and once that provision is repealed it has nothing left to read. The citation comes between the
# keyword and the verb, after "no" or "nos"; a citation after the verb is where the references now go.
# Not "As referências às entidades a que aludem as alíneas a) e b) do n.º 3 do artigo 16.º da Lei
# n.º 2/2004 [...] reportam-se aos departamentos regionais" (Decreto Legislativo Regional
# n.º 2/2005/A, art. 9.º), where the provision cited says what the references are to.
_REFERENCES_IN = re.compile(r"\b(?:refer[êe]ncias?|remiss(?:ão|[õo]es))\b(?:(?!\b(?:consideram?|entendem?|reportam?|têm|tem)-se\b)[^;:])*?\bn[oa]s?\s+$", re.IGNORECASE)
_MADE_TO = re.compile(r"\b(?:consideram?|entendem?)-se\s+(?:feit|efe(?:c)?tuad|reportad)[oa]s?\b|\breportam?-se\b", re.IGNORECASE)
# The act that repeals may say what becomes of the references to what it repeals: "Todas as
# referências aos diplomas ora revogados entendem-se feitas para as correspondentes normas da
# presente lei" (Lei n.º 35/2014, art. 42.º, n.º 3); "As remissões legais e regulamentares para os
# diplomas identificados no artigo seguinte consideram-se feitas para o presente decreto-lei"
# (Decreto-Lei n.º 102-D/2020, art. 16.º); "As referências feitas para os decretos-leis que agora
# se revogam consideram-se efectuadas para o presente decreto-lei" (Decreto-Lei n.º 194/2006,
# art. 46.º). Not the references an act makes itself ("As remissões do presente diploma para
# disposições legais e para actos legislativos supervenientemente revogados", Decreto Legislativo
# Regional n.º 29/2010/A, art. 207.º), and not those to European law ("para as Diretivas revogadas
# pela Diretiva 2009/138/CE", Lei n.º 147/2015, art. 33.º).
_REDIRECTS = re.compile(
    # "remeterem para preceitos legais revogados pelo presente decreto-lei, entende-se
    # que a remissão vale ..." (DL 10/2015 and DL 486/99, both art. 14.º).
    r"\bremeterem\s+para\s+(?:os\s+)?preceitos\s+(?:legais\s+)?revogados\s+"
    r"(?:pel[oa]\s+presente|por\s+est[ae])\s+(?:decreto-lei|lei),\s+"
    r"entende-se\s+que\s+a\s+remissão\s+(?:vale|valerá)\s+para\s+as\s+correspondentes\s+disposições\b|"
    r"\b(?:refer[êe]ncias|remiss[õo]es)\b(?!\s+d[oa]\s+presente\s+\w+\s+para\b)[^.;:]{0,220}?"
    r"(?:\b(?:diplomas?|normas?|preceitos?|disposições|legislação|ac?tos\s+legislativos|decretos-leis|leis|portarias|regimes?)\b[^.;:]{0,60}?"
    r"\b(?:revogad[oa]s?|que\s+(?:agora|ora)\s+se\s+revogam)\b|\bidentificad[oa]s\s+no\s+artigo\s+(?:seguinte|anterior)\b)"
    r"[^.;:]{0,160}?(?:\b(?:consideram|entendem|têm)-se\b|\bdevem\s+(?:considerar|entender|ter)-se\b)",
    re.IGNORECASE,
)
# The same clause may name the old act by its number instead of calling it repealed: "As remissões
# constantes de disposições legais, regulamentares ou administrativas para o Decreto-Lei n.º 94-B/98,
# de 17 de abril, consideram-se feitas para as correspondentes normas do RJASR" (Lei n.º 147/2015,
# art. 33.º); "remissões feitas para o Decreto-Lei n.º 3/2008, de 7 de janeiro, alterado pela Lei
# n.º 21/2008, de 12 de maio, consideram-se feitas para o presente decreto-lei" (Decreto-Lei
# n.º 54/2018, art. 38.º: the second act is named as the amendment of the first and is not redirected).
# What counts is that the act named is what the references are made TO, as a whole, and that they are
# read as references to the new act or to its corresponding provisions. Each of these is something
# else: "referências feitas ao ICP [...] na Lei n.º 55/2012 [...] consideram-se feitas à Autoridade
# Nacional de Comunicações" (Lei n.º 74/2020, art. 8.º) and "referências a «zonas críticas», constantes
# do Decreto-Lei n.º 124/2006" (Decreto-Lei n.º 82/2021, art. 79.º) are about a term of the old act;
# "referências feitas nos n.os 4 a 8 do artigo 5.º do Decreto-Lei n.º 10-A/2020" (Decreto-Lei n.º 54/2024,
# art. 27.º) are to articles; "referências ao Decreto-Lei n.º 550/99 [...], constantes das normas que se
# mantêm em vigor na Portaria n.º 1165/2000" (Lei n.º 11/2011, art. 37.º) are limited to some places;
# "referências legais ao Decreto-Lei n.º 555/99 [...] consideram-se feitas às correspondentes disposições
# legais decorrentes das alterações introduzidas pelo presente decreto-lei" (Decreto-Lei n.º 136/2014,
# art. 7.º) leaves the old act in force. So the words between the keyword and the act, and between the
# act and the verb, are a short list of known ones, and any other word makes it a clause not read.
_BY_NUMBER_TO = r"(?:para|ao|aos|à|às|a)\s+(?:[oa]s?\s+)?"
_BY_NUMBER_HEAD = re.compile(
    r"(?:[\s,]+(?:referências|remissões|feitas?|efetuadas?|efectuadas?|realizadas?|legais|regulamentares|administrativas|contratuais|ou|e|"
    r"existentes|constantes|de|em|na|disposições|lei|regulamento|qualquer|outro|ato|acto|diplomas?|legislativos|legislação|vigor))*"
    rf"[\s,]+{_BY_NUMBER_TO}",
    re.IGNORECASE,
)
# What may follow an act before the next one or the verb: "na sua redação atual", the act that
# amended it (named, not redirected), "designadamente no âmbito da legislação dos financiamentos
# comunitários" (Portaria n.º 207/2020, art. 22.º). A term in guillemets may take the place of an
# act: "e à «mobilidade especial»" (Lei n.º 80/2013, art. 48.º).
_BY_NUMBER_TAIL = re.compile(
    r",?\s+na\s+(?:sua\s+)?(?:(?:atual|actual)\s+reda[çc][ãa]o|reda[çc][ãa]o\s+(?:atual|actual))"
    r"|,?\s+designadamente\s+no\s+âmbito\s+d[ao]s?\s+[^,.;:()]{1,80}",
    re.IGNORECASE,
)
_BY_NUMBER_AMENDED = re.compile(r",?\s+alterad[oa]\s+pel[oa]\s+", re.IGNORECASE)
_BY_NUMBER_NEXT = re.compile(rf",?\s+(?:e|ou)\s+{_BY_NUMBER_TO}", re.IGNORECASE)
_BY_NUMBER_TERM = re.compile(r"«[^»]{1,60}»")
_BY_NUMBER_SKIP = re.compile(r"[\s,]*")
# What the clause says the references become: the new act or its corresponding provisions, and not
# what the act changes in another one, and not for some cases only.
_BY_NUMBER_BECOME = re.compile(r"\b(?:presente|correspondentes|equivalentes)\b", re.IGNORECASE)
_BY_NUMBER_NOT_BECOME = re.compile(
    r"\balteraç|\bintroduzid|\b(?:apenas|somente|unicamente|exceto|exceção|salvo|desde\s+que|quando|enquanto|sempre\s+que|na\s+medida|na\s+parte|no\s+que\s+respeita|relativamente)\b",
    re.IGNORECASE,
)


def _redirected_by_number(text: str) -> list[dict]:
    """The acts that a clause in ``text`` names by number and says references to them are to be
    read as references to what replaces them (act info as ``_act_info`` gives it; [] if none)."""
    acts: list[dict] = []
    for keyword in re.finditer(r"\b(?:refer[êe]ncias|remiss[õo]es)\b", text, re.IGNORECASE):
        head = _BY_NUMBER_HEAD.match(text, keyword.end())
        if not head:
            continue
        pos, found = head.end(), []
        while True:
            act = _ACT.match(text, pos)
            term = None if act else _BY_NUMBER_TERM.match(text, pos)
            if not (act or term):
                break
            if act:
                found.append(_act_info(act))
            pos = (act or term).end()
            while True:
                step = _BY_NUMBER_TAIL.match(text, pos)
                if step:
                    pos = step.end()
                    continue
                amended = _BY_NUMBER_AMENDED.match(text, pos)
                by = _ACT.match(text, amended.end()) if amended else None
                if not by:
                    break
                pos = by.end()
            following = _BY_NUMBER_NEXT.match(text, pos)
            if not following:
                break
            pos = following.end()
        verb = _READ_AS.match(text, _BY_NUMBER_SKIP.match(text, pos).end())
        if not (found and verb):
            continue
        become = re.split(r"[.;]\s", text[verb.end() : verb.end() + 300], maxsplit=1)[0]
        if _BY_NUMBER_BECOME.search(become) and not _BY_NUMBER_NOT_BECOME.search(become):
            acts.extend(info for info in found if info not in acts)
    return acts
# An act that amends another may print the whole of it again: "É republicado, em anexo ao presente
# decreto-lei, do qual faz parte integrante, o Decreto-Lei n.º 555/99, de 16 de dezembro, com a
# redação atual" (Decreto-Lei n.º 136/2014, art. 10.º). The act named first is the one reprinted:
# "a Lei Tutelar Educativa, aprovada em anexo à Lei n.º 166/99, de 14 de setembro" (Lei n.º 4/2015,
# art. 5.º). "São republicados" prints several, and which annex is which was not read.
# A time limit counted from the act's own publication or entry into force orders something once:
# "As portarias referidas no artigo 16.º, no n.º 4 do artigo 47.º [...] são publicadas no prazo
# de 60 dias após a publicação da presente lei" (Lei n.º 52/2008, art. 184.º, n.º 3, whose
# artigos 1.º a 159.º Lei n.º 62/2013 repealed five years later). Not a limit counted from another
# act: "no prazo máximo de um ano contado a partir da data da publicação da portaria referida no
# número anterior" (Decreto-Lei n.º 111/91, art. 5.º).
_OWN_DEADLINE = re.compile(
    r"\bno\s+prazo\s+(?:máximo\s+)?de\s+(\d+|uma?|dois|duas|três|seis)\s+(dias|m[eê]s(?:es)?|anos?)(?:\s+(?:úteis|corridos))?,?\s+"
    r"(?:após|a\s+contar\s+d[ao]|a\s+partir\s+d[ao]|contad[oa]s?\s+(?:a\s+partir\s+)?d[ao])\s*(?:a\s+)?(?:data\s+d[ae]\s+)?"
    r"(?:publicação|entrada\s+em\s+vigor)\s+d(?:a\s+presente|o\s+presente|est[ae])\s+\w",
    re.IGNORECASE,
)
_SMALL_NUMBER = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3, "seis": 6}
# In a list of articles each followed by its números, a número between two articles belongs to
# the one before it: "nos artigos 10.º, 12.º, n.º 2, 14.º, n.º 1, 20.º, 21.º, 22.º, 24.º, 25.º,
# n.os 4, 6 e 8, 33.º, n.º 2, e 36.º, n.º 2" (Decreto-Lei n.º 106/98, art. 32.º), where artigo
# 25.º has those números and artigo 33.º has two.
_ARTICLE_THEN = re.compile(r"\d\.º(?:-[A-Z]{1,3})?,\s*$")
_THEN_ARTICLE = re.compile(r"\s*,\s*\d+\.º")
_REPUBLISHES = re.compile(r"\bÉ\s+republicad[oa]\b[^\n]{0,500}")
# Where the clause prints several acts, or names the act before the verb, it does not say which
# annex is which in a form to follow: "[os Decretos Legislativos Regionais n.os 50/2006/A, ...,
# 12/2008/A, de 19 de Maio, e 41/2008/A] com as alterações agora introduzidas, são republicados,
# respectivamente, como anexos I, II, III, IV, V, VI e VII" (Decreto Legislativo Regional
# n.º 17/2009/A, art. 23.º); "O Decreto-Lei n.º 168/97, de 4 de Julho, é republicado em anexo com
# as devidas alterações" (Decreto-Lei n.º 57/2002, art. 5.º). There the text of the annex decides.
_REPUBLISHED = re.compile(r"\b(?:é|são)\s+republicad[oa]s?\b", re.IGNORECASE)
_ACT_NUMBER = re.compile(rf"(?<![\w/])(\d{{1,4}}(?:{_ACT_SUFFIX})?)/(\d{{4}}|\d{{2}})(?:/([AM12]))?(?![\w/])", re.IGNORECASE)
_READ_AS = re.compile(r"\b(?:consideram|entendem|têm|reportam)-se\b|\bdevem\s+(?:considerar|entender|ter)-se\b|\bpassam\s+a\s+(?:considerar|entender)-se\b", re.IGNORECASE)
# A clause may repeal an act as a whole without DRE recording it: "São revogados: a) O Decreto-Lei
# n.º 381/98, de 27 de novembro, alterado pelos Decretos-Leis n.os 20/2007, de 23 de janeiro, e
# 288/2009, de 8 de outubro, com exceção do artigo 33.º e do artigo 38.º, que se mantêm em vigor até
# à entrada em vigor do despacho e da portaria [...]" (Decreto-Lei n.º 171/2015, art. 38.º); "É
# revogada a Portaria n.º 550-E/2004, de 21 de maio, na sua redação atual, e a Portaria n.º 91/2012,
# de 30 de março" (Portaria n.º 242/2012, art. 32.º). DRE shows every article of both in force. The
# clause is read only where the sentence begins with the verb and each act is named as a whole,
# followed by nothing but its date, its wording, the acts that amended it and the articles it keeps.
# Each of these says more: "Sem prejuízo do disposto no artigo anterior, é revogado o Decreto-Lei
# n.º 145/2009" (Decreto-Lei n.º 29/2024, art. 53.º), whose artigo 52.º keeps parts of it in force;
# "com exceção do n.º 1 do artigo 44.º-A" (Decreto-Lei n.º 139/2019, art. 39.º) keeps part of an
# article; "com efeitos a partir de 31 de julho de 2017" (Portaria n.º 181/2017, art. 8.º) and "de
# acordo com a calendarização de produção de efeitos fixada no artigo seguinte" (Decreto-Lei
# n.º 55/2018, art. 37.º) put the repeal off.
_REPEAL_VERB = re.compile(r"(?:^|[\r\n])[ \t]*(?:\d+[ \t]*-[ \t]*)?(?:É[ \t]+revogad[oa]|São[ \t]+revogad[oa]s|Revogam?-se)\b[ \t]*:?", re.IGNORECASE)
_REPEAL_END = re.compile(r"\.(?=\s*(?:$|[\r\n]))|[\r\n]+\s*\d+\s*-\s")
# What comes before each act of the list: the verb, "; b) O", ", e a".
_REPEALED_ITEM = re.compile(r"(?:\A\s*|[:;,]\s*|[\r\n]\s*|\s+e\s+)(?:[a-z]{1,2}\)\s*)?[oa]s?\s+\Z", re.IGNORECASE)
# Where the words about one act end: "; b)", a line break before "c)", or another thing repealed,
# as in "e o n.º 5.º da Portaria n.º 83/98" (Portaria n.º 195/98). Not "a" between two articles:
# "com excepção dos artigos 16.º a 22.º e 29.º" (Decreto-Lei n.º 18/2008, art. 14.º).
_REPEALED_ITEM_END = re.compile(r";|[\r\n]|[,;]?\s+(?:e\s+)?[oa]s?\s+(?=[^\d\s])", re.IGNORECASE)
_REPEALED_TAIL_WORD = re.compile(
    r"na|sua|reda[cç]{1,2}ão|atual|actual|(?:alterad|republicad|re(?:c)?tificad)[oa]s?|pel[oa]s?|e|de"
    r"|janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro"
    r"|n\.\s?[ºo°]s?|n\.os|leis|decretos-leis|decretos|legislativos|regionais|regulamentares|portarias|declara[cç](?:ão|ões)|re(?:c)?tificação"
    r"|\d[\d.]*(?:-[a-z]{1,2}\d*)?(?:/\d{2,4}(?:/[am12])?)?",
    re.IGNORECASE,
)
_REPEAL_KEEPS = re.compile(r"[,\s]+com\s+exce(?:p)?ção\s+(.*?)(?:,\s*(?:os\s+quais|que)\s+se\s+mant[eêé]m\s+em\s+vigor\b.*)?\Z", re.IGNORECASE | re.DOTALL)
_KEPT_WORD = re.compile(r"d[oa]s?|n[oa]s?|disposto|seus?|artigos?|e|a|\d+\.º(?:-[A-Z]{1,3})?", re.IGNORECASE)
# Words by which the repealing act keeps something of what it repeals: "A regulamentação vigente e
# relativa aos decretos-leis revogados nos termos do artigo anterior, bem como as respetivas
# disposições sancionatórias, mantém-se em vigor" (Decreto-Lei n.º 15/2022, art. 306.º), under which
# DRE keeps artigo 8.º-A of Decreto-Lei n.º 138-A/2010 in force.
_KEEPS_IN_FORCE = re.compile(
    r"\bmant[eéê]m-se\b[^.;]{0,40}?\b(?:vigor|vigência|aplica)|\bcontinua(?:m)?\s+(?:em\s+vigor|a\s+(?:vigorar|aplicar|ser\s+aplicáve|produzir))|\bsubsiste(?:m)?\b",
    re.IGNORECASE,
)
# A line that names the repealed act again and puts the repeal off or keeps part of it.
_PUTS_OFF = re.compile(r"efeito|vigor|aplica|prejuízo|exce(?:p)?[çc]|salvo|transit", re.IGNORECASE)


def _kept_articles(words: str) -> set[str] | None:
    """The article designations in "do artigo 33.º e do artigo 38.º" or "dos artigos 16.º a 22.º e
    29.º" (None if the words keep anything else)."""
    tokens = re.findall(r"[^\s,]+", words)
    if not re.search(r"\bartigos?\b", words, re.IGNORECASE) or not all(_KEPT_WORD.fullmatch(token) for token in tokens):
        return None
    kept: set[str] = set()
    previous, ranged = "", False
    for token in tokens:
        number = re.fullmatch(r"(\d+)\.º(-[A-Z]{1,3})?", token)
        if number:
            designation = number.group(1) + (number.group(2) or "")
            if ranged and previous.isdigit() and designation.isdigit():
                kept.update(str(n) for n in range(int(previous), int(designation) + 1))
            kept.add(designation)
            previous, ranged = designation, False
        elif token.lower() == "a":
            ranged = True
    return kept


def _whole_act_repeals(text: str) -> list[tuple[dict, frozenset[str], tuple[int, int]]]:
    """The acts that a clause in ``text`` repeals as a whole: (act info as ``_act_info`` gives it,
    the designations of the articles the clause keeps, the span of the clause)."""
    out = []
    for verb in _REPEAL_VERB.finditer(text):
        end = _REPEAL_END.search(text, verb.end())
        span = (verb.start(), end.start() if end else len(text))
        clause = text[verb.end() : span[1]]
        for act in _ACT.finditer(clause):
            if not _REPEALED_ITEM.search(clause, 0, act.start()):
                continue
            tail = _REPEALED_ITEM_END.split(clause[act.end() :], maxsplit=1)[0]
            kept: set[str] | None = set()
            keeps = _REPEAL_KEEPS.search(tail)
            if keeps:
                kept = _kept_articles(keeps.group(1))
                tail = tail[: keeps.start()]
            words = re.findall(r"[^\s,()]+", _ACT.sub(" ", tail))
            if kept is not None and all(_REPEALED_TAIL_WORD.fullmatch(word) for word in words):
                out.append((_act_info(act), frozenset(kept), span))
    return out


def _act_number(numero: str | None) -> tuple[str, str]:
    """DRE's number field as (number, region or series): "519-F2/79" -> ("519-f2", ""),
    "12/2014/M" -> ("12", "m"), "328/2024/1" -> ("328", "1")."""
    parts = (numero or "").strip().lower().split("/")
    return re.sub(r"[ .]", "", parts[0]), parts[2] if len(parts) == 3 else ""


# "Aprova o Código de Procedimento e de Processo Tributário" (sumário of Decreto-Lei
# n.º 433/99, which DRE lists as "Código de Procedimento e Processo Tributário - CPPT");
# "É aprovado o Regime Geral das Infracções Tributárias anexo à presente lei" (Lei
# n.º 15/2001, art. 1.º). "É aprovada a alteração ao Código ..." names nothing.
# "... ao Decreto-Lei n.º 433/99, de 26 de outubro, que aprova o Código ..." speaks of another act.
_APPROVES = re.compile(r"(?<!que\s)\b(?:aprova|(?:é|são)\s+aprovad[oa]s?)\s*,?\s+(?:em\s+anexo[^,;.]{0,80},\s+)?[oa]s?\s+(?:nov[oa]s?\s+)?", re.IGNORECASE)
# Where a name may stop. "Aprova o Regulamento de Aplicação do Regime de Ajudas ..." goes
# on in words that a citation of it would not be read with: not learned.
_NAME_ENDS = re.compile(r"\s*(?:[,.;:(]|$|e\s|que\s|anex|em\s+anexo|publicad|abreviad|aprovad|-\s)")
# "aprova o Código do Imposto Municipal sobre Imóveis e o Código do Imposto Municipal sobre
# as Transmissões Onerosas de Imóveis" (sumário of Decreto-Lei n.º 287/2003)
_AND_ANOTHER = re.compile(r"\s*(?:,|e)\s+[oa]s?\s+(?:nov[oa]s?\s+)?")


def _approved_names(text: str) -> list[str]:
    """The names under which ``text`` says an instrument is approved."""
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text or ""))
    names = []
    for match in _APPROVES.finditer(text):
        position = match.end()
        while True:
            name = name_at(text, position)
            if name is None or not _NAME_ENDS.match(text, position + len(name)):
                break
            # "É aprovado o Estatuto, anexo ao presente diploma" names any statute.
            if len(name.split()) >= (2 if name.startswith("Código") else 3):
                names.append(name)
            more = _AND_ANOTHER.match(text, position + len(name))
            if more is None:
                break
            position = more.end()
    return names


def _name_key(name: str) -> str:
    """How instrument names are compared: folded, and blind to the letters that the 1990
    spelling agreement dropped. Lei n.º 15/2001 approved the "Regime Geral das Infracções
    Tributárias"; today's texts cite the "Regime Geral das Infrações Tributárias"."""
    return re.sub(r"[cp](?=[ct])", "", fold(name))


def _designation_names(name: str) -> list[str]:
    """How an instrument may be cited by name, from DRE's designation:
    "Código de Procedimento e Processo Tributário - CPPT" also goes by the part before the dash."""
    name = re.sub(r"\s+", " ", name or "").strip()
    head = re.sub(r"\s+-\s+[A-ZÀ-Ý]{2,10}$", "", name)
    return [name] if head == name else [name, head]


@dataclass
class Unit:
    id: str
    kind: str
    designation: str
    start: int
    end: int
    parent: "Unit | None"
    children: list["Unit"]


class Corpus:
    """Read-only view of the normalized provisions, indexed for resolution."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.instruments = {row["id"]: dict(row) for row in conn.execute("SELECT * FROM instrument")}
        self.by_slug = {inst["slug"]: inst for inst in self.instruments.values()}
        self.prov: dict[str, sqlite3.Row] = {}
        self.articles: dict[tuple[str, int], list[str]] = defaultdict(list)  # (instrument, body) -> ids in order
        self.children: dict[str, list[str]] = defaultdict(list)
        # Articles in which a número or alínea designation occurs twice: they carry the
        # wording of other provisions, and their own numbering cannot be told from it.
        self.repeating: set[str] = set()
        # Articles the normalizer keeps under DRE's fragment id, where no citation reaches them:
        # how many more a body has with a number, and the labels it did not read as an article.
        self.twins: Counter[tuple[str, int, str]] = Counter()
        self.unread: dict[tuple[str, str], str] = {}
        self.unlabelled: dict[tuple[str, int, str], str] = {}
        for row in conn.execute("SELECT * FROM provision ORDER BY instrument_id, ord"):
            self.prov[row["id"]] = row
            if "~" in row["id"] and row["article_id"]:
                self.repeating.add(row["article_id"])
            if row["kind"] == "artigo" and "#b" in row["id"]:
                self.articles[(row["instrument_id"], row["body"])].append(row["id"])
            elif row["kind"] == "artigo" and row["designation"]:
                self.twins[(row["instrument_id"], row["body"], row["designation"])] += 1
            elif row["kind"] == "artigo" and (bare := _BARE_ARTICLE_LABEL.match(row["label"] or row["dre_identificacao"] or "")):
                number = bare.group(1) + (f"-{bare.group(2)}" if bare.group(2) else "")
                if row["label"]:
                    self.unread[(row["instrument_id"], number)] = row["label"].strip()
                else:
                    self.unlabelled[(row["instrument_id"], row["body"], number)] = row["dre_identificacao"]
            elif row["provenance"] == "derived:text":
                self.children[row["parent_id"]].append(row["id"])
        # Instruments with at least one article in force.
        self.alive = {self.prov[ids[0]]["instrument_id"] for ids in self.articles.values() if any(self.prov[i]["status"] == "in_force" for i in ids)}
        self.article_pos = {
            art: (key, index) for key, ids in self.articles.items() for index, art in enumerate(ids)
        }
        # The article numbers of each body, without their suffixes ("13-A" counts as 13).
        self.numbers: dict[tuple[str, int], set[int]] = defaultdict(set)
        for key, ids in self.articles.items():
            for art in ids:
                number = re.match(r"\d+", self.prov[art]["designation"] or "")
                if number:
                    self.numbers[key].add(int(number.group(0)))
        # Names by which the corpus instruments are cited, e.g. "Código Civil" -> cc.
        self.names: dict[str, str] = {}
        for entry in CORPUS:
            if entry.slug in self.by_slug:
                for name in entry.code_names:
                    self.names[name] = entry.slug
        self.names_folded = {_name_key(name): slug for name, slug in self.names.items()}
        self.known_pattern = known_names_pattern(self.names)
        # For the corpus entries, which body a name or a number means was checked by
        # reading (ptlaw/corpus.py). For every other instrument nobody did: there the
        # body is the one that has the cited article, and two candidates are a doubt.
        self.checked = {inst["id"] for inst in self.instruments.values() if inst["slug"] in BY_SLUG}
        self.bodies: dict[str, list[int]] = defaultdict(list)
        for inst_id, body in sorted(self.articles):
            self.bodies[inst_id].append(body)
        # The other instruments are known by DRE's designation, matched whole, and by the
        # name under which their own summary or first articles approve them.
        self.designations: dict[str, list[str]] = defaultdict(list)
        self.approved: set[tuple[str, str]] = set()  # (name, instrument): the name of what it approves
        for inst in self.instruments.values():
            if inst["id"] not in self.checked:
                approved = _approved_names(inst["sumario"])
                for designation in ("1", "2", "unico"):
                    first = self.prov.get(f"{inst['id']}#b0/art-{designation}")
                    approved += _approved_names(first["text"]) if first is not None else []
                self.approved.update((_name_key(name), inst["id"]) for name in approved)
                for key in {_name_key(name) for name in _designation_names(inst["name"]) + approved}:
                    self.designations[key].append(inst["id"])
        self.by_number: dict[tuple[str, str], list[dict]] = defaultdict(list)
        for inst in self.instruments.values():
            if inst["acronimo"] and inst["numero"]:
                self.by_number[(inst["acronimo"], _act_number(inst["numero"])[0])].append(inst)
        self.catalog: dict[tuple[str, str], list[sqlite3.Row]] = defaultdict(list)
        for row in conn.execute("SELECT * FROM catalog WHERE error IS NULL AND numero IS NOT NULL"):
            self.catalog[(row["acronimo"], _act_number(row["numero"])[0])].append(row)
        # Annexes that reprint another act of the corpus: (instrument, body) -> that act. Only
        # where one clause republishes one act into the only annex that has articles.
        self.reprints: dict[tuple[str, int], str] = {}
        for inst_id, bodies in list(self.bodies.items()):
            if inst_id in self.checked or bodies != [0, 1]:
                continue
            clauses = [(art, match) for art in self.articles[(inst_id, 0)] for match in _REPUBLISHES.finditer(self.prov[art]["text"] or "")]
            if len(clauses) != 1:
                continue
            # The sentence only: "... o RGICSF, com a redação introduzida pela presente lei. 2 - Para
            # efeitos de republicação, onde se lê ..." (Lei n.º 23-A/2022) goes on to other acts.
            sentence = re.split(r"\.\s+(?=\d+\s*-\s)", _SENTENCE_END.split(clauses[0][1].group(0))[0])[0]
            act = _ACT.search(sentence)
            homes = _acts_numbered(self, _act_info(act)) if act else []
            if len(homes) == 1 and homes[0]["id"] != inst_id:
                self.reprints[(inst_id, 1)] = homes[0]["id"]
        self._reprints_by_text()
        self._designations: dict[str, set[str]] = {}
        # Acts that say how references to what they repeal are to be read, by the address under
        # which DRE's notes name them, and the articles each of them repealed last.
        redirecting: dict[str, str] = {}
        # The same, where the clause names the old act by its number: the address of the act with the
        # clause -> the instruments it names -> the label. An act that names Lei A and repeals Lei B
        # too says nothing of B. A number that two instruments carry names neither.
        redirecting_acts: dict[str, dict[str, str]] = {}
        for (inst_id, body), ids in self.articles.items():
            inst = self.instruments[inst_id]
            if (inst_id, body) in self.reprints or not inst["original_url"]:
                continue
            for art in ids:
                if _REDIRECTS.search(self.prov[art]["text"] or ""):
                    redirecting.setdefault(inst["original_url"], f"{self.prov[art]['label']} of {inst['name']}")
                for info in _redirected_by_number(self.prov[art]["text"] or ""):
                    named = _acts_numbered(self, info)
                    if len(named) == 1 and named[0]["id"] != inst_id:
                        redirecting_acts.setdefault(inst["original_url"], {}).setdefault(named[0]["id"], f"{self.prov[art]['label']} of {inst['name']}")
        self.redirected: dict[str, str] = {}
        self.repealed_by: dict[str, str] = {}  # provision -> the address of the act that repealed it
        # DRE's newest note on each article, and the day the first act that changed it took effect.
        self.newest_note = {row["provision_id"]: row for row in conn.execute("SELECT provision_id, action, amending_url, amending_title, effective_date FROM amendment WHERE seq = 0")}
        self.first_changed = {row[0]: row[1] for row in conn.execute("SELECT provision_id, min(effective_date) FROM amendment GROUP BY provision_id HAVING count(*) = count(effective_date)")}
        self.added_on = {row[0]: row[1] for row in conn.execute("SELECT provision_id, min(effective_date) FROM amendment WHERE action = 'aditado' AND effective_date IS NOT NULL GROUP BY provision_id")}
        # Articles with repeal notes on more than one day: the first day of the newest run of
        # repeal notes, and the first day of any repeal note ("" when one of them has no day).
        self.first_repealed: dict[str, tuple[str, str]] = {}
        notes: dict[str, list] = {}
        for row in conn.execute("SELECT provision_id, action, effective_date FROM amendment WHERE action != 'retificado' ORDER BY provision_id, seq"):
            notes.setdefault(row[0], []).append((row[1], row[2]))
        for article, newest_first in notes.items():
            days = [day for action, day in newest_first if action == "revogado"]
            if len(set(days)) > 1:
                run = days[: next((i for i, (action, _) in enumerate(newest_first) if action != "revogado"), len(newest_first))]
                self.first_repealed[article] = tuple("" if None in some or not some else min(some) for some in (run, days))
        self._repealed_whole: dict[str, str] = {}
        # A clause that names the act by number is not read for an article that another act had
        # repealed before: Decreto-Lei n.º 94-B/98, artigo 178.º, which Decreto-Lei n.º 72/2008,
        # artigo 6.º, n.º 2, alínea d), repealed in 2009, is cited by Decreto-Lei n.º 183/88, artigo 8.º,
        # n.º 1, and Lei n.º 147/2015, artigo 33.º, which repealed the rest in 2016, says nothing
        # of what was already gone. So every repeal note of the article has to be the clause's act.
        repealers: dict[str, set[str]] = defaultdict(set)
        for row in conn.execute("SELECT provision_id, amending_url FROM amendment WHERE action = 'revogado'"):
            repealers[row["provision_id"]].add(row["amending_url"])
        for row in conn.execute("SELECT provision_id, amending_url FROM amendment WHERE action = 'revogado' ORDER BY provision_id, seq DESC"):
            # The newest note is the first.
            by_number = redirecting_acts.get(row["amending_url"], {}).get(self.prov[row["provision_id"]]["instrument_id"], "") if repealers[row["provision_id"]] == {row["amending_url"]} else ""
            self.redirected[row["provision_id"]] = redirecting.get(row["amending_url"]) or by_number
            self.repealed_by[row["provision_id"]] = row["amending_url"]
        # Acts that a clause of another act repeals as a whole where DRE recorded nothing of it:
        # the act -> (the clause, the designations of the articles it keeps).
        self.repeal_clause: dict[str, tuple[str, frozenset[str]]] = {}
        self._read_repeal_clauses(repealers)

    def _read_repeal_clauses(self, repealers: dict[str, set[str]]) -> None:
        """Fill ``repeal_clause`` from the clauses ``_whole_act_repeals`` reads, in articles in force.
        DRE may have left an act in force on purpose, so a clause counts only where DRE shows its
        repeal on no article of the act, no article was changed after the clause was published,
        and the repealing act names the act nowhere else but to repeal it, and keeps nothing in
        force: "1 - É revogado o Decreto-Lei n.º 564/99, de 21 de dezembro. 2 - Sem prejuízo do
        disposto no número anterior, até à regulação das matérias [...], continua a aplicar-se, com
        as necessárias adaptações, o regime previsto do Decreto-Lei n.º 564/99" (Decreto-Lei
        n.º 111/2017, art. 22.º), whose artigo 20.º names it again for the staff of its career."""
        found: dict[str, list[tuple[str, frozenset[str], tuple[int, int]]]] = defaultdict(list)
        for (inst_id, body), ids in self.articles.items():
            if (inst_id, body) in self.reprints:
                continue
            for art in ids:
                text = self.prov[art]["text"] or ""
                if self.prov[art]["status"] != "in_force" or "revog" not in text.lower():
                    continue
                quoted = _quoted_spans(text)
                for info, kept, span in _whole_act_repeals(text):
                    named = _acts_numbered(self, info)
                    if len(named) == 1 and named[0]["id"] != inst_id and not any(lo <= span[0] < hi for lo, hi in quoted):
                        found[named[0]["id"]].append((art, kept, span))
        for act_id, clauses in found.items():
            act = self.instruments[act_id]
            own = [art for body in self.bodies[act_id] for art in self.articles[(act_id, body)]]
            for art, kept, span in clauses:
                repealing = self.instruments[self.prov[art]["instrument_id"]]
                published = repealing["publication_date"] or ""
                if not (act["publication_date"] or "9") < published or (self.prov[art]["valid_from"] or "") > repealing["as_of"]:
                    continue
                if any(repealing["original_url"] in repealers.get(own_art, ()) or (self.prov[own_art]["version_date"] or "") > published for own_art in own):
                    continue
                if not any(self.prov[own_art]["status"] == "in_force" for own_art in own) or self._keeps_or_names(repealing, act_id, art, span):
                    continue
                self.repeal_clause[act_id] = (f"{self.prov[art]['label']} of {repealing['tipo_diploma']} n.º {repealing['numero']}", kept)
                break

    def _keeps_or_names(self, repealing: dict, act_id: str, clause_article: str, span: tuple[int, int]) -> bool:
        """Whether, outside the clause, the repealing act keeps anything in force, or names the act
        it repeals in a line that does not repeal it or that puts the repeal off."""
        for body in self.bodies[repealing["id"]]:
            for art in self.articles[(repealing["id"], body)]:
                text = self.prov[art]["text"] or ""
                lo, hi = span if art == clause_article else (0, 0)
                if any(not lo <= match.start() < hi for match in _KEEPS_IN_FORCE.finditer(text)):
                    return True
                for match in _ACT.finditer(text):
                    if lo <= match.start() < hi or [inst["id"] for inst in _acts_numbered(self, _act_info(match))] != [act_id]:
                        continue
                    line = re.split(r"[\r\n]", text[max(text.rfind("\n", 0, match.start()), text.rfind("\r", 0, match.start())) + 1 :], maxsplit=1)[0]
                    if not re.search(r"revog", line, re.IGNORECASE) or _PUTS_OFF.search(line):
                        return True
        return False

    def repealed_by_clause(self, article: sqlite3.Row | dict) -> str:
        """The clause that repealed the article's act as a whole, where DRE shows neither ("" if none)."""
        entry = self.repeal_clause.get(article["instrument_id"])
        return entry[0] if entry and article["designation"] not in entry[1] else ""

    def _reprints_by_text(self) -> None:
        """Annexes that reprint an act named, by its number, in a sentence of the citing act that
        says what is republished. An annex is that act's when nine in ten of its articles have
        their number there and two in five begin with the same words, no other act named comes
        near, and the act has a wording as late as the annex's or no article left in force: Lei
        n.º 72/2013 reprints the Código da Estrada and names Decreto-Lei n.º 44/2005, which had
        reprinted it before, and it is under the law of 2013 that DRE keeps the code up to date."""
        numbered: dict[tuple[str, int, str], list[str]] = defaultdict(list)
        for inst in self.instruments.values():
            if inst["numero"] and inst["ano"]:
                number, qualifier = _act_number(inst["numero"])
                numbered[(number, inst["ano"], qualifier)].append(inst["id"])
                if qualifier in ("1", "2"):
                    numbered[(number, inst["ano"], "")].append(inst["id"])
        # Names long enough to be one act's: a code by two words, anything else by three.
        by_name: dict[str, list[str]] = {name: [self.by_slug[slug]["id"]] for name, slug in self.names_folded.items() if slug in self.by_slug}
        for name, ids in self.designations.items():
            by_name.setdefault(name, []).extend(ids)
        by_name = {name: ids for name, ids in by_name.items() if len(name.split()) >= (2 if name.startswith("codigo") else 3)}
        opening = lambda art: re.sub(r"\W+", "", (self.prov[art]["text"] or "").lower())[:60]
        latest = lambda arts: max((self.prov[art]["version_date"] or "" for art in arts), default="")
        for inst_id, bodies in list(self.bodies.items()):
            annexes = [body for body in bodies if body > 0 and (inst_id, body) not in self.reprints]
            if inst_id in self.checked or not annexes or 0 not in bodies:
                continue
            named: set[str] = set()
            # The clause is in the act's own articles, whichever numbering they are in: artigo
            # 41.º of Decreto-Lei n.º 68-A/2015 ("É republicado, no anexo X ao presente
            # decreto-lei, do qual faz parte integrante, o Decreto-Lei n.º 23/2010, de 25 de
            # março, com a redação atual") follows the articles that amend other acts.
            own = [art for body in bodies for art in self.articles[(inst_id, body)] if body == 0 or "Anexo" not in (self.prov[art]["path"] or "")]
            for art in own:
                for sentence in _SENTENCE_END.split(self.prov[art]["text"] or ""):
                    if _REPUBLISHED.search(sentence):
                        for number, year, qualifier in _ACT_NUMBER.findall(sentence):
                            year = int(year) + 1900 if len(year) == 2 else int(year)
                            named.update(numbered.get((number.lower(), year, qualifier.lower()), []))
                        # A code goes by its name: "É republicado, no anexo iii ao presente
                        # decreto-lei, do qual faz parte integrante, o Código dos Contratos
                        # Públicos, com a redação atual" (Decreto-Lei n.º 111-B/2017, art. 11.º).
                        folded = f" {_name_key(sentence)} "
                        for name, homes_named in by_name.items():
                            if f" {name} " in folded or f" {name}, " in folded:
                                named.update(homes_named)
            named.discard(inst_id)
            homes = {home: [art for body in self.bodies[home] for art in self.articles[(home, body)]] for home in named}
            for body in annexes:
                mine = self.articles[(inst_id, body)]
                scores = []
                for home, theirs in homes.items():
                    begins: dict[str, set[str]] = defaultdict(set)
                    for art in theirs:
                        begins[self.prov[art]["designation"]].add(opening(art))
                    same_number = sum(1 for art in mine if self.prov[art]["designation"] in begins)
                    same_words = sum(1 for art in mine if opening(art) and opening(art) in begins.get(self.prov[art]["designation"], ()))
                    scores.append((same_words, same_number, home))
                scores.sort(reverse=True)
                if not scores or scores[0][0] < 3 or scores[0][0] * 5 < len(mine) * 2 or scores[0][1] * 10 < len(mine) * 9:
                    continue
                if len(scores) > 1 and scores[1][0] * 2 > scores[0][0]:
                    continue
                theirs = homes[scores[0][2]]
                if any(self.prov[art]["status"] != "revoked" for art in theirs) and latest(theirs) < latest(mine):
                    continue
                self.reprints[(inst_id, body)] = scores[0][2]

    def in_force_until(self, provision_id: str) -> tuple[str, bool]:
        """The day the provision was repealed, or failing that a day before which it was not, and
        whether the day is DRE's own. DRE dates the repeal of an article; a número it shows as
        "(Revogado)" inside an article that stands has no date, and can only have been repealed
        by an act that changed the article: n.º 2 of artigo 34.º of Lei n.º 73/2013, whose only
        note is of Lei n.º 51/2018, with effect from 2019-01-01.

        DRE's day is that of the last repeal. An article with repeal notes on two days was
        repealed twice, or in parts, and what is cited may have gone on the first: artigo 32.º of
        Lei n.º 53/2006, repealed by Lei n.º 64-B/2011 (art. 38.º, n.º 3) from 2012-01-01 and
        again, with the whole law, by Lei n.º 80/2013 from 2013-12-01. "Previstas nos n.os 5 e 12
        do artigo 32.º da Lei n.º 53/2006" (Lei n.º 66-B/2012, art. 34.º, of 31 December 2012)
        was written after the first. The day is then the first on which it may have gone, and
        not DRE's. For a part of the article that is the first repeal note of all. The article
        itself stood for as long as it was still changed or put back: artigo 41.º of the Estatuto
        dos Benefícios Fiscais, with a repeal note of 2007, changed until 2014 and repealed that
        year; artigo 9.º of Decreto-Lei n.º 325/93, repealed and put back on the same day of
        1998 (Decretos-Leis n.os 249/98 and 363-A/98) and repealed in 2000."""
        prov = self.prov[provision_id]
        article = prov["article_id"] or provision_id
        if prov["repealed_on"]:
            last_run, any_repeal = self.first_repealed.get(article, (prov["repealed_on"],) * 2)
            first = last_run if provision_id == article else any_repeal
            return (first, False) if first < prov["repealed_on"] else (prov["repealed_on"], True)
        return self.first_changed.get(article) or "", False

    def repealed_as_a_whole_by(self, inst: dict) -> str:
        """The act that, by DRE's notes, repealed the instrument as a whole: every article that
        DRE does not show as repealed carries, as its newest note, the repeal by that act, in
        effect on the day of the snapshot. DRE leaves such an article in force when it had a
        repealed número before: "É revogada a Portaria n.º 207/2017, de 11 de julho" (Portaria
        n.º 281/2026/1, art. 16.º), whose artigo 2.º DRE still shows in force. An article whose
        note may be of one número alone, in an act that otherwise stands, is left as it is. The day
        is the one DRE gives the repeal, which may be before the day it says its effects begin."""
        if inst["id"] not in self._repealed_whole:
            standing = [self.newest_note.get(art) for body in self.bodies[inst["id"]] for art in self.articles[(inst["id"], body)] if self.prov[art]["status"] != "revoked"]
            note = standing[0] if standing and None not in standing and len({n["amending_url"] for n in standing}) == 1 else None
            whole = note is not None and all(n["action"] == "revogado" and (n["effective_date"] or "9") <= inst["as_of"] for n in standing)
            self._repealed_whole[inst["id"]] = re.sub(r"\s+-\s+Diário da República.*", "", note["amending_title"] or "") if whole else ""
        return self._repealed_whole[inst["id"]]

    def reprint_of(self, article: sqlite3.Row) -> str | None:
        """The act whose text this article reprints, if that act has an article so numbered."""
        home = self.reprints.get((article["instrument_id"], article["body"]))
        if home is None:
            return None
        if home not in self._designations:
            self._designations[home] = {self.prov[art]["designation"] for body in self.bodies[home] for art in self.articles[(home, body)]}
        return home if article["designation"] in self._designations[home] else None

    def numbering_since(self, inst: dict) -> str:
        """Citing texts older than this may use a numbering the instrument no longer has."""
        return NUMBERING_SINCE.get(inst["slug"]) or inst["publication_date"] or "0000-00-00"

    def units_of(self, article_id: str) -> list[Unit]:
        """The article's derived units as a tree, in document order."""
        top: list[Unit] = []

        def build(parent_id: str, parent: Unit | None) -> list[Unit]:
            out = []
            for child_id in self.children.get(parent_id, ()):
                row = self.prov[child_id]
                unit = Unit(child_id, row["kind"], row["designation"], row["text_start"], row["text_end"], parent, [])
                unit.children = build(child_id, unit)
                out.append(unit)
            return out

        top = build(article_id, None)
        return top


def _sentences(text: str, start: int, end: int) -> list[tuple[int, int]]:
    bounds, position = [], start
    for match in _SENTENCE_END.finditer(text, start, end):
        bounds.append((position, match.end()))
        position = match.end()
    bounds.append((position, end))
    return bounds


class ArticleContext:
    """Everything the resolver needs to know about where a citation sits."""

    def __init__(self, corpus: Corpus, article: sqlite3.Row) -> None:
        self.corpus = corpus
        self.article = article
        self.text = article["text"] or ""
        self.inst = corpus.instruments[article["instrument_id"]]
        self.units = corpus.units_of(article["id"])
        self.tokens = tokenize(self.text, corpus.known_pattern)
        self.citations = build_citations(self.text, self.tokens)
        self.inst_tokens = [t for t in self.tokens if t.kind == "inst"]
        self._sentence_bounds: dict[tuple[int, int], list[tuple[int, int]]] = {}

    def unit_at(self, offset: int) -> Unit | None:
        """Smallest unit whose text contains ``offset``."""
        found, level = None, self.units
        while True:
            for unit in level:
                if unit.start <= offset < unit.end:
                    found, level = unit, unit.children
                    break
            else:
                return found

    def own_segment(self, unit: Unit | None) -> tuple[int, int]:
        """The unit's own words: from its start to its first child (or its end)."""
        if unit is None:
            return 0, (self.units[0].start if self.units else len(self.text))
        return unit.start, (unit.children[0].start if unit.children else unit.end)

    def sentence_of(self, offset: int, unit: Unit | None) -> tuple[int, int]:
        start, end = self.own_segment(unit)
        if not (start <= offset < end):
            return start, end
        # Multiple items in one list share the same source segment.
        key = (start, end)
        if key not in self._sentence_bounds:
            self._sentence_bounds[key] = _sentences(self.text, start, end)
        for lo, hi in self._sentence_bounds[key]:
            if lo <= offset < hi:
                return lo, hi
        return start, end

    def context_spans(self, offset: int, unit: Unit | None) -> list[tuple[int, int]]:
        """Text that can govern a citation at ``offset``: the sentence up to it, plus
        the opening words of every enclosing unit ("... do Código Penal:" before a list)."""
        lo, _ = self.sentence_of(offset, unit)
        spans = [(lo, offset)]
        ancestor = unit.parent if unit is not None else None
        while True:
            start, end = self.own_segment(ancestor)
            spans.append((start, min(end, offset)))
            if ancestor is None:
                break
            ancestor = ancestor.parent
        return spans

    def foreign_instrument_before(self, offset: int, unit: Unit | None) -> Token | None:
        """An instrument other than this one, named where it could govern the citation."""
        spans = self.context_spans(offset, unit)
        for token in reversed(self.inst_tokens):
            if token.inst["class"] in ("self",) or token.start >= offset:
                continue
            if any(lo <= token.start < hi for lo, hi in spans):
                if self.names_this_instrument(token):
                    continue
                return token
        return None

    def names_this_instrument(self, token: Token) -> bool:
        info = token.inst
        if info["class"] == "known":
            return self.corpus.names[info["text"]] == self.inst["slug"]
        if info["class"] == "named":
            return self.inst["id"] in self.corpus.designations.get(_name_key(info["text"]), ())
        if info["class"] == "act":
            return self.inst in _acts_numbered(self.corpus, info)
        return False

    def foreign_instrument_in_article(self, offset: int) -> Token | None:
        """Another instrument named anywhere earlier in the article."""
        for token in reversed(self.inst_tokens):
            if token.end <= offset and token.inst["class"] in ("known", "act", "named", "eu") and not self.names_this_instrument(token):
                return token
        return None

    def previous_instrument(self, offset: int, kind: str) -> Token | None:
        """Nearest instrument named earlier in the article: the antecedent of "mesmo Código".

        An act named only as having amended another gives way to the one it amended, if that one
        is called ``kind``, the noun that points back. "Diploma" is said of any act. "Daquela lei"
        in "artigos 19.º e 51.º da Lei n.º 50/2012, [...] do Decreto-Lei n.º 558/99, [...] alterado
        pelo Decreto-Lei n.º 300/2007, [...] artigo 40.º daquela lei" (Lei n.º 73/2013, art. 54.º)
        is not the decree-law of 1999, and "daquele regime" after "cujo regime foi aprovado pelo
        artigo 228.º da Lei n.º 83-C/2013, [...] na redação que lhe foi dada pela Lei n.º 33/2015"
        (Lei n.º 114/2017, art. 280.º) is not the whole law of 2013."""
        earlier = [t for t in self.inst_tokens if t.end <= offset and t.inst["class"] in ("known", "act", "named", "eu")]
        if not earlier:
            return None
        for amended, amending in zip(earlier[-2::-1], earlier[:0:-1]):
            between = self.text[amended.end : amending.start]
            if _AMENDED_BY.fullmatch(between):
                if kind == "diploma" or fold(amended.inst["text"]).startswith(kind):
                    return amended
                break
            if not _AND_BY.fullmatch(between):
                break
        return earlier[-1]

    @staticmethod
    def _names_other_article(citation: Citation) -> bool:
        art = citation.artigo
        return art is not None and not (art.kind == "rel" and art.which == "presente")

    def article_cited_before(self, citation: Citation, unit: Unit | None, *, wide: bool = False) -> Citation | None:
        """An earlier citation in the same sentence that names another article.

        ``wide`` also looks at the opening words of the enclosing units
        ("... previstos no artigo anterior: a) ... no caso do n.º 1;")."""
        spans = self.context_spans(citation.start, unit)
        if not wide:
            spans = spans[:1]
        for other in reversed(self.citations):
            if other.end <= citation.start and self._names_other_article(other):
                if any(lo <= other.start < hi for lo, hi in spans):
                    return other
        return None

    def other_article_nearby(self, citation: Citation, unit: Unit | None) -> Citation | None:
        """Any other citation of another article in the same top-level unit.

        Used only to doubt a *missing* target: an elliptical or shared reading is
        then possible, and a possible reading is enough not to call it a defect."""
        top = unit
        while top is not None and top.parent is not None:
            top = top.parent
        lo, hi = (top.start, top.end) if top is not None else (0, len(self.text))
        intro = self.own_segment(None)
        for other in self.citations:
            if other is citation or not self._names_other_article(other):
                continue
            if lo <= other.start < hi or (top is not None and intro[0] <= other.start < intro[1]):
                return other
        return None

    def cited_in_enclosing_intro(self, citation: Citation, unit: Unit | None) -> Citation | None:
        """A citation in the opening words of an enclosing unit: "As situações
        previstas na alínea b) do número anterior ...: a) ... na subalínea iii);"."""
        spans = self.context_spans(citation.start, unit)[1:]
        for other in self.citations:
            if other is not citation and other.end <= citation.start and any(lo <= other.start < hi for lo, hi in spans):
                return other
        return None

    def instrument_later_in_sentence(self, citation: Citation, unit: Unit | None) -> Token | None:
        _, hi = self.sentence_of(citation.start, unit)
        for token in self.inst_tokens:
            if citation.end <= token.start < hi and token.inst["class"] != "self":
                return token
        return None

    def parallel_alineas(self, index: int, unit: Unit | None) -> bool:
        """DL 252/2000, arts. 34, 35 and 41: an adjacent sibling names the
        preceding número. Keep the existing unique-alínea resolution only
        when it agrees with that antecedent for every letter in the list."""
        citation = self.citations[index]
        if not unit or unit.kind != "alinea" or not unit.parent or unit.parent.kind != "numero":
            return False
        if not citation.alinea or citation.numero or citation.sub or not citation.alinea.items:
            return False
        # A following número can govern the whole list ("alínea d) e na
        # alínea e) do n.º 3"). Its owner takes precedence over a sibling.
        if citation.shares_head_with_next or self.article_cited_before(citation, unit, wide=True):
            return False
        parent = unit.parent
        if not self.article["structure_ok"] or self.article["id"] in self.corpus.repeating:
            return False
        position = next((i for i, u in enumerate(self.units) if u is parent), None)
        if not position or self.foreign_instrument_in_article(citation.start):
            return False
        previous = self.units[position - 1]
        letters = {a.designation for a in previous.children if a.kind == "alinea"}
        requested = {item.value for item in citation.alinea.items}
        if not requested <= letters or any(
            a.designation in requested for n in self.units if n is not previous for a in n.children if a.kind == "alinea"
        ):
            return False
        # Art. 35.º has an intervening "do mesmo número". Do not jump over
        # a different citation, an empty sibling or an explicit article.
        for sibling in reversed(parent.children[:parent.children.index(unit)]):
            if not index:
                return False
            index -= 1
            prior = self.citations[index]
            if self.unit_at(prior.start) is not sibling or not prior.alinea or prior.artigo or prior.inst or prior.tail:
                return False
            num = prior.numero
            if prior.same_provision or not prior.alinea.items or any(i.value not in letters for i in prior.alinea.items):
                return False
            if not num or num.plural or num.open_ended:
                return False
            if num.which == "anafora" and self.text[num.start:num.end].casefold().split() == ["mesmo", "número"]:
                continue
            return num.which == "anterior" or (len(num.items) == 1 and num.items[0].value == previous.designation)
        return False

    def article_of_a_later_member(self, index: int) -> Citation | None:
        """The next member of the same enumeration that names an article, when it cites a
        provision of that article: "na alínea a), na subalínea i) da alínea b) e na alínea c) do
        n.º 4 do artigo anterior" (Portaria n.º 64/2009, art. 5.º). Not "nos n.os 1 e 2 e no
        artigo 5.º", where the article is a member of its own."""
        while self.citations[index].coordinated_with_next and index + 1 < len(self.citations):
            index += 1
            following = self.citations[index]
            if self._names_other_article(following):
                return following if following.lowest() != "artigo" else None
        return None

    def coordinated_instrument(self, index: int) -> str | None:
        """Instrument (or unnamed owner) of a later chain in the same enumeration:
        "do artigo 3.º, da alínea b) do artigo 4.º e do artigo 5.º do Código Penal"."""
        while self.citations[index].coordinated_with_next and index + 1 < len(self.citations):
            index += 1
            following = self.citations[index]
            if following.inst is not None:
                return None if following.inst.inst["class"] == "self" else following.inst.inst["text"]
            if following.tail and following.artigo is not None:
                # Not "... no artigo 18.º, no artigo 50.º e na alínea d) do n.º 1 do anexo vi"
                # (Decreto-Lei n.º 10/2010, art. 38.º): the annex owns that alínea, not the articles.
                return following.tail
        return None


@dataclass
class Target:
    """What one reference points at, as far as the resolver got."""

    status: str
    method: str
    confidence: str = "high"
    ref_type: str = "internal"
    instrument: str | None = None
    instrument_text: str | None = None
    body: int | None = None
    article: str | None = None
    numero: str | None = None
    alinea: str | None = None
    sub: str | None = None
    sub_kind: str | None = None
    target_id: str | None = None
    note: str = ""
    from_decree: bool = False  # an approving decree citing the code it approves
    approved_by: str = ""  # the act the text says approved the thing named, when it is not the instrument found


class _Stop(Exception):
    """Resolution ended early with a definite status."""

    def __init__(self, status: str, note: str, **fields) -> None:
        self.status, self.note, self.fields = status, note, fields


def resolve_citation(ctx: ArticleContext, index: int) -> list[tuple[Target, bool]]:
    """All references made by citation ``index`` of the article: (target, is_range_end)."""
    citation = ctx.citations[index]
    unit = ctx.unit_at(citation.start)
    parallel = citation.same_provision and ctx.parallel_alineas(index, unit)
    out: list[tuple[Target, bool]] = []
    for combo in _combinations(citation):
        target = Target(M.RESOLVED, "explicit")
        try:
            _resolve(ctx, index, citation, unit, combo, target, parallel=parallel)
        except _Stop as stop:
            target.status, target.note = stop.status, stop.note
            for key, value in stop.fields.items():
                setattr(target, key, value)
        if target.instrument not in (None, ctx.inst["id"]) and target.instrument not in ctx.corpus.checked and target.status in (M.TARGET_MISSING, M.RESOLVED_REVOKED, M.RESOLVED_SUSPENDED):
            # Nobody compared this instrument's numbering with its republications: an
            # older text may cite it in a numbering it no longer has.
            if target.confidence == "high":
                target.confidence = "medium"
            target.note = f"{target.note}; the numbering history of the target instrument was not checked".lstrip("; ")
        if target.from_decree and target.status in (M.RESOLVED_REVOKED, M.RESOLVED_SUSPENDED):
            # "São revogados os artigos ... do Código": the approving or amending law
            # speaks of the code as it stood, or as that very law changed it.
            target.note = f"an approving decree citing its own code as of {ctx.article['version_date']}; the provision is now {target.status.split('_')[1]}"
            target.status = M.HISTORICAL
        if target.status in (M.TARGET_MISSING, M.RESOLVED_REVOKED, M.RESOLVED_SUSPENDED) and _amending_clause(ctx, citation, unit):
            # "São revogados o n.º 5 do artigo 4.º, os artigos 14.º a 18.º-A, 32.º, 33.º e 33.º-A
            # do Decreto Legislativo Regional n.º 5/2003/A" (Decreto Legislativo Regional
            # n.º 37/2008/A, art. 82.º); "Os artigos 162.º, 163.º ... e 173.º do Decreto-Lei
            # n.º 314/78, de 27 de Outubro, passam a ter a seguinte redacção" (Decreto-Lei
            # n.º 185/93, art. 2.º). The clause did its work on the text as it then stood.
            target.note = f"a clause that amends or repeals what it cites; was: {target.status} ({target.note})".replace(" ()", "")
            target.status = M.HISTORICAL
        if target.status in (M.TARGET_MISSING, M.RESOLVED_REVOKED, M.RESOLVED_SUSPENDED):
            past = _speaks_of_the_past(ctx, citation, unit, target)
            if past:
                target.note = f"{past}; was: {target.status} ({target.note})".replace(" ()", "")
                target.status = M.HISTORICAL
        if ctx.article["status"] == "revoked" and target.status in (M.TARGET_MISSING, M.RESOLVED_REVOKED, M.RESOLVED_SUSPENDED):
            # DRE keeps the last wording of a repealed article. What it cites was
            # right, or wrong, when it was in force; it is not a defect of today's law.
            target.note = f"citing article is itself repealed; was: {target.status} ({target.note})".replace(" ()", "")
            target.status = M.HISTORICAL
        if ctx.article["status"] != "revoked" and target.status in (M.TARGET_MISSING, M.RESOLVED_REVOKED, M.RESOLVED_SUSPENDED):
            repealer = ctx.corpus.repealed_as_a_whole_by(ctx.inst)
            if repealer:
                target.note = f"by DRE's notes {repealer} repealed the citing act as a whole, and DRE still shows this article in force; was: {target.status} ({target.note})".replace(" ()", "")
                target.status = M.HISTORICAL
            elif clause := ctx.corpus.repealed_by_clause(ctx.article):
                target.note = f"{clause} repeals the citing act as a whole, which DRE does not record; was: {target.status} ({target.note})".replace(" ()", "")
                target.status = M.HISTORICAL
        home = ctx.corpus.reprint_of(ctx.article)
        if home and target.status in (M.TARGET_MISSING, M.RESOLVED_REVOKED, M.RESOLVED_SUSPENDED):
            # The annex is the other act as it stood when this one was published. What that act
            # says today is read where DRE keeps it: Decreto-Lei n.º 76/2019 reprints Decreto-Lei
            # n.º 172/2006, which Decreto-Lei n.º 15/2022 repealed, and the reprint was left as it was.
            target.note = f"a reprint of {ctx.corpus.instruments[home]['name']} ({home}), where today's text is; was: {target.status} ({target.note})".replace(" ()", "")
            target.status = M.HISTORICAL
        if (target.status == M.TARGET_MISSING and ctx.text[citation.start : citation.start + 2].lower() == "n."
                and _ARTICLE_THEN.search(ctx.text[max(0, citation.start - 16) : citation.start]) and _THEN_ARTICLE.match(ctx.text, citation.end)):
            target.note = f"in a list of articles each followed by its números, these belong to the article before them; was: {target.status} ({target.note})".replace(" ()", "")
            target.status = M.AMBIGUOUS
        if target.approved_by and target.status in (M.TARGET_MISSING, M.RESOLVED_REVOKED, M.RESOLVED_SUSPENDED):
            target.note = f"the text says the thing named was approved by {target.approved_by}, which is not the instrument found; was: {target.status} ({target.note})".replace(" ()", "")
            target.status = M.AMBIGUOUS
        if target.status == M.TARGET_MISSING and target.method == "self_reference" and ctx.article["body"]:
            _check_annex_reference(ctx, citation, combo, target)
        # Preserve named owners and historical readings. Even a successful local
        # lookup can be a coincidence when the número belongs to a base.
        if (target.status in (M.RESOLVED, M.TARGET_MISSING, M.RESOLVED_REVOKED, M.RESOLVED_SUSPENDED)
                and citation.numero and citation.artigo is None and citation.inst is None
                and _OF_BASE.match(ctx.text, citation.end)):
            target = Target(M.AMBIGUOUS, "explicit", note="the número belongs to a numbered base, whose provisions are not indexed")
        # With no article named, a número is looked for in the citing article. Two printed
        # forms say it may not be one of its números. A list closed by parentheses names items:
        # "substâncias identificadas com os n.os 2), 5), 15), 20), 22), 23) e 28)" (Decreto-Lei
        # n.º 103/2010, art. 4.º, n.º 2) are rows of a table in an annex, and a hit in the
        # citing article is a coincidence, as with a base. An ordinal, "referidos no n.º 4.º"
        # (Portaria n.º 334/84, n.º 9.º), is a point of an act divided into números; but older
        # acts print their own números so ("As atribuïções dos n.os 1.º, 3.º e 4.º", Código
        # Administrativo, art. 25.º), so only a miss is in doubt. A number past the article's
        # last número is in doubt too, however it is printed. Historical readings stay.
        if (target.status in (M.RESOLVED, M.TARGET_MISSING, M.RESOLVED_REVOKED, M.RESOLVED_SUSPENDED)
                and target.method == "same_article" and citation.numero and citation.numero.kind == "numero"
                and (form := _not_a_numero_of_the_article(ctx, citation, target))):
            target = Target(M.AMBIGUOUS, "explicit", ref_type="relative", note=form)
        if target.status == M.RESOLVED_REVOKED:
            cited = ctx.corpus.prov[target.target_id]
            clause = ctx.corpus.redirected.get(cited["article_id"] or cited["id"])
            if clause and ctx.corpus.prov[cited["article_id"] or cited["id"]]["status"] == "revoked":
                # Which provision takes its place, and whether one does, the clause leaves to the reader.
                target.note = f"repealed by an act that says how references to what it repeals are to be read ({clause}); was: {target.status} ({target.note})".replace(" ()", "")
                target.status = M.AMBIGUOUS
        out.append((target, any(item is not None and item.range_role == "end" for item in combo.values())))
    return out


def _check_annex_reference(ctx: ArticleContext, citation: Citation, combo: dict, target: Target) -> None:
    """A number missing in the annex might be in the decree-law itself."""
    corpus, inst = ctx.corpus, ctx.inst["id"]
    name = (target.instrument_text or "").lower()
    if (ctx.inst["acronimo"] != "dec-lei" or (inst, ctx.article["body"]) in corpus.reprints
            or not combo["artigo"] or citation.artigo.which or len(citation.artigo.items) != 1
            or name not in ("presente decreto-lei", "presente diploma")):
        return
    annex = re.search(r"(?:^|>)\s*Anexo\b([^>]*)", ctx.article["path"] or "", re.IGNORECASE)
    if not annex:
        return
    # DL 61/2013, annex I, art. 1.º, n.º 7: "artigo 6.º-D do presente decreto-lei".
    # DRE gives it an Identificacao in the decree but no label to index it under.
    if target.target_id is None:
        label = corpus.unlabelled.get((inst, 0, target.article))
        if name == "presente decreto-lei" and label:
            target.status, target.body = M.UNVERIFIABLE, 0
            target.note = f"DRE identifies artigo {label} in the decree-law but gives it no article label"
        return

    # DL 103/2023, annex I, art. 36.º: "n.º 2 do artigo 4.º do presente decreto-lei".
    # Test the whole address, including any alínea below the missing número.
    if (not combo["numero"] or len(citation.numero.items) != 1 or citation.sub
            or (citation.alinea and (not combo["alinea"] or len(citation.alinea.items) != 1))):
        return
    main = f"{inst}#b0/art-{target.article}"
    row = corpus.prov.get(main)
    if not row or not row["structure_ok"] or row["status"] != "in_force" or "anexo" in (row["path"] or "").lower():
        return
    if main in corpus.repeating or corpus.twins[(inst, 0, target.article)]:
        return
    address = f"{main}/n-{target.numero}"
    if address not in corpus.prov or corpus.prov[address]["status"] != "in_force":
        return
    alinea = combo["alinea"].value if combo["alinea"] else None
    if alinea:
        address += f"/al-{alinea}"
        if address not in corpus.prov or corpus.prov[address]["status"] != "in_force":
            return
    # DL 240/2004, annex I, art. 2.º: "n.º 4 do artigo 5.º do presente diploma".
    # Art. 5.º itself refers back to "artigos 2.º e 3.º do anexo I". Without
    # that link, "diploma" can also mean the text the decree approves.
    if name == "presente diploma":
        # "do anexo I da Diretiva 2014/65/UE" (DL 172/2006, art. 2.º) names another annex.
        label = annex.group(1).strip()
        back = rf"\bdo\s+anexo\s+{re.escape(label)}(?:\s*[:;.]|\s+do\s+presente\s+(?:diploma|decreto-lei)\b)"
        if not label or not re.search(back, row["text"] or "", re.IGNORECASE):
            target.status, target.note = M.AMBIGUOUS, f"'presente diploma' may mean the decree-law, which has {address}"
            return
    target.status, target.body, target.target_id, target.alinea = M.RESOLVED, 0, address, alinea
    target.confidence = "medium"
    target.note = f"'{target.instrument_text}' in the annex refers to the decree-law, which has the cited provision"


def _not_a_numero_of_the_article(ctx: ArticleContext, citation: Citation, target: Target) -> str:
    """Why a número with no article named may not be one of the citing article, by how it is printed or how high it is."""
    numero = citation.numero
    if not numero.items:
        return ""
    # The número itself is absent, not an alínea of a número that is there. The tokenizer
    # keeps a list all ordinal or all cardinal.
    absent = target.status == M.TARGET_MISSING and target.numero is not None and f"{ctx.article['id']}/n-{target.numero}" not in ctx.corpus.prov
    if absent and _ORDINAL_NUMBER.match(ctx.text, numero.items[0].start):
        return "número printed as an ordinal, no article named and no such número in the citing article: a point of an act divided into números, or an article"
    # Two or more, each closed by its own parenthesis, so that "(cf. n.º 3)" is not taken for
    # one; and not in an article whose números are printed "1) 2) 3)" (Código do IVA, artigo
    # 9.º), where "n.os 27) e 28)" are its own.
    if len(numero.items) > 1 and all(item.paren for item in numero.items):
        first = ctx.corpus.prov.get(f"{ctx.article['id']}/n-1")
        if first is None or not re.match(r"\s*1\)", first["text"] or ""):
            return "números printed as items of a list, each closed by a parenthesis, and no article named"
    # Past the citing article's last número, a bare "n.º N" counts something else: "entre o
    # n.º 1 e o n.º 40" (Portaria n.º 316/2023, regulamento, art. 17.º, n.º 2) are the numbers
    # of a draw, "no eixo n.º 4" (Portaria n.º 392-A/2008, regulamento, art. 1.º) is a
    # programme's axis. A gap below the last número stays missing, and so does "alínea m) do
    # n.º 1" (Decreto Regulamentar Regional n.º 21/2023/A, art. 8.º, n.º 4), which describes
    # the inside of an article.
    if absent and citation.alinea is None and citation.sub is None and (number := re.match(r"\d+", target.numero)):
        numeros = [ctx.corpus.prov[c] for c in ctx.corpus.children.get(ctx.article["id"], ())]
        last = max((int(m.group()) for n in numeros if n["kind"] == "numero" and (m := re.match(r"\d+", n["designation"] or ""))), default=0)
        if int(number.group()) > last:
            return f"no article named, and the citing article {f'ends at n.º {last}' if last else 'has no números'}: the number may count something else"
    return ""


def _amending_clause(ctx: ArticleContext, citation: Citation, unit: Unit | None) -> bool:
    """Whether the citation stands in a clause that amends, adds to or repeals what it cites."""
    if _AMENDING_HEADING.search(ctx.article["epigrafe"] or ""):
        return True  # "Norma revogatória", "Alteração ao Decreto-Lei n.º 12/2004, de 9 de Janeiro"
    spans = [ctx.sentence_of(citation.start, unit), *ctx.context_spans(citation.start, unit)]
    return any(_OPERATIVE.search(ctx.text, lo, hi) for lo, hi in spans)


def _speaks_of_the_past(ctx: ArticleContext, citation: Citation, unit: Unit | None, target: Target) -> str:
    """Why a citation of something missing or repealed is not a citation of today's text ("" if it is)."""
    if _PINNED_WORDING.match(ctx.text, citation.end):
        return "the citation names a wording in time, not today's text"
    if citation.inst and citation.inst.inst["class"] == "anaphor":
        # "artigo 36.º da Lei n.º 6/2006, de 27 de fevereiro, na redação que lhe foi conferida pela Lei
        # n.º 31/2012, [...] n.º 2 do artigo 35.º da referida Lei" (Decreto-Lei n.º 158/2006, art. 1.º)
        antecedent = ctx.previous_instrument(citation.inst.start, citation.inst.inst["kind"])
        if antecedent and _PINNED_WORDING.match(ctx.text, antecedent.end):
            return "the citation points back to an act named in a wording in time, not today's text"
    if _CALLED_REPEALED.search(ctx.text, max(0, citation.start - 30), citation.start):
        return "the text itself calls what it cites repealed"
    if target.status == M.RESOLVED_REVOKED and citation.numero and len(citation.numero.items) > 1:
        if _KEPT_IN_FORCE.match(ctx.text, citation.end):
            return "the clause applies only while another provision keeps the cited números in force"
    lo, hi = ctx.sentence_of(citation.start, unit)
    if _REFERENCES_TO.search(ctx.text, lo, citation.start) and _READ_AS.search(ctx.text, citation.end, hi):
        return "a clause that says how references to what it cites are to be read"
    if target.status == M.RESOLVED_REVOKED and _REFERENCES_IN.search(ctx.text, lo, citation.start) and _MADE_TO.search(ctx.text, citation.end, hi):
        # Only a repealed one: a provision that is not there may be a wrong number in the clause.
        return "a clause that says how a reference made in what it cites is to be read, which has nothing left to read since that was repealed"
    if target.status != M.TARGET_MISSING and _REVIVES.search(ctx.text, lo, citation.start):
        return "the sentence revives what it cites, which it knows to be repealed"
    if target.status != M.TARGET_MISSING and target.instrument == ctx.inst["id"] and _TAKES_EFFECT.match(ctx.text, citation.end):
        return "a clause on when the provisions it cites take effect, written before they were repealed"
    heading = ctx.article["epigrafe"] or ""
    if target.instrument != ctx.inst["id"]:
        if _TEMPORAL_HEADING.search(heading) or _TRANSITIONAL_HEADING.search(heading):
            return "a transitional or temporal rule: it speaks of another act as it stood"
    elif target.status != M.TARGET_MISSING and _TEMPORAL_HEADING.search(heading):
        # A transitional rule that cites a repealed provision of its own act stays a candidate
        # ("com a entrada em vigor do despacho a que se refere o n.º 7 do artigo 14.º", Portaria
        # n.º 195-C/2015, art. 22.º, whose n.º 7 was repealed later), and so does a citation of
        # something that is not there ("a lista referida no número anterior").
        return "a clause on when this act's provisions take effect, written before the one it cites was repealed"
    if target.status == M.RESOLVED_REVOKED and target.instrument != ctx.inst["id"]:
        why = _spent_budget(ctx.inst, *ctx.corpus.in_force_until(target.target_id), added_on=ctx.corpus.added_on.get(ctx.article["id"], ""))
        if why:
            return why
    if target.status == M.RESOLVED_REVOKED and target.instrument != ctx.inst["id"]:
        until, dated = ctx.corpus.in_force_until(target.target_id)
        if _EMERGENCY_DECREE.search(ctx.inst["sumario"] or "") and until and ctx.inst["publication_date"]:
            # Thirty days, not fifteen: the decree may come out before the period it regulates begins.
            if until > (date.fromisoformat(ctx.inst["publication_date"]) + timedelta(days=30)).isoformat():
                return "a decree for one period of state of emergency, citing what " + (f"stayed in force until {until}" if dated else f"no act repealed before {until}")
    if target.status == M.RESOLVED_REVOKED and ctx.inst["publication_date"]:
        limit = _OWN_DEADLINE.search(ctx.text, lo, hi)
        until, dated = ctx.corpus.in_force_until(target.target_id)
        if limit and until:
            # A year more than the limit: an act may enter into force long after it is published.
            number = _SMALL_NUMBER.get(limit.group(1).lower()) or int(limit.group(1))
            days = number * {"d": 1, "m": 31, "a": 366}[limit.group(2)[0].lower()] + 366
            if until > (date.fromisoformat(ctx.inst["publication_date"]) + timedelta(days=days)).isoformat():
                return "a time limit counted from this act's own publication, which ran before what it cites was " + (f"repealed on {until}" if dated else f"repealed by any act ({until})")
        # The act that repeals a provision and cites it in another of its articles does so
        # knowingly: "mantêm-se as previstas nos artigos 18.º e 20.º do Decreto-Lei n.º 73/2013"
        # (Decreto-Lei n.º 45/2019, art. 38.º, n.º 2, whose art. 41.º repeals that decree "sem
        # prejuízo do disposto nos n.os 2 e 3 do artigo 38.º"); "o grau de especialista em saúde
        # pública, obtido nos termos do artigo 37.º do Decreto-Lei n.º 73/90" (Decreto-Lei
        # n.º 177/2009, art. 29.º, "Transição de graus", whose art. 36.º repeals it).
        cited = target.target_id
        while cited and ctx.inst["original_url"]:
            if ctx.corpus.repealed_by.get(cited) == ctx.inst["original_url"]:
                return "cited by the act that repeals it: a rule of transition, or a statement of what the act does"
            cited = ctx.corpus.prov[cited]["parent_id"]
    return ""


def _spent_budget(inst: dict, until: str, dated: bool, *, added_on: str = "") -> str:
    """Why a budget citing a provision repealed since is not a defect ("" if it may be).

    The budget is for one year. Once the year is over, a provision that was in force when the
    budget was published was cited rightly, even if it was repealed before the year ended:
    "Artigo 33.º do Decreto-Lei n.º 38/2013" (Lei n.º 2/2020, art. 299.º, alínea i), the budget
    for 2020, published on 31 March 2020), which Decreto-Lei n.º 12/2020 repealed a week later;
    "alínea e) do n.º 1 do artigo 4.º-A do Decreto-Lei n.º 252/92" (Lei n.º 55-A/2010, art. 164.º,
    "Durante o ano de 2011"), which Decreto-Lei n.º 114/2011 repealed in November 2011.
    A provision repealed before the citing article existed stays a candidate: "O disposto nos
    n.os 8 a 10 do artigo 32.º da Lei n.º 53/2006" (Lei n.º 83-C/2013, art. 38.º, the budget for
    2014, of 31 December 2013) cites what Lei n.º 64-B/2011 had repealed two years before; and
    "n.º 7 do artigo 16.º da Lei n.º 63-A/2008" (Lei n.º 82-B/2014, art. 259.º-A, added by Lei
    n.º 159-E/2015 with effect from 31 December 2015) cites what Lei n.º 23-A/2015 had already
    repealed on 31 March 2015. So does any citation in a budget whose year has not ended. An
    undated `until` is a day before which the provision was not repealed, so it is compared the
    same way."""
    budget = _BUDGET_YEAR.search(inst["name"] or "")
    if not budget or not until:
        return ""
    if added_on and until <= added_on:
        return ""
    year_end = f"{budget.group(1)}-12-31"
    if until > year_end:
        return f"the budget of {budget.group(1)}, citing what " + (f"stayed in force until {until}" if dated else f"no act repealed before {until}")
    published = inst["publication_date"] or ""
    if published and until > published and (inst["as_of"] or "") > year_end:
        return f"the budget of {budget.group(1)}, published on {published}, citing what " + (f"was repealed on {until}" if dated else f"no act repealed before {until}") + ", and its year is over"
    return ""


def _combinations(citation: Citation):
    """One selector per level for every reference the chain makes."""
    levels = {}
    for level in ("artigo", "numero", "alinea", "sub"):
        token = getattr(citation, level)
        if token is not None and token.kind != "rel":
            # "e seguintes" has no determinate end: only its first article is a reference.
            levels[level] = token.items[:1] if token.open_ended else token.items
        else:
            levels[level] = [None]
    for combo in itertools.product(*levels.values()):
        yield dict(zip(levels, combo))


def _recalled_owner(ctx: ArticleContext, index: int, number: str) -> tuple[dict, int]:
    """The number is explicit in 'mesmo artigo 5.º', the instrument need not be.

    CIRC 75.º-A cites 67.º, then 74.º, then 67.º again. Match the number, not
    the nearest article. Never assume a local hit is evidence: in Lei 12/2022,
    art. 13.º, 'mesmo artigo 27.º' belongs to the LEO.
    """
    citation = ctx.citations[index]
    unit = ctx.unit_at(citation.start)
    spans = ctx.context_spans(citation.start, unit)
    if unit is None:
        spans = spans[:1]  # No enclosing introduction to inherit from.
    earlier = [
        (i, c) for i, c in enumerate(ctx.citations)
        if c.end <= citation.start and c.artigo and any(item.value == number for item in c.artigo.items)
        and any(lo <= c.start < hi for lo, hi in spans)
    ]
    unclear = _Stop(M.AMBIGUOUS, f"no single independent owner for the earlier artigo {number}", ref_type="unknown")
    if len(earlier) != 1 or ctx.coordinated_instrument(index):
        raise unclear
    later = ctx.instrument_later_in_sentence(citation, unit)
    if later and not any(c.artigo and citation.end <= c.start < later.start for c in ctx.citations):
        raise unclear
    i, prior = earlier[0]
    art = prior.artigo
    if art.which or prior.tail or (prior.inst and prior.inst.inst["class"] == "anaphor"):
        raise unclear
    # A partial reading of a suffix or a quotation is not independent evidence.
    if not complete_article_numbers(ctx.text, art):
        raise unclear
    if any(lo <= prior.start < hi for lo, hi in _quoted_spans(ctx.text)) or any(
        re.search('[“”"]', ctx.text[lo:hi]) for lo, hi in spans
    ):
        raise unclear
    if citation.inst:
        # DL 20/2019, art. 2.º, repeats "do referido decreto-lei" after
        # artigo 68.º. The named act must also match the repeated type.
        info = prior.inst.inst if prior.inst else {}
        if info.get("class") != "act" or not any(
            fold(name) == citation.inst.inst["kind"] and kind == info["type"] for name, kind in ACT_TYPES
        ):
            raise unclear
    # A title can be reused by a different enactment (Lei 114/2017,
    # art. 15.º). Do not carry it past a competing law or approval clause.
    if any(t is not prior.inst and t.inst["class"] != "self" and any(lo <= t.start < hi for lo, hi in spans)
           for t in ctx.inst_tokens):
        raise unclear
    # Only ordinary explicit articles reach this call, never another anaphor.
    targets = [t for t, _ in resolve_citation(ctx, i) if t.article == number]
    if not targets or any(t.status != M.RESOLVED or t.approved_by or t.from_decree for t in targets):
        raise unclear
    first = targets[0]
    return ctx.corpus.instruments[first.instrument], first.body


def _resolve(ctx: ArticleContext, index: int, citation: Citation, unit: Unit | None, combo: dict, target: Target, *, parallel: bool) -> None:
    corpus, source_inst, article = ctx.corpus, ctx.inst, ctx.article
    rel = {level: getattr(citation, level) for level in ("artigo", "numero", "alinea") if getattr(citation, level) is not None and getattr(citation, level).kind == "rel"}
    inherited: Citation | None = None

    # ---- which instrument -------------------------------------------------------
    inst_token = citation.inst
    target_inst, body = source_inst, article["body"]
    if inst_token is None and citation.artigo is None and citation.shares_head_with_next:
        # "no n.º 1 e no n.º 3 do artigo 10.º": the head of the next chain is shared.
        inherited = ctx.citations[index + 1]
        inst_token = inherited.inst
        target.method, target.confidence = "shared_head", "medium"

    approved_name = False
    if inst_token is None and citation.artigo is None and citation.tail and not rel:
        # "regra n.º 10 do Regulamento Internacional para Evitar Abalroamentos no Mar"
        # (Decreto-Lei n.º 198/2006, art. 4.º): a número of something else.
        raise _Stop(M.EXTERNAL_NAMED, f"belongs to '{citation.tail}', which is not a recognised instrument", ref_type="external", confidence="medium")
    owner = inherited or citation
    art_token = owner.artigo
    recalled = art_token and art_token.kind == "artigo" and art_token.which == "anafora"
    if art_token and art_token.which and art_token.items:
        target.article = art_token.items[0].value
        if not complete_article_numbers(ctx.text, art_token):
            raise _Stop(M.AMBIGUOUS, "the printed number may be part of a longer label or list", ref_type="unknown")
    if recalled and not owner.tail and (inst_token is None or inst_token.inst["class"] == "anaphor"):
        if inherited is None:
            target.method, target.confidence = "anaphora", "medium"
        if inst_token:
            target.instrument_text = inst_token.inst["text"]
        target_inst, body = _recalled_owner(ctx, index + 1 if inherited else index, target.article)
    elif inst_token is not None:
        info = inst_token.inst
        target.instrument_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", info["text"]))
        if info["class"] == "anaphor":
            antecedent = ctx.previous_instrument(inst_token.start, info["kind"])
            if antecedent is None:
                if info["kind"] == "codigo" and article["body"] != source_inst["principal_body"]:
                    # In the approving decree, "o Código" is the code it approves.
                    info = {"class": "self", "kind": "codigo", "text": info["text"]}
                else:
                    raise _Stop(M.AMBIGUOUS, f"'{info['text']}' has no antecedent in the article", ref_type="unknown")
            else:
                info = antecedent.inst
                target.method, target.confidence = "anaphora", "medium"
                target.note = f"'{target.instrument_text}' read as '{info['text']}'"
        if info["class"] == "eu":
            raise _Stop(M.EU, f"{info['type']} {info['number']}", ref_type="eu")
        if info["class"] == "named":
            slug = corpus.names_folded.get(_name_key(info["text"]))
            if slug is not None:
                info = {"class": "known", "text": next(n for n, s in corpus.names.items() if s == slug)}
            else:
                same_name = corpus.designations.get(_name_key(info["text"]), [])
                if len(same_name) > 1:
                    # "Código do Procedimento Administrativo" names the code of 1991 and the
                    # one of 2015 that repealed it. The name means the one still in force; a
                    # text older than that one is caught below as historical.
                    alive = [inst_id for inst_id in same_name if inst_id in corpus.alive]
                    if len(alive) != 1:
                        raise _Stop(M.AMBIGUOUS, f"{len(same_name)} instruments carry this name", ref_type="external")
                    same_name = alive
                if not same_name:
                    raise _Stop(M.EXTERNAL_NAMED, "named instrument not in the corpus", ref_type="external")
                approved_name = (_name_key(info["text"]), same_name[0]) in corpus.approved
                info = {"class": "designated", "id": same_name[0]}
        if info["class"] == "designated":
            target_inst = corpus.instruments[info["id"]]
            body = target_inst["principal_body"]
            target.method = target.method if target.method != "explicit" else "named_instrument"
        elif info["class"] == "known":
            target_inst = corpus.by_slug[corpus.names[info["text"]]]
            body = target_inst["principal_body"]
            target.method = target.method if target.method != "explicit" else "named_instrument"
        elif info["class"] == "act":
            target_inst, body = _instrument_by_number(corpus, info), 0
            target.method = target.method if target.method != "explicit" else "numbered_act"
        elif info["class"] == "self":
            target_inst = source_inst
            # "presente Código" said in the approving decree means the code it approves.
            body = source_inst["principal_body"] if info["kind"] == "codigo" else article["body"]
            target.method = target.method if target.method != "explicit" else "self_reference"
        if info["class"] in ("designated", "known"):
            approver = approving_act(ctx.text, inst_token.end)
            if approver is not None and target_inst["id"] not in {inst["id"] for inst in _acts_numbered(corpus, approver)}:
                target.approved_by = re.sub(r"\s+", " ", approver["text"])
    elif not recalled and any(token.which in ("presente", "anterior", "seguinte") for token in rel.values()):
        target.method = "relative"
    elif citation.artigo is not None or (inherited is not None and inherited.artigo is not None and inherited.artigo.kind != "rel"):
        if owner.tail:
            raise _Stop(M.EXTERNAL_NAMED, f"the article belongs to '{owner.tail}', which is not a recognised instrument", ref_type="external", confidence="medium")
        if owner.artigo.kind == "artigo" and _POSSESSIVE.search(ctx.text, max(0, owner.artigo.start - 40), owner.artigo.start):
            # "do Regulamento, nos termos do segundo parágrafo do n.º 2 do seu artigo 58.º"
            # (Decreto-Lei n.º 50/2019, art. 14.º): the article of whatever "seu" stands for.
            raise _Stop(M.AMBIGUOUS, "possessive form ('seu artigo'): the article of something named earlier", ref_type="unknown")
        shared = ctx.coordinated_instrument(index if citation.artigo is not None else index + 1)
        if shared is not None:
            raise _Stop(M.AMBIGUOUS, f"enumeration ends in '{shared}', which may govern this citation too", ref_type="unknown")
        if article["body"] != source_inst["principal_body"]:
            # Articles of an approving or amending decree cite "artigo 5.º" meaning the
            # code they approve, often in the numbering it had before.
            raise _Stop(M.AMBIGUOUS, "bare article number in an approving decree: its own article or one of the annexed code", ref_type="unknown")
        foreign = ctx.foreign_instrument_before(citation.start, unit)
        if foreign is not None:
            raise _Stop(M.AMBIGUOUS, f"another instrument is named earlier in the sentence ('{foreign.inst['text']}')", ref_type="unknown")
        if target.method == "explicit":
            target.method = "implicit_same_instrument"

    target.instrument, target.body = target_inst["id"], body
    same_instrument = target_inst["id"] == source_inst["id"]
    target.ref_type = "internal" if same_instrument else "external"
    # The approving decree names its own code: it may mean the numbering the code
    # had before this decree renumbered it ("artigo 34.º-A do Código do IVA, aprovado pelo ...").
    from_decree = same_instrument and body != article["body"]
    if from_decree:
        target.confidence = "low"
        target.from_decree = True

    # ---- which article ----------------------------------------------------------
    art_item = combo["artigo"]
    if art_token is None:
        # "número anterior" is anchored here; a plain "n.º 2" after another article
        # was cited may be short for "n.º 2 of that article".
        anchored = getattr(citation, citation.highest()).kind == "rel"
        if not anchored and _POSSESSIVE.search(ctx.text, max(0, citation.start - 40), citation.start):
            # "Não obstante o disposto no n.º 1 ... da obrigação referida na sua alínea b)":
            # the alínea belongs to whatever "sua" stands for.
            raise _Stop(M.AMBIGUOUS, "possessive form ('sua alínea'): refers to a provision named earlier", ref_type="relative")
        # Even "número anterior" loses its local anchor in "número anterior do mesmo preceito".
        if not anchored or citation.same_provision:
            if ctx.article_cited_before(citation, unit) is not None:
                raise _Stop(M.AMBIGUOUS, "no article named; another article is cited earlier in the sentence", ref_type="relative")
            # DLR 13/2010/A, art. 2.º b): "Dos n.os 3 e 4 do mesmo preceito"
            # looks back to a), even if the citing article has matching numbers.
            if citation.same_provision and not parallel:
                raise _Stop(M.AMBIGUOUS, "'do mesmo preceito' refers to a provision named earlier", ref_type="relative")
            later = None if citation.shares_head_with_next else ctx.article_of_a_later_member(index)
            if later is not None:
                raise _Stop(M.AMBIGUOUS, f"no article named; '{ctx.text[later.start : later.end]}', later in the same enumeration, names one", ref_type="relative")
            if ctx.article_cited_before(citation, unit, wide=True) is not None:
                target.confidence = "medium"
                target.note = "an article is cited in the opening words of the enclosing provision; read as this article"

    # DL 157/2019, art. 10.º: "n.º 3 da Resolução do Conselho de Ministros
    # n.º 13-A/2013" cannot use the decree's own art. 10.º as its parent.
    if (art_token is None or art_token.kind == "rel") and (not same_instrument or from_decree):
        raise _Stop(M.AMBIGUOUS, "no article identified in the other instrument or numbering body")
    if art_token is None:
        article_id = article["id"]
        target.ref_type = "relative"
        if target.method == "explicit":
            target.method = "same_article"
    elif art_token.kind == "rel":
        article_id = _relative_article(ctx, art_token, citation)
        target.ref_type = "relative"
    else:
        if art_item is None:  # inherited head: take its (single) article
            if len(art_token.items) != 1:
                raise _Stop(M.AMBIGUOUS, "shared head names several articles", ref_type="unknown")
            art_item = art_token.items[0]
        target.article = art_item.value
        # If a longer suffix was left unread, a hit on the shorter number
        # (e.g. artigo 230.º in 230.º-EEEEE) would identify the wrong article.
        if _UNREAD_SUFFIX.match(ctx.text, art_item.end):
            raise _Stop(M.AMBIGUOUS, "the article number is followed by an unread suffix")
        if not same_instrument and target_inst["id"] not in corpus.checked:
            bodies = corpus.bodies[target_inst["id"]]
            if approved_name and len(bodies) > 1:
                # "É aprovado o Código de Procedimento e de Processo Tributário, que faz parte
                # integrante do presente decreto-lei": the name is that of what is annexed,
                # not of the decree's own articles.
                bodies = [b for b in bodies if b != 0]
            holders = [b for b in bodies if f"{target_inst['id']}#b{b}/art-{art_item.value}" in corpus.prov]
            if len(holders) > 1:
                # The decree and what it approves both have this article, and nobody
                # checked which of them a name or a number means for this instrument.
                raise _Stop(M.AMBIGUOUS, f"artigo {art_item.value} exists in {len(holders)} numbering bodies of {target_inst['name']}", article=target.article)
            if holders:
                body = target.body = holders[0]
        article_id = f"{target_inst['id']}#b{body}/art-{art_item.value}"

    # ---- is the comparison meaningful in time? ----------------------------------
    if not same_instrument:
        since = corpus.numbering_since(target_inst)
        written = article["version_date"] or source_inst["publication_date"] or ""
        if written < since:
            raise _Stop(
                M.HISTORICAL,
                f"citing text dates from {written}; the target's current numbering dates from {since}",
                article=target.article,
            )

    row = corpus.prov.get(article_id)
    if row is None:
        # Portaria 268/2025/1 has an actual 118.º-CC. Where the suffixed
        # article is absent, "CC" could be naming the Código Civil instead.
        if target.article and target.article.partition("-")[2] in corpus.names:
            raise _Stop(M.AMBIGUOUS, "the article suffix could also be the name of a code")
        if target.article and any(f"{target_inst['id']}#b{b}/art-{target.article}" in corpus.prov for b in corpus.bodies[target_inst["id"]] if b != body):
            raise _Stop(M.AMBIGUOUS, f"no artigo {target.article} in this numbering body of {target_inst['name']}, but another body of the instrument has one", article=target.article)
        doubt = _doubt(ctx, index, citation, unit, art_token, from_decree)
        if doubt:
            raise _Stop(M.AMBIGUOUS, f"no artigo {target.article} in {target_inst['name']}, but {doubt}", article=target.article)
        apart = _kept_apart(corpus, target_inst, body, target.article, found=False)
        if apart:
            raise _Stop(apart[0], f"no artigo {target.article} in {target_inst['name']}, but {apart[1]}", article=target.article)
        outside = _outside_numbering(corpus, target_inst, body, target.article, named=inst_token is not None and inst_token.inst["class"] in ("act", "named"))
        if outside:
            raise _Stop(outside[0], f"no artigo {target.article} in {target_inst['name']}: {outside[1]}", article=target.article)
        raise _Stop(M.TARGET_MISSING, f"no artigo {target.article} in body {body} of {target_inst['name']}", article=target.article)
    target.article = row["designation"]
    apart = None if article_id == article["id"] else _kept_apart(corpus, target_inst, body, row["designation"], found=True)
    if apart:
        raise _Stop(apart[0], f"artigo {row['designation']} of {target_inst['name']}: {apart[1]}", article=target.article)
    target.target_id = article_id

    # ---- números, alíneas, items ------------------------------------------------
    current = article_id
    num_token, num_item = citation.numero, combo["numero"]
    al_token, al_item = citation.alinea, combo["alinea"]
    sub_item = combo["sub"]
    own_article = article_id == article["id"]
    if inherited is not None:
        # "na alínea d) e na alínea e) do n.º 1 do artigo 5.º": levels above the
        # ones written here come from the chain that completes the enumeration.
        lowest_written = min(LEVELS[level] for level in ("numero", "alinea", "sub") if getattr(citation, level) is not None)
        for level in ("numero", "alinea"):
            token = getattr(inherited, level)
            if token is None or getattr(citation, level) is not None or LEVELS[level] <= lowest_written:
                continue
            if token.kind == "rel" or len(token.items) != 1:
                raise _Stop(M.AMBIGUOUS, f"shared head has no single {level}", target_id=article_id)
            if level == "numero":
                num_token, num_item = token, token.items[0]
            else:
                al_token, al_item = token, token.items[0]

    def enclosing(kind: str) -> Unit | None:
        walker = unit
        while walker is not None and walker.kind != kind:
            walker = walker.parent
        return walker

    def child(parent_id: str, kind: str, designation: str) -> str:
        return f"{parent_id}/{_UNIT_KEY[kind]}-{designation}"

    def missing(level: str, what: str) -> None:
        if corpus.prov[current]["status"] == "revoked":
            label = corpus.prov[current]["label"] or f"artigo {row['designation']}"
            raise _Stop(M.RESOLVED_REVOKED, f"{what} not found: {label} is repealed", target_id=current)
        if not row["structure_ok"]:
            raise _Stop(M.UNVERIFIABLE, f"{what} not found, but artigo {row['designation']} could not be split reliably", target_id=article_id)
        doubt = _doubt(ctx, index, citation, unit, art_token, from_decree)
        if doubt:
            raise _Stop(M.AMBIGUOUS, f"{what} not found in artigo {row['designation']}, but {doubt}", target_id=article_id)
        also = ""
        if inherited is not None and target.method == "shared_head" and citation.numero is not None and citation.numero.kind != "rel":
            # "nos termos da alínea e) do n.º 2 e do n.º 3 do artigo 1097.º": the only
            # other reading is n.º 2 of the citing article. Missing there as well
            # means the target is missing however the sentence is read.
            own = child(article["id"], "numero", target.numero)
            if level == "alinea":
                own = child(own, "alinea", target.alinea)
            if own not in corpus.prov and article["status"] != "revoked" and article["structure_ok"]:
                target.confidence = "high"
                also = f"; nor in artigo {article['designation']}, the only other reading"
            elif own in corpus.prov and corpus.prov[own]["status"] != "revoked":
                # Found there, the other reading is the likely one: "devendo ser feitas as
                # inscrições previstas no n.º 3 e no n.º 1 do artigo 15.º" (Lei n.º 7/2007,
                # art. 14.º, n.º 6), where artigo 15.º has two números and artigo 14.º six;
                # "das indemnizações referidas na alínea c) do n.º 1 e no n.º 7 do artigo 80.º"
                # (Estatuto dos Militares das Forças Armadas, art. 171.º, n.º 4).
                raise _Stop(M.AMBIGUOUS, f"{what} not found in artigo {row['designation']}, but artigo {article['designation']}, where the citation is, has it: the head may not be shared", target_id=article_id)
        raise _Stop(M.TARGET_MISSING, f"{what} not found in artigo {row['designation']}{also}", target_id=article_id)

    if num_token is not None:
        if num_token.kind == "rel":
            current = _relative_unit(ctx, corpus, num_token, enclosing("numero"), "numero", own_article)
            target.numero = corpus.prov[current]["designation"]
        else:
            target.numero = num_item.value
            direct = child(article_id, "numero", num_item.value)
            if direct not in corpus.prov:
                missing("numero", f"n.º {num_item.value}")
            current = direct
    elif al_token is not None or sub_item is not None:
        if own_article and art_token is None:
            here = enclosing("numero")
            if here is not None:
                current, target.numero = here.id, here.designation

    if al_token is not None:
        if al_token.kind == "rel":
            current = _relative_unit(ctx, corpus, al_token, enclosing("alinea"), "alinea", own_article)
            target.alinea = corpus.prov[current]["designation"]
        else:
            target.alinea = al_item.value
            direct = child(current, "alinea", al_item.value)
            if direct in corpus.prov:
                current = direct
            elif num_token is not None:
                missing("alinea", f"alínea {al_item.value}) of n.º {target.numero}")
            else:
                # No número was given. Accept the alínea if exactly one número of the
                # article has it; with several candidates the text is ambiguous.
                holders = [c for c in corpus.children.get(article_id, ()) if child(c, "alinea", al_item.value) in corpus.prov]
                if len(holders) == 1:
                    current = child(holders[0], "alinea", al_item.value)
                    target.numero = corpus.prov[holders[0]]["designation"]
                    target.method, target.confidence = "unique_alinea_in_article", "medium"
                elif holders:
                    raise _Stop(M.AMBIGUOUS, f"alínea {al_item.value}) exists in several números of artigo {row['designation']}", target_id=article_id)
                else:
                    target.confidence = "medium"
                    missing("alinea", f"alínea {al_item.value})")
    elif sub_item is not None and own_article and art_token is None:
        here = enclosing("alinea")
        if here is None:
            raise _Stop(M.AMBIGUOUS, "subalínea cited without its alínea", target_id=article_id)
        current, target.alinea = here.id, here.designation

    if sub_item is not None:
        kind = "item" if sub_item.value.isdigit() else "subalinea"
        target.sub, target.sub_kind = sub_item.value, kind
        direct = child(current, kind, sub_item.value)
        if direct not in corpus.prov:
            missing("sub", f"{'item' if kind == 'item' else 'subalínea'} {sub_item.value})")
        current = direct

    target.target_id = current
    final = corpus.prov[current]
    if final["status"] == "revoked":
        target.status = M.RESOLVED_REVOKED
    elif final["status"] == "suspended" and article["status"] != "suspended":
        # A suspended article citing itself, or another suspended one, is consistent.
        target.status = M.RESOLVED_SUSPENDED


def _doubt(ctx: ArticleContext, index: int, citation: Citation, unit: Unit | None, art_token: Token | None, from_decree: bool) -> str:
    """Why a target that was not found may still not be a defect ("" if no reason).

    A missing target is only reported when the text leaves no other reading."""
    if from_decree:
        return "an approving decree may cite the code in the numbering it had before"
    if ctx.article["id"] in ctx.corpus.repeating:
        # "1 - ... 2 - ... 3 - Se a decisão for favorável, as conclusões do relatório referido
        # no n.º 2 do artigo anterior" (Lei n.º 19/80, art. 1.º, giving the new wording of others)
        return "the article repeats its own numbering: it carries the wording of other provisions"
    # "número anterior", "alínea b) do n.º 12 do artigo anterior": anchored where it stands.
    anchored = getattr(citation, citation.highest()).kind == "rel"
    if citation.inst is None and not anchored:
        lo, hi = ctx.sentence_of(citation.start, unit)
        if _AMENDING.search(ctx.text, lo, hi) or _AMENDING_HEADING.search(ctx.article["epigrafe"] or ""):
            return "the sentence amends or repeals: the provision may belong to the act being changed"
        foreign = ctx.foreign_instrument_in_article(citation.start)
        if foreign is not None:
            return f"'{re.sub(r'<[^>]+>', '', foreign.inst['text'])}', named earlier in the article, may govern it"
    if art_token is None:
        if anchored:
            return ""  # "número anterior": anchored in this article, no other reading
        if _OF_THE_ACT.match(ctx.text, citation.end):
            return "said to be a provision of the act itself, not of this article"
        lo, hi = ctx.sentence_of(citation.start, unit)
        if _TABLE.search(ctx.text, lo, hi):
            # "Às substâncias identificadas com os n.os 5), 15) a 17), 21) ... da mesma tabela"
            # (Decreto-Lei n.º 103/2010, art. 6.º): rows of a table, not números of the article.
            return "the sentence speaks of a table or an annex, whose items are numbered too"
        later = ctx.instrument_later_in_sentence(citation, unit)
        if later is not None:
            # "Os números 2, 3 e 14 e o Anexo I da Portaria n.º 1087-A/2007" (Portaria n.º 174/2014, art. 38.º)
            return f"an instrument named later in the sentence ('{re.sub(r'<[^>]+>', '', later.inst['text'])}') may govern it"
        other = ctx.other_article_nearby(citation, unit) or ctx.cited_in_enclosing_intro(citation, unit)
        if other is not None:
            quote = ctx.text[other.start : other.end]
            return f"it may be elliptical for a provision of '{quote}', cited in the same passage"
        return ""
    if art_token.kind == "artigo" and len(art_token.items) > 1 and citation.lowest() != "artigo":
        return "the número/alínea may not apply to every article of the list"
    if citation.inst is None and citation.artigo is not None:
        later = ctx.instrument_later_in_sentence(citation, unit)
        if later is not None:
            return f"an instrument named later in the sentence ('{later.inst['text']}') may govern it"
        _, hi = ctx.sentence_of(citation.start, unit)
        for other in ctx.citations[index + 1 :]:
            if other.start >= hi:
                break
            if other.tail:
                # "o § 2.º do artigo 255.º, o § único do artigo 259.º e o artigo 268.º do
                # Regulamento Consular" (Código do Notariado, art. 206.º)
                return f"'{other.tail}', which a later citation in the sentence belongs to, may govern it"
    return ""


# " 18.º-A" (Lei 45/2011, capítulo IV) and "Artigo 230.º-EEEE" (Portaria
# 325/2023) have fragment ids but no indexed designation in this snapshot.
_BARE_ARTICLE_LABEL = re.compile(r"\s*(?:(?i:artigo)\s+)?(\d{1,4})\s?\.?\s?[ºo°](?:\s?-\s?([A-Z]{1,4}))?\s*$")


def _kept_apart(corpus: Corpus, inst: dict, body: int, designation: str | None, *, found: bool) -> tuple[str, str] | None:
    """Why the article the data gives for a number may not be the one cited: (status, reason), or None.

    The normalizer keeps two kinds of article under DRE's fragment id, and a citation is
    never resolved to them.

    One whose label it could not read. Lei n.º 45/2011 has in its capítulo IV a provision
    that DRE labels " 18.º-A", without the word "Artigo": "nos termos do artigo 18.º-A da Lei
    n.º 45/2011, de 24 de junho" (Lei n.º 2/2020, art. 213.º) cites it, and it is in force.

    One whose number the body already has. Portaria n.º 996/98 annexes seven tables of fees,
    each numbered from artigo 1.º: "alínea b) do n.º 2 do artigo 20.º", in artigo 24.º of the
    table of the notariado, is not artigo 20.º of the table of the registo comercial, the
    first with that number. Lei n.º 101/2015 has an "Artigo 2.º" in the decree it republishes,
    repealed, and another in the statute annexed to that decree, in force. Which of them a
    citation means the data does not say. A citation of the citing article's own números is
    not in doubt.
    """
    if not found:
        label = corpus.unread.get((inst["id"], designation or ""))
        if label:
            return M.UNVERIFIABLE, f"DRE's data has a provision labelled '{label}' there, which was not read as an article"
        # The snapshot normalizer indexes at most three letters. A failed
        # lookup for a longer label cannot establish that it is absent.
        if designation and len(designation.partition("-")[2]) > 3:
            return M.UNVERIFIABLE, "the article suffix is longer than the index supports"
        return None
    others = corpus.twins.get((inst["id"], body, designation or ""))
    if others:
        return M.AMBIGUOUS, f"this numbering body has {others + 1} articles with that number in DRE's data, and which of them is cited was not determined"
    return None


def _outside_numbering(corpus: Corpus, inst: dict, body: int, designation: str | None, *, named: bool) -> tuple[str, str] | None:
    """Why an article that is not there is no missing target: (status, reason), or None.

    A body numbers its articles 1.º to N.º, so a number that is absent is in a gap or past
    the end.

    A gap is DRE's: "previstas no artigo 12.º do Decreto-Lei n.º 101/2006, de 6 de junho"
    (Portaria n.º 174/2014, art. 1.º), where the data has artigo 11.º and artigo 13.º; "n.º 2
    do artigo 10.º" of the Regime jurídico do referendo local (its art. 13.º), where it has
    9.º and 11.º. Or the body carries articles of another text: Lei n.º 6/2006 prints
    artigos 1022.º to 1113.º of the Código Civil after its own 65, and its "artigos 424.º e
    seguintes" are the Código Civil's. Either way the text is not there to be checked.

    Past the end, a citation that names no act is an article of another text: "nos casos
    previstos no n.º 2 do artigo 385.º e no artigo 386.º, ambos do CCP" in an act of 59
    articles (Lei n.º 41/2015, art. 37.º); "previstas nos n.os 1 e 2 do artigo 75.º" of the
    law being amended (Decreto-Lei n.º 12/2024, art. 6.º); "em função do disposto no artigo
    82.º deste diploma", the decree-law named before (Portaria n.º 138-C/2021, art. 9.º).
    A citation that names its act stays a missing target, because there it is the finding:
    "n.º 2 do artigo 65.º do Decreto-Lei n.º 53/2007, de 31 de agosto" (Portaria n.º
    298/2016, art. 1.º) is an article of Lei n.º 53/2007 of that date; "n.º 1 do artigo
    402.º do Código Penal" (Lei n.º 7/92, art. 18.º) is the numbering of the code of 1982.

    An article with a suffix whose number exists ("artigo 13.º-A" where there is an
    artigo 13.º) is another matter and stays a missing target too.
    """
    number = re.match(r"\d+", designation or "")
    numbers = corpus.numbers.get((inst["id"], body))
    if number is None or not numbers:
        return None
    n = int(number.group(0))
    if n in numbers:
        return None
    if min(numbers) < n < max(numbers):
        below, above = max(k for k in numbers if k < n), min(k for k in numbers if k > n)
        return M.UNVERIFIABLE, f"DRE's data for this act goes from artigo {below}.º to artigo {above}.º: a gap in the data, or articles of another text printed in this one"
    if n > max(numbers) and not named:
        return M.AMBIGUOUS, f"its last article is artigo {max(numbers)}.º and the citation names no act, so the article may belong to another text"
    return None


def approving_act(text: str, pos: int) -> dict | None:
    """The act that the text, right after a name ending at ``pos``, says approved the thing named."""
    said = _APPROVED_BY.match(text, pos)
    act = _ACT.match(text, said.end()) if said else None
    return _act_info(act) if act else None


def _matches_act(row: dict | sqlite3.Row, info: dict) -> bool:
    # Without a year only an act numbered without one can be meant ("Decreto-Lei n.º 47344").
    if info["year"] is None:
        return "/" not in row["numero"]
    if row["ano"] != info["year"]:
        return False
    # Portaria n.º 108/2025/1, artigo 2.º, specifies "328/2024/1". An omitted
    # series leaves both series possible, but never implies Açores or Madeira.
    qualifier = _act_number(row["numero"])[1]
    written = info.get("region") or info.get("series")
    return qualifier == written if written else qualifier in ("", "1", "2")


def _acts_numbered(corpus: Corpus, info: dict) -> list[dict]:
    """The ingested instruments that an act citation ("Lei n.º 7/2009") can mean."""
    candidates = corpus.by_number.get((info["type"], info["number"]), [])
    return [inst for inst in candidates if _matches_act(inst, info)]


def _instrument_by_number(corpus: Corpus, info: dict) -> dict:
    key = (info["type"], info["number"])
    candidates = _acts_numbered(corpus, info)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        raise _Stop(M.AMBIGUOUS, "several instruments carry this number", ref_type="external")
    in_catalog = [row for row in corpus.catalog.get(key, []) if _matches_act(row, info)]
    note = "act not in the corpus"
    if in_catalog:
        note += f"; DRE consolidates it as {in_catalog[0]['tipo']}/{in_catalog[0]['key']}"
    raise _Stop(M.NOT_INGESTED, note, ref_type="external")


def _relative_article(ctx: ArticleContext, token: Token, citation: Citation) -> str:
    article = ctx.article
    if token.which == "presente":
        if token.items and token.items[0].value != article["designation"]:
            raise _Stop(M.AMBIGUOUS, "the printed article conflicts with the citing article", ref_type="relative", article=token.items[0].value)
        return article["id"]
    if token.which == "anafora":
        raise _Stop(M.AMBIGUOUS, "refers back to an article named elsewhere ('mesmo/referido artigo')", ref_type="relative")
    if token.plural:
        raise _Stop(M.UNSUPPORTED, "open set of articles ('artigos anteriores/seguintes')", ref_type="relative")
    key, position = ctx.corpus.article_pos[article["id"]]
    neighbour = position - 1 if token.which == "anterior" else position + 1
    ids = ctx.corpus.articles[key]
    if not 0 <= neighbour < len(ids):
        if article["id"] in ctx.corpus.repeating:
            raise _Stop(M.AMBIGUOUS, f"no artigo {token.which}, but the article repeats its own numbering: it carries the wording of other provisions", ref_type="relative")
        raise _Stop(M.TARGET_MISSING, f"there is no artigo {token.which} to artigo {article['designation']}", ref_type="relative")
    return ids[neighbour]


def _relative_unit(ctx: ArticleContext, corpus: Corpus, token: Token, here: Unit | None, kind: str, own_article: bool) -> str:
    """Target of "número anterior", "alínea seguinte", "presente número"."""
    label = "número" if kind == "numero" else "alínea"
    if token.plural:
        raise _Stop(M.UNSUPPORTED, f"open set ('{label}s {token.which}es')", ref_type="relative")
    if token.which == "anafora":
        raise _Stop(M.AMBIGUOUS, f"refers back to a {label} named elsewhere", ref_type="relative")
    if not own_article:
        raise _Stop(M.AMBIGUOUS, f"relative {label} of another article", ref_type="relative")
    if here is None:
        if not ctx.article["structure_ok"]:
            # "- 1 - A dotação e a duração média de cada fardamento são as que constam do quadro I,
            # sem prejuízo do disposto no número seguinte." (Decreto-Lei n.º 373/84, art. 12.º): the
            # número is there, and the splitter, which reported the article as irregular, missed it.
            raise _Stop(M.UNVERIFIABLE, f"'{label} {token.which}' is outside any {label} found, but the article could not be split reliably", ref_type="relative", target_id=ctx.article["id"])
        # Either a drafting slip or an article whose numbering the splitter did not
        # recognise: not certain enough for "high".
        raise _Stop(M.TARGET_MISSING, f"'{label} {token.which}' used outside any {label}", ref_type="relative", target_id=ctx.article["id"], confidence="medium")
    if token.which == "presente":
        return here.id
    siblings = here.parent.children if here.parent is not None else ctx.units
    siblings = [s for s in siblings if s.kind == kind]
    position = next(i for i, s in enumerate(siblings) if s.id == here.id)
    neighbour = position - 1 if token.which == "anterior" else position + 1
    if not 0 <= neighbour < len(siblings):
        if not ctx.article["structure_ok"] or ctx.article["id"] in corpus.repeating:
            raise _Stop(M.UNVERIFIABLE, f"no {label} {token.which}, but the article could not be split reliably", target_id=ctx.article["id"])
        raise _Stop(M.TARGET_MISSING, f"{label} {here.designation} has no {label} {token.which}", ref_type="relative", target_id=ctx.article["id"])
    return siblings[neighbour].id


def extract_and_resolve(*, db_path: Path | None = None, log=print) -> dict:
    conn = connect(db_path or paths.DB_PATH)
    corpus = Corpus(conn)
    rows = []
    stats: Counter = Counter()
    for (inst_id, _body), article_ids in sorted(corpus.articles.items()):
        for article_id in article_ids:
            article = corpus.prov[article_id]
            principal = article["body"] == corpus.instruments[inst_id]["principal_body"]
            scope = "principal" if principal else "other_body"
            try:
                ctx = ArticleContext(corpus, article)
                resolved = [(index, citation, resolve_citation(ctx, index)) for index, citation in enumerate(ctx.citations)]
            except Exception as exc:  # a parser bug must not hide as "no references"
                stats["parser_error"] += 1
                rows.append(_row(article, None, 0, 0, (article["text"] or "")[:80], Target(M.PARSER_ERROR, "none", "low", "unknown", note=repr(exc)), False, scope))
                continue
            quoted = _quoted_spans(ctx.text)
            for _index, citation, targets in resolved:
                unit = ctx.unit_at(citation.start)
                quote = ctx.text[citation.start : citation.end]
                if any(lo <= citation.start < hi for lo, hi in quoted):
                    # Inside «...» the article quotes the wording of another provision
                    # (typically the new text of an amended article). Those citations
                    # belong to the quoted provision, not to this one.
                    targets = [(Target(M.UNSUPPORTED, "none", "low", "unknown", note="inside quoted text («...»)"), False)]
                for target, is_range_end in targets:
                    rows.append(_row(article, unit, citation.start, citation.end, quote, target, is_range_end, scope))
                    stats[target.status] += 1
    # A stable id per reference: citing unit, position, which target of the citation.
    ordinals: Counter = Counter()
    keyed = []
    for row in rows:
        position = (row[0], row[4], row[5])
        ordinals[position] += 1
        keyed.append((reference_uid(row[0], row[4], row[5], ordinals[position], row[8:15]), *row))
    rows = keyed
    with conn:
        conn.execute("DELETE FROM finding")
        conn.execute("DELETE FROM reference")
        conn.executemany(
            "INSERT INTO reference (uid, source_id, source_article_id, source_scope, quote, start, end, ref_type, is_range_end,"
            " target_instrument, target_instrument_text, target_body, target_article, target_numero, target_alinea,"
            " target_sub, target_sub_kind, target_id, method, status, confidence, note)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
    log(f"references: {len(rows)} from {sum(len(v) for v in corpus.articles.values())} articles")
    for status, count in stats.most_common():
        log(f"  {status:24} {count}")
    conn.close()
    return dict(stats)


def reference_uid(source_id: str, start: int, end: int, ordinal: int, target: tuple) -> str:
    """Ten hex digits. ``target`` is (instrument, instrument text, body, article,
    número, alínea, sub): the id changes when the reading of the citation changes."""
    basis = "|".join(str(part) for part in (source_id, start, end, ordinal, *target))
    return hashlib.sha256(basis.encode()).hexdigest()[:10]


# A line that is nothing but an article heading, inside the text of an article: from
# there on the article gives the wording of other provisions without «». ("... a prestação
# de caução.\nArtigo 1489.º\nOposição ao contrato de subordinação\nO disposto no artigo
# anterior ...", Decreto-Lei n.º 329-A/95, art. 1.º.)
# Some diplomas come with <br/> for line breaks: "... de 2.º grau.<br/>Artigo 21.º-C<br/>Remuneração
# do cargo de diretor adjunto de estabelecimento prisional" (Decreto-Lei n.º 215/2012, art. 21.º-B).
# Older acts print the heading in capitals: "ARTIGO 10.º\n(Casos especiais de retroacção e contagem)"
# (Decreto-Lei n.º 191-B/79, art. 1.º).
_EMBEDDED_HEADING = re.compile(
    r"(?:^|(?<=<br/>)|(?<=<br>))[ \t]*(?:Artigo|ARTIGO)\s+\d{1,4}\s?\.?\s?[ºo°](?:\s*-\s*[A-Z]{1,3})?[ \t]*\.?[ \t]*(?:$|(?=<br\s*/?>))", re.MULTILINE
)


def _quoted_spans(text: str) -> list[tuple[int, int]]:
    embedded = _EMBEDDED_HEADING.search(text)
    if embedded:
        return [*_quoted_spans(text[: embedded.start()]), (embedded.start(), len(text))]
    spans, depth, opened = [], 0, 0
    for match in re.finditer("[«»]", text):
        if match.group(0) == "«":
            if depth == 0:
                opened = match.start()
            depth += 1
        elif depth:
            depth -= 1
            if depth == 0:
                spans.append((opened, match.end()))
    if depth:  # never closed: the quotation runs to the end of the article
        spans.append((opened, len(text)))
    return spans


def _row(article, unit: Unit | None, start: int, end: int, quote: str, target: Target, is_range_end: bool, scope: str) -> tuple:
    return (
        unit.id if unit is not None else article["id"], article["id"], scope, quote, start, end, target.ref_type,
        int(is_range_end), target.instrument, target.instrument_text, target.body, target.article, target.numero,
        target.alinea, target.sub, target.sub_kind, target.target_id, target.method, target.status,
        target.confidence, target.note,
    )  # fmt: skip


