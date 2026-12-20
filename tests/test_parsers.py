"""Structure and reference parsers, on sentences taken from the codes."""

import unittest

from ptlaw.ingestion.normalize import article_designation, article_status, parse_amendment
from ptlaw.parsers.references import build_citations, tokenize
from ptlaw.parsers.structure import parse_article

# Código do Trabalho, artigo 463.º (Lei n.º 7/2009).
CT_463 = (
    "1 - O número máximo de delegados sindicais que beneficiam do regime de protecção previsto neste Código é determinado da seguinte forma: \n"
    "a) Em empresa com menos de 50 trabalhadores sindicalizados, um; \n"
    "b) Em empresa com 50 a 99 trabalhadores sindicalizados, dois; \n"
    "c) Em empresa com 100 a 199 trabalhadores sindicalizados, três; \n"
    "d) Em empresa com 200 a 499 trabalhadores sindicalizados, seis; \n"
    "e) Em empresa com 500 ou mais trabalhadores sindicalizados, o número resultante da seguinte fórmula: \n"
    "6 + [(n - 500): 200] \n"
    "2 - Para efeito da alínea e) do número anterior, n é o número de trabalhadores sindicalizados. \n"
    "3 - O resultado apurado nos termos da alínea e) do número anterior é arredondado para a unidade imediatamente superior.\n"
)
# Código Civil, artigo 2192.º, as amended by Lei n.º 49/2018.
CC_2192 = (
    "1 - É nula a disposição feita por maior acompanhado a favor de acompanhante ou administrador legal de bens do disponente, ainda que estejam aprovadas as respetivas contas.\n"
    "2 - É, porém, válida a disposição a favor das mesmas pessoas, quando se trate de descendentes, ascendentes, colaterais até ao terceiro grau, cônjuge do testador ou pessoa com quem este viva em união de facto.\n"
    "3 - (Revogado.)\n"
)


def shape(citation) -> dict:
    out = {}
    for level in ("artigo", "numero", "alinea", "sub"):
        token = getattr(citation, level)
        if token is not None:
            out[level] = f"rel:{token.which}" if token.kind == "rel" else [item.value for item in token.items]
    return out


def cite(text: str) -> list[dict]:
    return [shape(citation) for citation in build_citations(text, tokenize(text))]


class Structure(unittest.TestCase):
    def test_numeros_and_alineas(self):
        structure = parse_article(CT_463)
        self.assertTrue(structure.reliable, structure.anomalies)
        self.assertEqual([unit.designation for unit in structure.units], ["1", "2", "3"])
        self.assertEqual([child.designation for child in structure.units[0].children], ["a", "b", "c", "d", "e"])
        self.assertEqual(structure.units[1].children, [])

    def test_units_are_slices_of_the_article(self):
        structure = parse_article(CT_463)
        second = structure.units[1]
        self.assertTrue(CT_463[second.start : second.end].startswith("2 - Para efeito da alínea e)"))
        alinea_e = structure.units[0].children[-1]
        # The formula on its own line belongs to alínea e), not to a new unit.
        self.assertIn("6 + [(n - 500): 200]", CT_463[alinea_e.start : alinea_e.end])

    def test_repealed_numero(self):
        structure = parse_article(CC_2192)
        self.assertEqual([(unit.designation, unit.revoked) for unit in structure.units], [("1", False), ("2", False), ("3", True)])

    def test_repealed_unit_in_square_brackets(self):
        # Código dos Valores Mobiliários, artigo 109.º, n.º 3, as DRE consolidates it.
        structure = parse_article("3 - A obrigação cessa:\na) Com a publicação;\nb) Com o registo;\nc) [Revogada.]\n4 - [Revogado.]\n")
        self.assertEqual([(unit.designation, unit.revoked) for unit in structure.units], [("3", False), ("4", True)])
        self.assertEqual([(unit.designation, unit.revoked) for unit in structure.units[0].children], [("a", False), ("b", False), ("c", True)])

    def test_article_without_numeros(self):
        structure = parse_article("É vedado ao tutor:\na) Dispor a título gratuito dos bens do menor;\nb) Tomar de arrendamento bens do menor;\n")
        self.assertEqual([(unit.kind, unit.designation) for unit in structure.units], [("alinea", "a"), ("alinea", "b")])


class Citations(unittest.TestCase):
    def test_ascending_chain(self):
        self.assertEqual(cite("nos termos do disposto no n.º 3 do artigo 364.º, devendo o recorrente"), [{"artigo": ["364"], "numero": ["3"]}])

    def test_relative_numero(self):
        self.assertEqual(cite("O resultado apurado nos termos da alínea e) do número anterior é arredondado"), [{"numero": "rel:anterior", "alinea": ["e"]}])

    def test_two_chains_in_one_sentence(self):
        found = cite("aplica-se o disposto na alínea m) do n.º 1 do artigo 3.º e no artigo 498.º")
        self.assertEqual(found, [{"artigo": ["3"], "numero": ["1"], "alinea": ["m"]}, {"artigo": ["498"]}])

    def test_suffixed_numero_qualified_by_same_provision(self):
        # Portaria 57/2015, art. 4.º: 3-A is part of the list, not an act.
        text = "as disposições previstas nos n.os 2, 3 e 3-A do mesmo preceito."
        citation, = build_citations(text, tokenize(text))
        self.assertEqual(shape(citation), {"numero": ["2", "3", "3-A"]})
        self.assertEqual(text[citation.start:citation.end], "n.os 2, 3 e 3-A")
        self.assertTrue(citation.same_provision)
        self.assertEqual(cite("No n.º 3-A do mesmo preceito."), [{"numero": ["3-A"]}])
        self.assertEqual(cite("No n.º 3-a do mesmo preceito."), [{"numero": ["3-A"]}])
        self.assertEqual(cite("Nos n.os 3-A e 4 do mesmo preceito."), [{"numero": ["3-A", "4"]}])
        self.assertEqual(cite("n.º 3-A/2015"), [])

    def test_suffixed_article(self):
        self.assertEqual(cite("ao abrigo do estabelecido no n.º 2 do artigo 28.º-A, consideram-se")[0]["artigo"], ["28-A"])

    def test_spaces_next_to_an_article_suffix(self):
        # Lei n.º 77/2017, annex, art. 3.º-A and Lei n.º 23/2007, art. 121.º-I.
        self.assertEqual(cite("nos termos do artigo 3.º -B;"), [{"artigo": ["3-B"]}])
        text = "e nos n.os 1 e 2 do artigo 121.º- L."
        (citation,) = build_citations(text, tokenize(text))
        self.assertEqual(shape(citation), {"numero": ["1", "2"], "artigo": ["121-L"]})
        self.assertEqual(text[citation.start : citation.end], "n.os 1 e 2 do artigo 121.º- L")
        self.assertEqual(cite("artigo 23.º- B, n.º 3"), [{"artigo": ["23-B"], "numero": ["3"]}])
        self.assertEqual(cite("artigo 23.º - B do RJOC, n.os 1 e 2"), [{"artigo": ["23-B"]}, {"numero": ["1", "2"]}])
        self.assertEqual(cite("artigo 23.º\u00a0-\u00a0B deste Código"), [{"artigo": ["23-B"]}])

    def test_spaces_in_an_article_list_preserve_each_suffix(self):
        # Decreto-Lei n.º 152-D/2017, art. 91.º
        text = "do disposto nos artigos 23.º -A e 23.º -C;"
        (citation,) = build_citations(text, tokenize(text))
        self.assertEqual(shape(citation), {"artigo": ["23-A", "23-C"]})
        self.assertEqual([text[i.start : i.end] for i in citation.artigo.items], ["23.º -A", "23.º -C"])
        self.assertEqual(cite("artigos 120.º, n.os 2 e 3, e 121.º- B, n.º 4"), [
            {"artigo": ["120"], "numero": ["2", "3"]}, {"artigo": ["121-B"], "numero": ["4"]},
        ])
        self.assertEqual(cite("artigos 90.º, n.º 1, e 90.º- B, n.º 2"), [
            {"artigo": ["90"], "numero": ["1"]}, {"artigo": ["90-B"], "numero": ["2"]},
        ])

    def test_spaced_suffix_at_the_end_of_a_range(self):
        # Decreto-Lei n.º 34/2008, art. 4.º
        text = "os artigos 446.º-A e 447.º-A a 447.º- D aditados por este decreto-lei"
        (citation,) = build_citations(text, tokenize(text))
        self.assertEqual([(i.value, i.range_role) for i in citation.artigo.items],
                         [("446-A", ""), ("447-A", "start"), ("447-D", "end")])

    def test_heading_separator_is_not_an_article_suffix(self):
        self.assertEqual(cite("O lote 13.º- B, n.º 3"), [])
        self.assertEqual(cite("Os artigos 1.º e 2.º são aplicáveis ao lote 13.º- B, n.º 3."), [{"artigo": ["1", "2"]}])
        for heading in ("Artigo 5.º - A presente lei", "Artigo 5.º- A presente lei", "Artigo 5.º -Aprovação"):
            with self.subTest(heading=heading):
                self.assertEqual(cite(heading), [{"artigo": ["5"]}])

    def test_following_labels_share_the_owner_of_a_spaced_suffix(self):
        labels = "n.º 3: área de 150 metros; n.º 4: área de 200 metros; n.º 5: área de 300 metros."
        self.assertEqual(cite("O lote 13.º- B, " + labels), [])
        self.assertEqual(cite("artigo 13.º- B, " + labels), cite("artigo 13.º-B, " + labels))

    def test_article_with_a_three_letter_suffix(self):
        # Portaria n.º 268/2025/1, artigo 230.º-XXX
        self.assertEqual(cite("no que respeita às ações previstas nas alíneas a) e b) do artigo 230.º-VVV, tendo em conta a missão que prossegue;")[0]["artigo"], ["230-VVV"])
        # Código da Propriedade Industrial, artigo 231.º: an article of the treaty, not artigo 6.º of the code.
        text = "quaisquer sinais abrangidos pelo artigo 6.º-ter da Convenção da União de Paris para a Proteção da Propriedade Industrial, salvo autorização;"
        (citation,) = build_citations(text, tokenize(text))
        self.assertEqual(text[citation.start : citation.end], "artigo 6.º-ter da Convenção da União de Paris para a Proteção da Propriedade Industrial")
        (item,) = citation.artigo.items
        self.assertEqual((text[item.start:item.end], item.value), ("6.º-ter", "6-TER"))

    def test_digit_after_the_letter_belongs_to_the_act_number(self):
        # Decreto-Lei n.º 116/2008, artigo 27.º. The article and the act both have a suffix.
        text = "enquanto não entrar em vigor o n.º 2 do artigo 6.º-A do Decreto-Lei n.º 519-F2/79, de 29 de Dezembro, aditado pelo artigo 18.º deste decreto-lei"
        first, second = build_citations(text, tokenize(text))
        self.assertEqual(text[first.start : first.end], "n.º 2 do artigo 6.º-A do Decreto-Lei n.º 519-F2/79, de 29 de Dezembro")
        self.assertEqual(shape(first), {"numero": ["2"], "artigo": ["6-A"]})
        act = first.inst.inst
        self.assertEqual((act["type"], act["number"], act["year"]), ("dec-lei", "519-f2", 1979))
        self.assertEqual(text[second.start : second.end], "artigo 18.º deste decreto-lei")

    def test_damaged_eu_link_stops_before_the_next_citation(self):
        # DL 152/2009, art. 4.º. The first opening tag has no '>'. A later
        # intact link must not consume the text between the two numbers.
        first = ('artigo 4.º do Regulamento (CE) n.º <a href="eurlex.asp?ano=2004&id=304R0853" '
                 'title="Link para Regulamento da Comunidade Europeia!\ufffd853/2004</`\ufffd')
        middle = "artigos 5.º e 6.º do presente decreto-lei"
        last = 'Artigo 2.º do Regulamento (CE) n.º <a href="eurlex.asp?ano=2004&id=304R0882">882/2004</a>'
        text = f"{first}, nos termos dos {middle}; {last}"
        citations = build_citations(text, tokenize(text))
        self.assertEqual([text[c.start:c.end] for c in citations], [first, middle, last])
        self.assertEqual([citations[i].inst.inst["number"] for i in (0, 2)], ["853/2004", "882/2004"])
        self.assertEqual(citations[0].inst.inst["text"], "Regulamento (CE) n.º 853/2004")
        # A damaged title without a delimited label gives no reliable number.
        text = first.split("!")[0] + " 1069/2009, nos termos dos " + middle + "; " + last
        self.assertEqual([t.inst["number"] for t in tokenize(text) if t.kind == "inst" and t.inst["class"] == "eu"],
                         ["882/2004"])

    def test_partial_act_numbers_are_not_citations(self):
        # A list of acts can start with a compound number (Decreto-Lei n.º 32/2018, artigo 12.º).
        self.assertEqual(cite("n.os 519-N1/79 (cria o ramo de clínica geral"), [])
        # An unknown series must not fall back to the act numbered 203.
        text = "artigo 8.º da Portaria n.º 203-B/2024/11"
        (citation,) = build_citations(text, tokenize(text))
        self.assertIsNone(citation.inst)
        self.assertTrue(citation.tail)

    def test_list_and_range_of_alineas(self):
        found = cite("isentas ao abrigo das alíneas a) a j), p) e q) do n.º 1 do artigo 14.º")[0]
        self.assertEqual((found["artigo"], found["numero"]), (["14"], ["1"]))
        self.assertEqual([found["alinea"][0], found["alinea"][-2], found["alinea"][-1]], ["a", "p", "q"])
        self.assertIn("j", found["alinea"])

    def test_superscript_numeros_keep_their_source_offsets(self):
        # Decreto-Lei n.º 108/2026, annex, art. 6.º and Lei n.º 41/2024, annex, art. 7.º.
        for head in ("n.<sup>os </sup>", "n.<sup>os</sup> ", "n.<sup>os</sup><sup> </sup>"):
            with self.subTest(head=head):
                text = "prevista nos " + head + "2 e 3 do artigo 89.º, limitando-se"
                (citation,) = build_citations(text, tokenize(text))
                self.assertEqual(shape(citation), {"numero": ["2", "3"], "artigo": ["89"]})
                self.assertEqual(text[citation.start : citation.end], head + "2 e 3 do artigo 89.º")
                self.assertEqual([text[i.start : i.end] for i in citation.numero.items], ["2", "3"])

    def test_superscript_range_ends_at_the_article(self):
        # Decreto-Lei n.º 108/2026, annex, art. 57.º
        text = "nos n.<sup>os </sup>1 a 3 do artigo 44.º e no artigo 45.º"
        first, second = build_citations(text, tokenize(text))
        self.assertEqual(shape(first), {"numero": ["1", "3"], "artigo": ["44"]})
        self.assertEqual([i.range_role for i in first.numero.items], ["start", "end"])
        self.assertEqual(text[second.start : second.end], "artigo 45.º")

    def test_superscript_numbers_of_acts_and_tables_are_not_provisions(self):
        # Decreto-Lei n.º 108/2026, annex, art. 49.º
        self.assertEqual(cite("ao abrigo dos Decretos-Leis n.<sup>os </sup>289/73, de 6 de junho, e 400/84"), [])
        self.assertEqual(cite("de acordo com os n.<sup>os </sup>3, 8 e 9 do quadro I."), [])

    def test_superscript_does_not_make_another_acts_article_local(self):
        # Decreto Regulamentar Regional n.º 26/2024/M, art. 26.º
        text = ("São repristinados os artigos 1.º, 5.º, 6.º a 9.º, 11.º, 12.º, n.<sup>os </sup>2 a 4, "
                "e 13.º e os anexos iv e v do Decreto Regulamentar Regional n.º 11/2022/M, de 4 de julho.")
        citations = build_citations(text, tokenize(text))
        self.assertIn("12", shape(citations[0])["artigo"])
        self.assertFalse(any(c.inst is None and "13" in shape(c).get("artigo", []) for c in citations))

    def test_first_number_can_have_a_plain_letter_ordinal(self):
        for head in ("n.os ", "n.<sup>os</sup> "):
            self.assertEqual(cite(head + "2.o e 3.o do artigo 5.º"), [{"numero": ["2", "3"], "artigo": ["5"]}])

    def test_number_list_stops_at_an_article(self):
        # "n.os 2 e 3, e 136.º": 136.º is an article, not a third número.
        for head in ("n.os ", "n.<sup>os </sup>"):
            found = cite("o disposto nos artigos 133.º, " + head + "2 e 3, e 136.º")
            self.assertEqual(found, [{"artigo": ["133"], "numero": ["2", "3"]}, {"artigo": ["136"]}])
            for numbers in ("2 e 3", "2.º e 3.º"):
                with self.subTest(head=head, numbers=numbers):
                    found = cite(f"os artigos 120.º, {head}{numbers}, e 121.º-B, n.º 4")
                    self.assertEqual(found, [{"artigo": ["120"], "numero": ["2", "3"]}, {"artigo": ["121-B"], "numero": ["4"]}])

    def test_each_article_names_its_own_code(self):
        # Código do IVA, artigo 78.º, n.º 16
        text = "processo de documentação fiscal previsto nos artigos 130.º do Código do IRC e 129.º do Código do IRS."
        first, second = build_citations(text, tokenize(text))
        self.assertEqual([(shape(c), c.inst.inst["text"]) for c in (first, second)], [
            ({"artigo": ["130"]}, "Código do IRC"), ({"artigo": ["129"]}, "Código do IRS"),
        ])
        self.assertEqual(text[first.start : first.end], "artigos 130.º do Código do IRC")
        self.assertEqual(text[second.start : second.end], "129.º do Código do IRS")

    def test_article_lists_with_three_instruments(self):
        # Lei n.º 61/93, artigo 5.º
        text = ("do disposto nos artigos 47.º do Código Penal, 26.º e 27.º do Decreto-Lei n.º 402/82, "
                "de 23 de Setembro, e 488.º e 489.º do Código de Processo Penal;")
        citations = build_citations(text, tokenize(text))
        self.assertEqual([(shape(c)["artigo"], c.inst.inst["text"]) for c in citations], [
            (["47"], "Código Penal"),
            (["26", "27"], "Decreto-Lei n.º 402/82, de 23 de Setembro"),
            (["488", "489"], "Código de Processo Penal"),
        ])

    def test_article_qualifiers_stay_with_their_instrument(self):
        # Decreto-Lei n.º 343/98, artigo 20.º
        text = "artigos 167.º do Código das Sociedades Comerciais e 70.º, n.º 1, alínea a), do Código do Registo Comercial"
        first, second = build_citations(text, tokenize(text))
        self.assertEqual(shape(first), {"artigo": ["167"]})
        self.assertEqual(shape(second), {"artigo": ["70"], "numero": ["1"], "alinea": ["a"]})
        self.assertEqual(second.inst.inst["text"], "Código do Registo Comercial")
        # Portaria n.º 261/95, artigo 32.º
        text = ("artigos 8.º, n.º 1, do Decreto-Lei n.º 437/91, de 8 de Novembro, "
                "e 30.º do Decreto Regulamentar n.º 3/88, de 22 de Janeiro.")
        self.assertEqual(cite(text), [{"artigo": ["8"], "numero": ["1"]}, {"artigo": ["30"]}])

    def test_shared_head(self):
        citations = build_citations(text := "nos termos da alínea e) do n.º 2 e do n.º 3 do artigo 1097.º", tokenize(text))
        self.assertEqual([shape(c) for c in citations], [{"numero": ["2"], "alinea": ["e"]}, {"artigo": ["1097"], "numero": ["3"]}])
        self.assertTrue(citations[0].shares_head_with_next)

    def test_alineas_with_separate_parents(self):
        # Código do IVA, art. 87.º n.º 4. The second reference includes the c).
        text = "as alíneas a) do n.º 2 do artigo 65.º e c) do n.º 1 do artigo 67.º"
        first, second = build_citations(text, tokenize(text))
        self.assertEqual(shape(first), {"alinea": ["a"], "numero": ["2"], "artigo": ["65"]})
        self.assertEqual(shape(second), {"alinea": ["c"], "numero": ["1"], "artigo": ["67"]})
        self.assertEqual(text[second.start:second.end], "c) do n.º 1 do artigo 67.º")
        # Código do IRS, art. 119.º n.º 7 b).
        self.assertEqual(cite("alíneas a) e b) do n.º 1 e b) do n.º 2"), [
            {"alinea": ["a", "b"], "numero": ["1"]}, {"alinea": ["b"], "numero": ["2"]},
        ])

    def test_continuation_keeps_each_range_with_its_article(self):
        # Decreto-Lei n.º 12/2006, art. 96.º.
        text = "alíneas a) a g) do artigo 212.º, a) a j), m) e n) do artigo 213.º e a) a g) do artigo 214.º"
        first, middle, last = build_citations(text, tokenize(text))
        self.assertEqual(shape(middle), {"alinea": ["a", "j", "m", "n"], "artigo": ["213"]})
        self.assertEqual([i.range_role for i in middle.alinea.items], ["start", "end", "", ""])
        self.assertEqual([text[i.start:i.end] for i in middle.alinea.items], ["a)", "j)", "m)", "n)"])
        self.assertEqual(shape(last), {"alinea": ["a", "g"], "artigo": ["214"]})

    def test_subalineas_with_separate_alineas(self):
        # Decreto Regulamentar Regional n.º 4/2015/A, art. 2.º.
        text = "subalíneas iii) e iv) da alínea a), iv) e v) da alínea b) e i) da alínea d), do artigo 4.º"
        citations = build_citations(text, tokenize(text))
        self.assertEqual([shape(c) for c in citations], [
            {"sub": ["iii", "iv"], "alinea": ["a"]},
            {"sub": ["iv", "v"], "alinea": ["b"]},
            {"sub": ["i"], "alinea": ["d"], "artigo": ["4"]},
        ])
        self.assertEqual([text[c.start:c.end] for c in citations], [
            "subalíneas iii) e iv) da alínea a)", "iv) e v) da alínea b)", "i) da alínea d), do artigo 4.º",
        ])

    def test_alinea_of_an_alinea_is_a_subalinea(self):
        # Portaria n.º 196/98, art. 55.º: the items of art. 54.º, alínea a), are cited as
        # "alínea i)". An alínea does not contain alíneas, so the first is a subalínea.
        self.assertEqual(cite("b) No caso previsto na alínea i) da alínea a) do artigo 54.º, os sistemas"),
                         [{"sub": ["i"], "alinea": ["a"], "artigo": ["54"]}])
        self.assertEqual(cite("c) No caso previsto nas alíneas ii) a iv) da alínea a) do artigo 54.º"),
                         [{"sub": ["ii", "iv"], "alinea": ["a"], "artigo": ["54"]}])
        self.assertEqual(cite("referidos nas alíneas i) das alíneas a) e b) do artigo 54.º"),
                         [{"sub": ["i"], "alinea": ["a", "b"], "artigo": ["54"]}])
        # Only roman labels: "alínea b) da alínea a)" is left as it was.
        self.assertEqual(cite("na alínea b) da alínea a) do n.º 1"), [{"alinea": ["b"]}, {"alinea": ["a"], "numero": ["1"]}])
        # Another alínea after "e" is not a parent.
        self.assertEqual(cite("alínea i) e alínea a) do artigo 3.º"), [{"alinea": ["i"]}, {"alinea": ["a"], "artigo": ["3"]}])

    def test_subalineas_can_share_the_article_but_have_different_alineas(self):
        # Portaria n.º 238/2016, art. 99.º. "vii)" cannot be part of the preceding alínea list.
        text = "subalíneas vi) da alínea a) e vii) da alínea b) do artigo 95.º"
        first, second = build_citations(text, tokenize(text))
        self.assertTrue(first.shares_head_with_next)
        self.assertEqual(shape(first), {"sub": ["vi"], "alinea": ["a"]})
        self.assertEqual(shape(second), {"sub": ["vii"], "alinea": ["b"], "artigo": ["95"]})

    def test_bare_labels_require_a_plural_head_and_another_parent(self):
        for text in ("alínea a) do n.º 1 e b) do n.º 2", "alíneas a) e b) do n.º 1;\nc) Do n.º 2",
                     "alíneas a) do n.º 1, salvo indicação, b) do n.º 2"):
            self.assertEqual(cite(text)[-1], {"numero": ["2"]}, text)
        self.assertEqual(cite("subalíneas i) e ii) das alíneas a) e b) do n.º 1"),
                         [{"sub": ["i", "ii"], "alinea": ["a", "b"], "numero": ["1"]}])

    def test_different_parent_levels_do_not_share_an_article(self):
        # Decreto-Lei n.º 66/2011, art. 12.º n.º 6. Art. 13.º has no n.º 2.
        text = "Sem prejuízo do disposto nas alíneas a) do n.º 2 e b) do artigo seguinte"
        first, second = build_citations(text, tokenize(text))
        self.assertFalse(first.shares_head_with_next)
        self.assertEqual(shape(second), {"alinea": ["b"], "artigo": "rel:seguinte"})
        # The same boundary can occur after another group with an omitted head.
        longer = "alíneas c) do n.º 1, a) do n.º 2 e b) do artigo seguinte"
        self.assertFalse(build_citations(longer, tokenize(longer))[1].shares_head_with_next)

    def test_qualifier_does_not_end_a_list(self):
        # Código de Processo Penal, art. 187.º, n.º 2, alínea e): the list goes on past "na parte
        # em que remete para", and the Código Penal named at its end may own every member.
        text = "prevista nos artigos 262.º, 264.º, na parte em que remete para o artigo 262.º, e 267.º, na parte em que remete para os artigos 262.º e 264.º do Código Penal, bem como"
        citations = build_citations(text, tokenize(text))
        self.assertEqual([c.coordinated_with_next for c in citations], [True, True, False])
        self.assertEqual([c.inst is not None for c in citations], [False, False, True])

    def test_owner_named_after_the_citation(self):
        def tails(text):
            return [citation.tail for citation in build_citations(text, tokenize(text))]

        # Decreto Regulamentar n.º 84/2007, artigo 51.º; Decreto-Lei n.º 198/2006, artigo 4.º
        self.assertEqual(tails("no quadro do protocolo previsto no n.º 5 do artigo 3.º da Orgânica da AIMA, I. P., os advogados"), ["Orgânica da AIMA"])
        self.assertEqual(tails("devem cumprir o preceituado na regra n.º 10 do Regulamento Internacional para Evitar Abalroamentos no Mar (RIEAM)."), ["Regulamento Internacional para Evitar Abalroamentos no Mar"])
        # Portaria n.º 216/2024/1, artigo 3.º; Lei n.º 41/2015, artigo 37.º
        self.assertEqual(tails("ao abrigo do disposto no artigo 53.º, n.º 1, da Lei Postal."), ["Lei Postal"])
        self.assertEqual(tails("nos casos previstos no n.º 2 do artigo 385.º e no artigo 386.º, ambos do CCP;"), ["", "CCP"])
        # After a comma another clause may begin. Portaria n.º 231/2011, artigo 14.º; Estatuto dos Benefícios Fiscais, artigo 58.º-A
        self.assertEqual(tails("é considerado o parecer referido no n.º 3 do artigo 12.º, da Direcção Regional de Educação do Algarve, a quem podem ser solicitados"), [""])
        self.assertEqual(tails("da AT, quanto à alínea c), do IAPMEI, I. P., ou da AICEP, E. P. E., quanto à alínea d), da Agência Nacional de Inovação, S. A."), ["", ""])

    def test_possessive_inside_a_chain(self):
        # Decreto-Lei n.º 50/2019, artigo 14.º
        self.assertEqual(cite("nos termos do segundo parágrafo do n.º 2 do seu artigo 58.º"), [{"artigo": ["58"], "numero": ["2"]}])

    def test_entries_of_a_register_are_not_citations(self):
        # Decreto-Lei n.º 20/2012, artigo 12.º
        self.assertEqual(cite("inscrito na matriz predial urbana da freguesia de Alcântara sob o artigo n.º 452 e descrito na 6.ª Conservatória do Registo Predial de Lisboa sob os n.os 6999, 7000 e 7001"), [])
        # Decreto-Lei n.º 62/93, artigo 1.º; Decreto-Lei n.º 151/94, artigo 1.º
        self.assertEqual(cite("inscrito na matriz predial urbana sob o artigo 6475 da freguesia da Sé, confrontando a norte com asilo de Santa Isabel"), [])
        self.assertEqual(cite("inscrito no livro modelo n.º 26 da 1.ª Repartição de Finanças de Castelo Branco sob o n.º 85, confrontando a sul com a estrada nacional n.º 119"), [])
        # Portaria n.º 1445-A/95, artigo 56.º: the number of a pattern, with a real citation after it.
        self.assertEqual(cite("O boné de pala do padrão n.º 2 é idêntico ao descrito no artigo 55.º, excepto na forra"), [{"artigo": ["55"]}])
        # Decreto Regulamentar n.º 11/2015, artigo 59.º; Portaria n.º 1445-A/95, artigo 187.º
        self.assertEqual(cite("d) O Regimento de Infantaria n.º 14; e) O Regimento de Infantaria n.º 15;"), [])
        self.assertEqual(cite("Os componentes dos distintivos dos postos das praças, conforme figura n.º 178, são os seguintes:"), [])
        self.assertEqual(cite("10 - O n.º 1 não é aplicável aos casos do n.º 3."), [{"numero": ["1"]}, {"numero": ["3"]}])
        self.assertEqual(cite("dos padrões n.º 1: fita com 0,040 m de largura e quatro cordões; n.º 2: fita com 0,016 m de largura e dois cordões; n.º 3: fita com 0,020 m"), [])
        self.assertEqual(cite("Os prazos referidos nos artigos 90.º, n.º 1, 90.º-A, n.º 1, e 90.º-B, n.º 2, contam-se")[-1]["numero"], ["2"])
        self.assertEqual(cite("«ANEXO 7 Bancos (N.º 7 do artigo 4.º, n.º 3 do artigo 55.º)")[0], {"artigo": ["4"], "numero": ["7"]})
        # Decreto-Lei n.º 289/2003, artigo 21.º: alíneas of a numbered norm.
        self.assertEqual(cite("nos termos das normas JAR-OPS 1.340, alínea d), e 3.340, alíneas b) e d)."), [])
        # Decreto-Lei n.º 265/72, artigo 244.º: "sob" before a citation.
        self.assertEqual(cite("As licenças indicadas sob os n.os 1) e 2) da alínea ss) do n.º 1 do artigo 10.º apenas são concedidas")[0]["artigo"], ["10"])

    def test_do_left_out_before_an_article(self):
        # Regime Geral das Instituições de Crédito e Sociedades Financeiras, artigo 145.º-X, n.º 16
        text = "créditos elegíveis referidos no n.º 1 artigo 138.º-AQ, na alínea a) do n.º 1 do artigo 138.º-AR e no n.º 2 do artigo 138.º-AV"
        citations = build_citations(text, tokenize(text))
        self.assertEqual([shape(c) for c in citations], [
            {"artigo": ["138-AQ"], "numero": ["1"]},
            {"artigo": ["138-AR"], "numero": ["1"], "alinea": ["a"]},
            {"artigo": ["138-AV"], "numero": ["2"]},
        ])
        self.assertEqual(text[citations[0].start : citations[0].end], "n.º 1 artigo 138.º-AQ")
        # Portaria n.º 54/2016, annex, artigo 3.º; Decreto-Lei n.º 45/2017, artigo 30.º
        self.assertEqual(cite("no âmbito das ações previstas na alínea h) do n.º 1 artigo anterior;"), [{"artigo": "rel:anterior", "numero": ["1"], "alinea": ["h"]}])
        self.assertEqual(cite("A falta das informações referidas nas alíneas g) e h) artigo 6.º ou nas alíneas g) e h) do n.º 2 do artigo 8.º"), [
            {"artigo": ["6"], "alinea": ["g", "h"]}, {"artigo": ["8"], "numero": ["2"], "alinea": ["g", "h"]},
        ])
        # The number may belong to the article before it, and a heading may start on the next line.
        self.assertEqual(cite("nos termos do artigo 5.º, n.º 1 artigo 6.º"), [{"artigo": ["5"], "numero": ["1"]}, {"artigo": ["6"]}])
        self.assertEqual(cite("nos termos do artigo 5.º n.º 1 artigo 6.º"), [{"artigo": ["5"]}, {"numero": ["1"]}, {"artigo": ["6"]}])
        self.assertEqual(cite("nos termos do n.º 1\nArtigo 6.º"), [{"numero": ["1"]}, {"artigo": ["6"]}])

    def test_street_numbers_are_not_citations(self):
        # Decreto-Lei n.º 43-B/2024, artigo 16.º; Lei n.º 37/97, artigo 4.º, n.º 6.
        self.assertEqual(cite("O edifício sito na Avenida João XXI, n.º 63, em Lisboa, tem a denominação de «Campus XXI»."), [])
        self.assertEqual(cite("seguindo pelo norte a Rua do Dr. Azevedo Neves até ao n.º 90, depois inflecte para norte"), [])
        # Keep a bare Roman numeral outside addresses and an explicit article after a street name.
        self.assertEqual(cite("anexo XXI, n.º 3"), [{"numero": ["3"]}])
        self.assertEqual(cite("Avenida João XXI, n.º 3 do artigo 5.º"), [{"artigo": ["5"], "numero": ["3"]}])
        self.assertEqual(cite("Rua do Dr. Azevedo Neves até ao n.º 2 do artigo 5.º"), [{"artigo": ["5"], "numero": ["2"]}])

    def test_dated_publication_numbers_are_not_citations(self):
        # Portaria n.º 252/2019, artigo 1.º; Portaria n.º 259/2022, artigo 1.º; Portaria n.º 37-A/2021, artigo 22.º.
        self.assertEqual(cite("publicadas no Boletim do Trabalho e Emprego (BTE), n.º 24, de 29 de junho de 2019, são estendidas"), [])
        self.assertEqual(
            cite(
                "publicadas no Boletim do Trabalho e Emprego (BTE), n.º 41, de 8 de novembro de 2019, "
                "n.º 2, de 15 de janeiro de 2021, e n.º 39, de 22 de outubro de 2021, são estendidas"
            ),
            [],
        )
        self.assertEqual(cite("publicado no Diário da República, I.P, n.º 101, de 27 de maio de 2019, é de 650 000,00 euros."), [])
        self.assertEqual(cite("publicado no Jornal Oficial (JO), n.º 140, de 8.6.1977, para efeitos de registo."), [])
        # Keep real citations followed by a dated period or appearing later in the same sentence.
        self.assertEqual(cite("o disposto no n.º 2, de 1 de janeiro de 2020 a 31 de dezembro de 2020"), [{"numero": ["2"]}])
        self.assertEqual(cite("o disposto no n.º 2, de 1 de janeiro de 2020 em diante"), [{"numero": ["2"]}])
        self.assertEqual(
            cite("publicadas no Boletim do Trabalho e Emprego (BTE), n.º 24, de 29 de junho de 2019, nos termos do n.º 1 do artigo 514.º"),
            [{"artigo": ["514"], "numero": ["1"]}],
        )

    def test_offsets_give_back_the_exact_words(self):
        text = "É correspondentemente aplicável o disposto no n.º 4 do artigo 256.º"
        citation = build_citations(text, tokenize(text))[0]
        self.assertEqual(text[citation.start : citation.end], "n.º 4 do artigo 256.º")

    def test_artigo_with_numero_prefix(self):
        # Diretiva n.º 3/2026, artigo 10.º, n.º 2
        text = "produzindo os efeitos previstos no artigo n.º 68.º, n.º 5 do RRC."
        citations = build_citations(text, tokenize(text))
        self.assertEqual(len(citations), 1)
        self.assertEqual(shape(citations[0]), {"artigo": ["68"], "numero": ["5"]})
        self.assertEqual(citations[0].tail, "RRC")
        # Decreto-Lei n.º 86-A/2010, annex, artigo 217.º, alínea a)
        text = "os limites e os procedimentos previstos nos artigos n.os 219.º a 225.º;"
        citations = build_citations(text, tokenize(text))
        self.assertEqual(len(citations), 1)
        self.assertEqual(shape(citations[0]), {"artigo": ["219", "225"]})
        self.assertTrue(citations[0].artigo.plural)
        # Known grammar example in docs/limitations.md and CONTRIBUTING.md
        text = "nos termos do artigo n.º 14 do Decreto Legislativo Regional n.º 3/2015/A"
        citations = build_citations(text, tokenize(text))
        self.assertEqual(len(citations), 1)
        self.assertEqual(shape(citations[0]), {"artigo": ["14"]})
        self.assertIsNotNone(citations[0].inst)
        self.assertEqual(
            (citations[0].inst.inst["type"], citations[0].inst.inst["number"], citations[0].inst.inst["year"], citations[0].inst.inst["region"]),
            ("declegreg", "3", 2015, "a"),
        )
        # Ascending chain with redundant n.º after artigo
        text = "nos termos do n.º 2 do artigo n.º 68.º do Código Civil"
        citations = build_citations(text, tokenize(text))
        self.assertEqual(len(citations), 1)
        self.assertEqual(shape(citations[0]), {"artigo": ["68"], "numero": ["2"]})
        self.assertIsNotNone(citations[0].inst)
        self.assertEqual(citations[0].inst.inst["text"], "Código Civil")
        # Negative and boundary guards
        # Decreto-Lei n.º 102-D/2020, annex, art. 90.º; Decreto-Lei n.º 152-D/2017, art. 90.º
        self.assertEqual(
            cite("em violação do disposto no artigo n.º 1 do artigo 63.º"),
            [{"artigo": ["63"], "numero": ["1"]}],
        )
        self.assertEqual(cite("nos termos do artigo, n.º 3"), [{"numero": ["3"]}])
        self.assertEqual(cite("nos termos do presente artigo n.º 2"), [{"artigo": "rel:presente"}, {"numero": ["2"]}])
        self.assertEqual(cite("nos termos deste artigo n.º 2"), [{"artigo": "rel:presente"}, {"numero": ["2"]}])
        self.assertEqual(cite("nos termos do mesmo artigo n.º 2"), [{"artigo": "rel:anafora"}, {"numero": ["2"]}])
        self.assertEqual(cite("nos termos do artigo n.º 14/2015"), [])
        self.assertEqual(cite("artigo n.º 2.3"), [])
        self.assertEqual(cite("nos termos do artigo n.º 14-A do Código Civil"), [{"artigo": ["14-A"]}])
        self.assertEqual(cite("nos termos do artigo n.º 14-A/2015"), [])
        self.assertEqual(cite("nos termos do artigo 14-A/2015"), [])
        self.assertEqual(cite("nos termos do artigo n.º 519-F2/79"), [])

    def test_external_division_and_standard_tails(self):
        # Real sentences from Portaria n.º 254/2017 (art. 1.º, n.º 1), Portaria n.º 402/2015
        # (art. 4.º, n.º 1), and Decreto-Lei n.º 133/2006 (art. 3.º, n.º 2).
        def tails_for(text):
            return [c.tail for c in build_citations(text, tokenize(text))]

        self.assertEqual(
            tails_for(
                "previstos nas subalíneas i), iv), v) e vi) da alínea l) "
                "do ponto 2 da Resolução do Conselho de Ministros (RCM) n.º 101-A/2017, de 12 de julho"
            ),
            ["ponto 2 da Resolução do Conselho de Ministros"],
        )
        self.assertEqual(
            tails_for("atividades previstas nas alíneas a) e b) do parágrafo 316 das mesmas Orientações, e após aprovação"),
            ["parágrafo 316 das mesmas Orientações"],
        )
        self.assertEqual(
            tails_for("marcados em conformidade com o n.º 6 da norma EN611, parte 2, de modo permanente"),
            ["norma EN611"],
        )
        # Negative guards: self-references, local annexes, lower-case standard codes, prose, and bare points.
        for text in (
            "previsto na alínea a) do ponto 2 do presente diploma",
            "nos termos do n.º 1 do ponto 2 do Anexo I",
            "nos termos da alínea a) do ponto 2 do referido anexo",
            "nos termos do n.º 6 da norma de 2020",
            "nos termos do n.º 6 da norma en611",
            "nos termos do n.º 1 do ponto de vista da Administração",
        ):
            self.assertEqual(tails_for(text), [""], text)
        self.assertEqual(tails_for("nos termos da alínea a) do ponto 2 do artigo 5.º"), ["", ""])

        # Backtracking guard: long whitespace run after a standard code prefix stays linear.
        adversarial = "nos termos do n.º 6 da norma EN" + " " * 10000 + "x"
        self.assertEqual(tails_for(adversarial), [""])


class Normalizer(unittest.TestCase):
    def test_article_designation(self):
        self.assertEqual(article_designation("Artigo 1422.º-B"), "1422-B")
        self.assertEqual(article_designation("Artigo 10.º"), "10")
        self.assertEqual(article_designation("Artigo único"), "unico")
        self.assertIsNone(article_designation("Disposições finais"))

    def test_amendment_note(self):
        note = "Alterado pelo/a Artigo 2.º do/a [L]Lei n.º 49/2018  - Diário da República n.º 156/2018, Série I de 2018-08-14[/L], em vigor a partir de 2019-02-10"
        parsed = parse_amendment(note)
        self.assertEqual((parsed["action"], parsed["amending_article"], parsed["effective_date"]), ("alterado", "Artigo 2.º", "2019-02-10"))
        self.assertTrue(parsed["amending_title"].startswith("Lei n.º 49/2018"))
        self.assertEqual(parsed["raw"], note)

    def test_notes_that_do_not_amend(self):
        # Lei n.º 2/2014 (Código do IRC), artigo 9.º; Decreto Legislativo Regional n.º 14/2020/M, artigo 11.º
        back = parse_amendment('Reposto em Vigor pelo/a Artigo 133.º do/a [L]<a rel ="nofollow" href="/dr/detalhe/lei/7-a-2016-73958532" target="_blank" title=Lei n.º 7-A/2016">Lei n.º 7-A/2016  - Diário da República n.º 62/2016, 1º Suplemento, Série I de 2016-03-30</a>[/L], em vigor a partir de 2016-03-31.')
        self.assertEqual((back["action"], back["amending_article"], back["effective_date"]), ("reposto", "Artigo 133.º", "2016-03-31"))
        struck = parse_amendment('Declarada Inconstitucionalidade pelo/a  III - Decisão do/a [L]<a rel ="nofollow" href="/dr/detalhe/acordao-tribunal-constitucional/68-2024-853529309" target="_blank">Acórdão do Tribunal Constitucional n.º 68/2024  - Diário da República n.º 39/2024, Série I de 2024-02-23</a>[/L]')
        self.assertEqual(struck["action"], "inconstitucional")
        self.assertTrue(struck["amending_title"].startswith("Acórdão do Tribunal Constitucional n.º 68/2024"))

    def test_unknown_note_is_kept_not_guessed(self):
        self.assertEqual(parse_amendment("Ver nota do editor"), {"action": "other", "raw": "Ver nota do editor"})

    def test_state_says_in_force_and_the_latest_note_says_repealed(self):
        # Código Civil, artigo 1499.º (enfiteuse): VersaoEstadoId 6, the wording kept.
        notes = [
            parse_amendment("Revogado pelo/a Artigo 1.º do/a [L]Decreto-Lei n.º 233/76  - Diário do Governo n.º 79/1976, Série I de 1976-04-02[/L]"),
            parse_amendment("Revogado pelo/a Artigo 7.º do/a [L]Decreto-Lei n.º 195-A/76  - Diário do Governo n.º 64/1976, 2º Suplemento, Série I de 1976-03-16[/L], em vigor a partir de 1976-03-16"),
        ]
        status, repealed_on, issue = article_status("in_force", "O senhorio tem direito: \na) A receber anualmente o foro", "1976-04-02", None, notes, "2026-12-10")
        self.assertEqual((status, repealed_on, issue[0]), ("revoked", None, "status_note_conflict"))
        self.assertIn("Artigo 1.º Decreto-Lei n.º 233/76", issue[1])

    def test_a_repeal_note_may_speak_of_one_numero_only(self):
        # Decreto Legislativo Regional n.º 41/2008/A, artigo 75.º: n.º 5 is still the law.
        notes = [parse_amendment("Revogado pelo/a Artigo 5.º do/a [L]Decreto Legislativo Regional n.º 15/2025/A  - Diário da República n.º 78/2025, Série I de 2025-04-22[/L], em vigor a partir de 2025-04-23, produz efeitos a partir de 2025-01-01")]
        text = "1 - (Revogado.)\n2 - (Revogado.)\n3 - (Revogado.)\n4 - (Revogado.)\n5 - O número de objectivos e competências a fixar nos parâmetros de avaliação e respectivas ponderações devem ser previamente estabelecidos\n6 - (Revogado.)"
        self.assertEqual(article_status("in_force", text, "2025-04-22", "2025-04-23", notes, "2026-12-10"), ("in_force", None, None))

    def test_a_published_repeal_that_has_not_taken_effect(self):
        # Decreto-Lei n.º 278/87, artigo 1.º: VersaoEstadoId 4 already, repealed from 2027.
        notes = [parse_amendment("Revogado pelo/a Artigo 52.º do/a [L]Decreto-Lei n.º 73/2020  - Diário da República n.º 186/2020, Série I de 2020-09-23[/L], em vigor a partir de 2027-01-01")]
        text = "O presente diploma tem por objecto a regulamentação do exercício da pesca marítima e da cultura de espécies marinhas"
        status, repealed_on, issue = article_status("revoked", text, "2020-09-23", "2027-01-01", notes, "2026-12-10")
        self.assertEqual((status, repealed_on, issue[0]), ("in_force", "2027-01-01", "repeal_pending"))
        self.assertEqual(article_status("revoked", text, "2020-09-23", "2027-01-01", notes, "2027-01-01")[:2], ("revoked", "2027-01-01"))


if __name__ == "__main__":
    unittest.main()
