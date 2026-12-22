"""The pipeline end to end, on the fixture snapshot (real articles, no network)."""

import gzip
import hashlib
import http.server
import json
import shutil
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from ptlaw import paths, schema
from ptlaw.analysis import graph
from ptlaw.analysis import model as M
from ptlaw.analysis.findings import analyze
from ptlaw.analysis.pipeline import (
    _ACT_NUMBER,
    _AMENDING_HEADING,
    _ARTICLE_THEN,
    _BARE_ARTICLE_LABEL,
    _BUDGET_YEAR,
    _spent_budget,
    _CALLED_REPEALED,
    _EMERGENCY_DECREE,
    _REVIVES,
    _TAKES_EFFECT,
    approving_act,
    _EMBEDDED_HEADING,
    _OF_THE_ACT,
    _OWN_DEADLINE,
    _OPERATIVE,
    _PINNED_WORDING,
    _READ_AS,
    _REDIRECTS,
    _REFERENCES_TO,
    _REPUBLISHED,
    _REPUBLISHES,
    _quoted_spans,
    _redirected_by_number,
    _TEMPORAL_HEADING,
    _THEN_ARTICLE,
    ArticleContext,
    Corpus,
    _Stop,
    _approved_names,
    _instrument_by_number,
    _kept_apart,
    _name_key,
    _outside_numbering,
    _relative_unit,
    _speaks_of_the_past,
    extract_and_resolve,
    reference_uid,
    resolve_citation,
)
from ptlaw.ingestion.dre import DreError
from ptlaw.ingestion.export import download_snapshot, export_snapshot, import_snapshot
from ptlaw.ingestion.fetch import fetch_all
from ptlaw.parsers.references import build_citations, tokenize
from ptlaw.reports.build import build_reports
from ptlaw.verification.leangen import generate
from tests.support import AS_OF, FIXTURE, Workspace, quiet

CC, CT, CPC = "pt/dec-lei/47344/1966", "pt/lei/7/2009", "pt/lei/41/2013"


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ws = Workspace().__enter__()
        cls.addClassCleanup(cls.ws.__exit__)
        extract_and_resolve(log=quiet)
        generate(log=quiet)

    # ---- resolution ------------------------------------------------------------------
    def test_relative_citation_resolves(self):
        ref = self.ws.reference("b1/art-463/n-2", "alínea e) do número anterior")
        self.assertEqual((ref["status"], ref["target_id"]), (M.RESOLVED, f"{CT}#b1/art-463/n-1/al-e"))

    def test_another_instrument_cannot_borrow_the_citing_article(self):
        conn = self.ws.db()
        self.addCleanup(conn.close)
        corpus = Corpus(conn)

        def targets(text):
            article = dict(corpus.prov[f"{CT}#b1/art-285"], text=text)
            ctx = ArticleContext(corpus, article)
            return [r for i in range(len(ctx.citations)) for r, _ in resolve_citation(ctx, i)]

        for text in ("sem prejuízo do disposto na parte final do n.º 1 da base xiii da concessão.",
                     "Sem prejuízo do disposto no n.º 4 das bases XI aprovadas pelos Decretos-Leis"):
            ref, = targets(text)
            self.assertEqual((ref.status, ref.target_id), (M.AMBIGUOUS, None), text)

        ref, = targets("nos termos do n.º 2 da Base XVIII da Lei n.º 52/2012, de 5 de setembro.")
        self.assertEqual(ref.status, M.EXTERNAL_NAMED)

        # DL 157/2019, art. 10.º n.º 1. Register the cited resolution in the fixture.
        act = "pt/resolconsmin/13-a/2013"
        corpus.by_number[("resolconsmin", "13-a")].append({
            "id": act, "numero": "13-A/2013", "ano": 2013, "publication_date": "2013-03-08",
            "slug": "resolucao-conselho-ministros/2013-839652901",
        })
        ref, = targets("o registo das entidades inscritas como fundações no RNPC referidas no "
                       "n.º 3 da Resolução do Conselho de Ministros n.º 13-A/2013, de 8 de março.")
        self.assertEqual((ref.status, ref.instrument, ref.target_id), (M.AMBIGUOUS, act, None))

        # CT art. 285.º has n.º 2, but no n.º 900. Neither fact tells us
        # where to find a numbered point of a different instrument.
        refs = targets("Nos n.os 2 e 900 da Lei n.º 41/2013, de 26 de junho.")
        self.assertEqual([(r.status, r.instrument, r.target_id) for r in refs], [(M.AMBIGUOUS, CPC, None)] * 2)
        for text in ("No n.º 1 do Código Civil.", "No artigo anterior da Lei n.º 41/2013.",
                     "No n.º 3 da Lei n.º 7/2009."):  # the approving law, outside the code
            ref, = targets(text)
            self.assertEqual((ref.status, ref.target_id), (M.AMBIGUOUS, None), text)

        # The article named at the end of a shared head anchors both números.
        refs = targets("No n.º 1 e no n.º 2 do artigo 248.º do Código de Processo Civil.")
        self.assertEqual([r.target_id for r in refs], [f"{CPC}#b1/art-248/n-1", f"{CPC}#b1/art-248/n-2"])
        for text in ("No n.º 2.", "No n.º 2 do presente Código."):
            self.assertEqual(targets(text)[0].target_id, f"{CT}#b1/art-285/n-2", text)

    def test_numero_printed_as_an_ordinal_or_as_list_items_with_no_article(self):
        # With no article named, the número is looked for in the citing article. CT art. 285.º
        # has n.os 1 to 14 and art. 463.º has n.os 1 to 3.
        conn = self.ws.db()
        self.addCleanup(conn.close)
        corpus = Corpus(conn)

        def targets(text, article="285", **fields):
            ctx = ArticleContext(corpus, dict(corpus.prov[f"{CT}#b1/art-{article}"], text=text, **fields))
            return [(r.status, r.target_id) for i in range(len(ctx.citations)) for r, _ in resolve_citation(ctx, i)]

        doubt = (M.AMBIGUOUS, None)
        # An ordinal that the citing article does not have: a point of an act divided into
        # números, or an article. It was reported as missing.
        for text in (
            # Portaria n.º 334/84, n.º 9.º: the act is divided into números "1.º" to "15.º".
            "Os cursos geral e complementar referidos no n.º 4.º, bem como outros cursos e instruções",
            # Portaria n.º 742/93, annex, artigo 8.º, alínea e): the annex's artigo 8.º has no números.
            "e) Total de tempos de voo nos períodos previstos no n.º 4.º",
        ):
            self.assertEqual(set(targets(text, "463")), {doubt}, text)
        # An ordinal that the citing article has is its own número: older acts print them so,
        # and a newer one slips.
        for text, numbers in (
            # Código Administrativo (Decreto-Lei n.º 31095), artigo 25.º, § único.
            ("§ único. As atribuïções dos n.os 1.º, 3.º e 4.º poderão, mediante acôrdo, ser transferidas", (1, 3, 4)),
            # Decreto-Lei n.º 31/2017, artigo 24.º, n.º 3.
            ("3 - As tarefas referidas no n.º 1.º só podem ser executadas por um subcontratado", (1,)),
        ):
            self.assertEqual(targets(text), [(M.RESOLVED, f"{CT}#b1/art-285/n-{n}") for n in numbers], text)
        # The número is there and its alínea is not: a candidate, as before. Art. 285.º, n.º 1, has no alíneas.
        self.assertEqual(targets("com excepção da referida na alínea d) do n.º 1.º, e às condições"), [(M.TARGET_MISSING, f"{CT}#b1/art-285")])
        # In a repealed article a miss is historical, as before (Decreto-Lei n.º 10-G/2020, art. 6.º, n.º 9).
        self.assertEqual(targets("nos termos do n.º 4.º, mantêm o direito", "463", status="revoked"), [(M.HISTORICAL, f"{CT}#b1/art-463")])

        # Números closed by parentheses are items of a list, whether or not the citing article
        # has a número of that number: art. 285.º has n.os 5, 8, 11 and 12 and not 18, 19 or 24.
        for text in (
            # Decreto-Lei n.º 265/72, artigo 244.º, n.º 2: items of alínea ss) of artigo 10.º, n.º 1, which n.º 1 names.
            "as repartições marítimas devem ser ouvidas quanto à concessão das licenças indicadas sob os n.os 5), 8), 11), 12), 18), 19) e 24).",
            # Decreto-Lei n.º 103/2010, artigo 4.º, n.º 2: rows of the table in anexo II.
            "2 - No que respeita às substâncias identificadas com n.os 2), 5), 15), 20), 22), 23) e 28), as NQA previstas na parte A do anexo II ao presente decreto-lei, aplicam-se",
        ):
            self.assertEqual({status for status, _ in targets(text)}, {M.AMBIGUOUS}, text)
        # In a repealed article the list stays historical: art. 463.º has none of n.os 18, 19, 24.
        self.assertEqual({status for status, _ in targets("das licenças indicadas sob os n.os 18), 19) e 24).", "463", status="revoked")}, {M.HISTORICAL})
        # A parenthesis that closes the sentence's own aside is not one.
        self.assertEqual(targets("(referidos no n.º 4)"), [(M.RESOLVED, f"{CT}#b1/art-285/n-4")])
        self.assertEqual(targets("(referidos nos n.os 4 e 5)"), [(M.RESOLVED, f"{CT}#b1/art-285/n-4"), (M.RESOLVED, f"{CT}#b1/art-285/n-5")])
        # With an article named, the form does not matter.
        self.assertEqual(targets("nos termos do n.º 2.º do artigo 463.º"), [(M.RESOLVED, f"{CT}#b1/art-463/n-2")])
        self.assertEqual(targets("nos termos do n.º 40.º do artigo 463.º"), [(M.TARGET_MISSING, f"{CT}#b1/art-463")])
        self.assertEqual(targets("nos n.os 2) e 3) do artigo 463.º"), [(M.RESOLVED, f"{CT}#b1/art-463/n-2"), (M.RESOLVED, f"{CT}#b1/art-463/n-3")])
        # Código do IVA, artigo 9.º, prints its números "1) 2) 3)", and there "n.os 20) e 21)"
        # are its own. Print n.º 1 of art. 285.º that way to stand for it.
        first = f"{CT}#b1/art-285/n-1"
        corpus.prov[first] = {**dict(corpus.prov[first]), "text": "1) " + corpus.prov[first]["text"][4:]}
        self.assertEqual(targets("nas condições dos n.os 2) e 3)."), [(M.RESOLVED, f"{CT}#b1/art-285/n-2"), (M.RESOLVED, f"{CT}#b1/art-285/n-3")])

    def test_bare_numero_past_the_last_numero_of_the_citing_article(self):
        conn = self.ws.db()
        self.addCleanup(conn.close)
        corpus = Corpus(conn)

        def targets(article, text, **fields):
            ctx = ArticleContext(corpus, dict(corpus.prov[f"{CT}#b1/art-{article}"], text=text, **fields))
            return [(r.status, r.target_id) for i in range(len(ctx.citations)) for r, _ in resolve_citation(ctx, i)]

        doubt = (M.AMBIGUOUS, None)
        # CT art. 463.º has n.os 1 to 3. Portaria n.º 316/2023, regulamento, art. 17.º, n.º 2:
        # n.º 1 is there; n.º 40 is a number of a draw.
        self.assertEqual(targets("463", "um universo de 40 números compreendidos entre o n.º 1 e o n.º 40, para apurar os resultados"),
                         [(M.RESOLVED, f"{CT}#b1/art-463/n-1"), doubt])
        # CT art. 334.º has no números. Portaria n.º 392-A/2008, regulamento, art. 1.º: an axis.
        self.assertEqual(targets("334", "integradas no eixo n.º 4, «Abordagem LEADER»"), [doubt])
        # An alínea describes the inside of an article: still a candidate (Decreto
        # Regulamentar Regional n.º 21/2023/A, art. 8.º, n.º 4).
        self.assertEqual([s for s, _ in targets("334", "4 - Para efeitos do disposto na alínea m) do n.º 1, considera-se valor residual")], [M.TARGET_MISSING])
        # So is a gap below the last número: take n.º 2 out of art. 463.º.
        gone = corpus.prov.pop(f"{CT}#b1/art-463/n-2")
        self.addCleanup(corpus.prov.__setitem__, gone["id"], gone)
        corpus.children[f"{CT}#b1/art-463"] = [c for c in corpus.children[f"{CT}#b1/art-463"] if c != gone["id"]]
        self.assertEqual([s for s, _ in targets("463", "nos termos do n.º 2")], [M.TARGET_MISSING])
        # With the article named, and in a repealed article, nothing changes.
        self.assertEqual([s for s, _ in targets("334", "nos termos do n.º 40 do artigo 463.º")], [M.TARGET_MISSING])
        self.assertEqual([s for s, _ in targets("463", "nos termos do n.º 40", status="revoked")], [M.HISTORICAL])

    def test_alinea_that_does_not_exist(self):
        # N.º 3 says the same words as n.º 2, but its "número anterior" has no alíneas.
        ref = self.ws.reference("b1/art-463/n-3", "alínea e) do número anterior")
        self.assertEqual((ref["status"], ref["confidence"], ref["target_numero"], ref["target_alinea"]), (M.TARGET_MISSING, "high", "2", "e"))

    def test_annex_citing_the_decree_law(self):
        conn = self.ws.db()
        self.addCleanup(conn.close)
        corpus = Corpus(conn)
        article = dict(corpus.prov[f"{CC}#b1/art-1937"], path="Diploma > Anexo I > Artigo 2.º")

        def read(text):
            ctx = ArticleContext(corpus, dict(article, text=text))
            return resolve_citation(ctx, 0)[0][0]

        # DL 240/2004, annex I, art. 2.º. Both bodies have art. 5.º, but only
        # the decree has n.º 4 and its alínea b). It refers back to this annex.
        main, local = f"{CC}#b0/art-5", f"{CC}#b1/art-5"
        corpus.prov[local] = dict(article, id=local, designation="5")
        corpus.prov[main] = dict(article, id=main, body=0, designation="5", path="Diploma > Artigo 5.º",
                                 text="sendo calculados de acordo com o disposto nos artigos 2.º e 3.º do anexo I:")
        corpus.prov[main + "/n-4"] = {"status": "in_force"}
        rate = "I representa a taxa de juro a que se refere a alínea b) do n.º 4 do artigo 5.º do presente diploma;"
        self.assertEqual(read(rate).status, M.TARGET_MISSING)  # the whole address must exist
        corpus.prov[main + "/n-4/al-b"] = {"status": "in_force"}
        ref = read(rate)
        self.assertEqual((ref.status, ref.body, ref.alinea, ref.target_id), (M.RESOLVED, 0, "b", main + "/n-4/al-b"))
        yearly = "a soma dos montantes anuais previstos no n.º 4 do artigo 5.º do presente diploma"
        self.assertEqual(read(yearly).target_id, main + "/n-4")

        # A reference to a different annex does not settle what "diploma" means.
        for text in ("de acordo com a definição do anexo III;", "do anexo I da Diretiva 2014/65/UE, do Parlamento Europeu e do Conselho"):
            corpus.prov[main]["text"] = text
            self.assertEqual(read(rate).status, M.AMBIGUOUS, text)
        corpus.prov[local + "/n-4"] = {"status": "in_force"}
        corpus.prov[local + "/n-4/al-b"] = {"status": "in_force"}
        self.assertEqual(read(rate).target_id, local + "/n-4/al-b")

        # DL 103/2023, annex I, art. 36.º, n.º 5 names the decree-law itself.
        pay = "a remuneração base dos trabalhadores médicos que segue o regime previsto no n.º 2 do artigo 4.º do presente decreto-lei."
        corpus.prov[f"{CC}#b1/art-4"] = dict(article, id=f"{CC}#b1/art-4", designation="4")
        corpus.prov[f"{CC}#b0/art-4"] = dict(corpus.prov[main], id=f"{CC}#b0/art-4", designation="4", path="Diploma > Artigo 4.º")
        corpus.prov[f"{CC}#b0/art-4/n-2"] = {"status": "in_force"}
        self.assertEqual(read(pay).target_id, f"{CC}#b0/art-4/n-2")
        # A reprint speaks of the act reprinted, even when the corpus has
        # no corresponding article in today's version of that act.
        corpus.reprints[(CC, 1)] = CT
        self.assertEqual(read(pay).status, M.TARGET_MISSING)
        article["designation"] = "285"
        self.assertEqual(read(pay).status, M.HISTORICAL)

    def test_annex_citing_an_unindexed_article_of_the_decree_law(self):
        # DL 61/2013, annex I, art. 1.º, n.º 7. DRE gives 6.º-D an Identificacao but no label.
        conn = self.ws.db()
        self.addCleanup(conn.close)
        conn.execute("INSERT INTO provision (id, instrument_id, kind, body, label, dre_identificacao, ord, "
                     "level, status, provenance, content_hash) VALUES (?, ?, 'artigo', 0, '', '6.º-D', 1, "
                     "1, 'in_force', 'dre:fragment', '')", (f"{CC}#frag-1129649975", CC))
        corpus = Corpus(conn)
        article = dict(corpus.prov[f"{CC}#b1/art-1937"],
                       text="sejam comunicadas pela instituição financeira reportante nos termos do artigo 6.º-D do presente decreto-lei.")
        ref = resolve_citation(ArticleContext(corpus, article), 0)[0][0]
        self.assertEqual((ref.status, ref.body, ref.target_id), (M.UNVERIFIABLE, 0, None))

    def test_alinea_cited_in_the_wrong_numero(self):
        ref = self.ws.reference("b1/art-285/n-14", "alínea m) do n.º 1 do artigo 3.º")
        self.assertEqual((ref["status"], ref["target_id"]), (M.TARGET_MISSING, f"{CT}#b1/art-3"))
        conn = self.ws.db()
        self.assertIsNotNone(conn.execute("SELECT 1 FROM provision WHERE id = ?", (f"{CT}#b1/art-3/n-3/al-m",)).fetchone())
        conn.close()

    def test_repealed_target_and_its_updated_sibling(self):
        stale = self.ws.reference("b1/art-1937/al-d", "n.º 3 do artigo 2192.º")
        self.assertEqual((stale["status"], stale["target_id"]), (M.RESOLVED_REVOKED, f"{CC}#b1/art-2192/n-3"))
        updated = self.ws.reference("b1/art-2195/al-b", "n.º 2 do artigo 2192.º")
        self.assertEqual((updated["status"], updated["target_id"]), (M.RESOLVED, f"{CC}#b1/art-2192/n-2"))

    def test_same_provision_does_not_default_to_the_citing_article(self):
        # DLR 13/2010/A, art. 2.º, also republished by DLR 17/2019/A.
        conn = self.ws.db()
        self.addCleanup(conn.close)
        corpus = Corpus(conn)

        def statuses(text):
            article = dict(corpus.prov[f"{CC}#b1/art-2192"], text=text)
            ctx = ArticleContext(corpus, article)
            return [t.status for i in range(len(ctx.citations)) for t, _ in resolve_citation(ctx, i)]

        # Alínea a) names article 6 of the POTRAA rules, outside b)'s sentence.
        text = "b) Dos n.os 3 e 4 do mesmo preceito, para todo o território da Região Autónoma dos Açores."
        self.assertEqual(statuses(text), [M.AMBIGUOUS, M.AMBIGUOUS])
        # Even a coincidental local match (live or repealed) cannot establish the antecedent.
        self.assertEqual(statuses("Nos n.os 2 e 3 do mesmo preceito."), [M.AMBIGUOUS, M.AMBIGUOUS])
        self.assertEqual(statuses("Na alínea b) do mesmo preceito."), [M.AMBIGUOUS])
        self.assertEqual(statuses("Nos n.os 2 e 3."), [M.RESOLVED, M.RESOLVED_REVOKED])
        self.assertEqual(statuses("No n.º 2, ao abrigo do mesmo preceito."), [M.RESOLVED])
        self.assertEqual(statuses("No n.º 2, no n.º 3 ou no n.º 4 do mesmo preceito."), [M.AMBIGUOUS] * 3)
        self.assertEqual(statuses("Na alínea a) e na alínea b) DO MESMO\nPRECEITO."), [M.AMBIGUOUS] * 2)
        self.assertEqual(statuses("No n.º 2. No n.º 3 do mesmo preceito."), [M.RESOLVED, M.AMBIGUOUS])
        self.assertEqual(statuses("No n.º 2 do presente artigo e no n.º 3 do mesmo preceito."),
                         [M.RESOLVED, M.AMBIGUOUS])

        for text in (
            "No n.º 2 e no n.º 3, ambos do mesmo preceito.",
            "Nas alíneas a) e b), ambas do mesmo preceito legal.",
            "Nos n.os 2 e 3, todos do mesmo preceito.",
            "Nos n.os 2 e 3, do mesmo preceito.",
            "No n.º 2 e no número anterior do mesmo preceito.",
        ):
            with self.subTest(text=text):
                self.assertEqual(statuses(text), [M.AMBIGUOUS] * 2)
        # N.º 99 is past the last número of artigo 2192.º, which is ambiguous for a reason of its own.
        self.assertEqual(statuses("No n.º 99. No n.º 3 do mesmo preceito."), [M.AMBIGUOUS, M.AMBIGUOUS])
        self.assertEqual(statuses("No n.º 2 do mesmo preceito e no n.º 3."), [M.AMBIGUOUS, M.RESOLVED_REVOKED])

    def test_same_provision_in_parallel_alineas(self):
        # DL 252/2000, arts. 34, 35 and 41: sibling alíneas refer to the
        # previous número, sometimes through an intervening "mesmo número".
        from ptlaw.analysis.pipeline import Unit

        conn = self.ws.db()
        self.addCleanup(conn.close)
        corpus = Corpus(conn)
        article = corpus.prov[f"{CC}#b1/art-1775"]

        def last(*parts, intro=""):
            ctx = ArticleContext(corpus, dict(article, text=intro + "\n".join(parts)))
            first, second = ctx.units
            first.start = first.end = second.start = 0
            second.end = len(ctx.text)
            start = len(intro)
            for part in parts:
                end = start + len(part)
                second.children.append(Unit(second.id + "/al-" + part[0], "alinea", part[0], start, end, second, []))
                start = end + 1
            return [(t.status, t.target_id) for i, citation in enumerate(ctx.citations)
                    if citation.start >= second.children[-1].start for t, _ in resolve_citation(ctx, i)]

        lead = "a) Com as competências previstas nas alíneas a) a c) do número precedente;"
        tail = "b) Com as competências previstas nas alíneas d) e e) do mesmo preceito."
        expected = [(M.RESOLVED, article["id"] + "/n-1/al-" + letter) for letter in "de"]
        self.assertEqual(last(lead, tail), expected)
        for same in ("mesmo número", "mesmo  número", "MESMO\nNÚMERO"):
            with self.subTest(same=same):
                self.assertEqual(last(lead.replace("número precedente", "n.º 1"),
                                      f"b) Alínea c) do {same};", "c" + tail[1:]), expected)
        shared = "b) Na alínea d) e na alínea e) do n.º 3 do mesmo preceito."
        self.assertEqual(last(lead, shared), [(M.AMBIGUOUS, None)] * 2)
        self.assertEqual(last(lead, tail, intro="2 - Sem prejuízo do artigo 5.º:\n"), [(M.AMBIGUOUS, None)] * 2)
        for owner in ("n.º 2", "n.º 1 do artigo anterior", "n.os 1 e 2", "n.º 1 do mesmo preceito", "n.º 1 e seguintes"):
            with self.subTest(owner=owner):
                self.assertEqual(last(lead.replace("número precedente", owner), tail), [(M.AMBIGUOUS, None)] * 2)
        self.assertEqual(last(lead.replace("a) a c)", "x) a z)"), tail), [(M.AMBIGUOUS, None)] * 2)
        self.assertEqual(last(lead, "b) Alínea z) do mesmo preceito."), [(M.AMBIGUOUS, None)])

    def test_numeros_kept_in_force_by_another_provision(self):
        # DL 54/2024, art. 27.º, using the fixture's live n.º 2 and repealed n.º 3.
        conn = self.ws.db()
        self.addCleanup(conn.close)
        corpus = Corpus(conn)

        def targets(numbers, after):
            text = f"As referências feitas nos n.<sup>os </sup>{numbers} do artigo 2192.º, {after}."
            ctx = ArticleContext(corpus, dict(corpus.prov[f"{CC}#b1/art-1937"], text=text))
            return [(t.numero, t.status) for t, _ in resolve_citation(ctx, 0)]

        saved = "enquanto estes vigorarem por força do n.º 3 do artigo 3.º"
        self.assertEqual(targets("2 a 3", saved), [("2", M.RESOLVED), ("3", M.HISTORICAL)])
        self.assertEqual(targets("2 e 99", saved)[-1], ("99", M.TARGET_MISSING))
        self.assertEqual(targets("2 e 3", "enquanto vigorarem as tarifas reguladas")[-1], ("3", M.RESOLVED_REVOKED))

    def test_renumbering_left_a_relative_citation_on_a_repealed_numero(self):
        ref = self.ws.reference("b1/art-249/n-7", "número anterior")
        self.assertEqual((ref["status"], ref["target_id"]), (M.RESOLVED_REVOKED, f"{CPC}#b1/art-249/n-6"))

    def test_target_repealed_by_a_note_that_the_state_field_missed(self):
        # "Ao pagamento das prestações anuais é aplicável o disposto nos artigos 1505.º e 1506.º"
        conn = self.ws.db()
        rows = conn.execute("SELECT status, target_article FROM reference WHERE source_id = ? ORDER BY target_article", (f"{CC}#b1/art-1531/n-1",)).fetchall()
        issues = conn.execute("SELECT count(*) FROM extraction_issue WHERE code = 'status_note_conflict' AND provision_id IN (?, ?)", (f"{CC}#b1/art-1505", f"{CC}#b1/art-1506")).fetchone()[0]
        conn.close()
        self.assertEqual([tuple(row) for row in rows], [(M.RESOLVED_REVOKED, "1505"), (M.RESOLVED_REVOKED, "1506")])
        self.assertEqual(issues, 2)

    def test_shared_head_missing_under_both_readings(self):
        ref = self.ws.reference("b1/art-1102/n-1/al-c", "alínea e) do n.º 2")
        self.assertEqual((ref["status"], ref["method"], ref["confidence"], ref["target_article"]), (M.TARGET_MISSING, "shared_head", "high", "1097"))

    def test_shared_head_missing_there_and_found_in_the_citing_article(self):
        conn = self.ws.db()
        self.addCleanup(conn.close)
        corpus = Corpus(conn)

        def first(text):
            ctx = ArticleContext(corpus, dict(corpus.prov[f"{CT}#b1/art-285"], text=text))
            return resolve_citation(ctx, 0)[0][0]

        # Lei n.º 7/2007, art. 14.º, n.º 6: "devendo ser feitas as inscrições previstas no n.º 3 e
        # no n.º 1 do artigo 15.º". Here artigo 463.º has three números and artigo 285.º fourteen.
        ref = first("devendo ser feitas as inscrições previstas no n.º 6 e no n.º 1 do artigo 463.º")
        self.assertEqual((ref.status, ref.method), (M.AMBIGUOUS, "shared_head"))
        self.assertIn("the head may not be shared", ref.note)
        # In neither article: missing however the sentence is read.
        ref = first("devendo ser feitas as inscrições previstas no n.º 20 e no n.º 1 do artigo 463.º")
        self.assertEqual((ref.status, ref.confidence), (M.TARGET_MISSING, "high"))
        # In the article named: the head is shared.
        ref = first("devendo ser feitas as inscrições previstas no n.º 3 e no n.º 1 do artigo 463.º")
        self.assertEqual((ref.status, ref.target_id), (M.RESOLVED, f"{CT}#b1/art-463/n-3"))

    def _points_back_to(self, text):
        """Act meant by the last anaphor of a sentence, and whether that act is named in a wording in time."""
        from types import SimpleNamespace

        conn = self.ws.db()
        self.addCleanup(conn.close)
        ctx = ArticleContext(Corpus(conn), dict(Corpus(conn).prov[f"{CT}#b1/art-285"], text=text))
        citation = [c for c in ctx.citations if c.inst and c.inst.inst["class"] == "anaphor"][-1]
        act = ctx.previous_instrument(citation.inst.start, citation.inst.inst["kind"]).inst["text"]
        target = SimpleNamespace(status=M.TARGET_MISSING, instrument=None)
        return act, "wording in time" in _speaks_of_the_past(ctx, citation, None, target)

    def test_anaphor_means_the_act_amended_not_the_one_that_amended_it(self):
        for text, act in (
            # Portaria n.º 181-D/2015, annex, artigo 12.º
            ("reguladas pelo Decreto-Lei n.º 64/2006, de 21 de março, alterado pelo Decreto-Lei n.º 113/2014, de 16 de julho, a condição estabelecida pelas alíneas b) e c) do n.º 1 do artigo 9.º pode ser substituída pela aplicação dos n.os 2 e 3 do artigo 12.º do referido diploma.", "Decreto-Lei n.º 64/2006"),
            # Lei n.º 23-A/2015, annex, artigo 165.º: a list, with a plural head.
            ("Os depósitos cujo titular não tenha sido identificado nos termos do disposto no artigo 8.º da Lei n.º 25/2008, de 5 de junho, alterada pelo Decreto-Lei n.º 317/2009, de 30 de outubro, pela Lei n.º 46/2011, de 24 de junho, e pelos Decretos-Leis n.os 242/2012, de 7 de novembro, 18/2013, de 6 de fevereiro, e 157/2014, de 24 de outubro, através da apresentação dos elementos previstos no artigo 7.º da referida lei", "Lei n.º 25/2008"),
            # Lei n.º 35/2012, artigo 6.º
            ("a que se refere o n.º 3 do artigo 99.º da Lei n.º 5/2004, de 10 de fevereiro, alterada e republicada pela Lei n.º 51/2011, de 13 de setembro, e considerados excessivos pelo ICP-ANACOM, em conformidade com o disposto na alínea b) do n.º 1 do artigo 95.º e no artigo 97.º da mesma lei", "Lei n.º 5/2004"),
        ):
            found, pinned = self._points_back_to(text)
            self.assertTrue(found.startswith(act), found)
            self.assertFalse(pinned, text)

    def test_anaphor_that_still_means_the_act_named_last(self):
        for text, act in (
            # Lei n.º 73/2013, artigo 54.º: "lei" is not said of a decree-law.
            ("de acordo com os artigos 19.º e 51.º da Lei n.º 50/2012, de 31 de agosto, exceto se se tratar de empresas abrangidas pelos setores empresarial do Estado ou regional, por força do artigo 6.º do Decreto-Lei n.º 558/99, de 17 de dezembro, alterado pelo Decreto-Lei n.º 300/2007, de 23 de agosto, e pelas Leis n.os 64-A/2008, de 31 de dezembro, e 55-A/2010, de 31 de dezembro, proporcional à participação, direta ou indireta, do município no seu capital social, em caso de incumprimento das regras de equilíbrio de contas previstas no artigo 40.º daquela lei", "Decreto-Lei n.º 300/2007"),
            # Lei n.º 114/2017, artigo 280.º: the "regime" is not the whole law that approved it.
            ("cujo regime foi aprovado pelo artigo 228.º da Lei n.º 83-C/2013, de 31 de dezembro, na redação que lhe foi dada pela Lei n.º 33/2015, de 27 de abril, e pela Lei n.º 42/2016, de 28 de dezembro, com as seguintes alterações: [...] a que se referem os n.os 6 e 7 do artigo 3.º daquele regime", "Lei n.º 42/2016"),
            # Lei n.º 114/2017, artigo 234.º: the amendment is not said of the act named before it.
            ("nos termos do artigo 70.º do Código do IRC, relativo ao primeiro período de tributação que se inicie em ou após 1 de janeiro de 2018, um quarto dos resultados internos que tenham sido eliminados ao abrigo do anterior regime de tributação pelo lucro consolidado, em vigor até à alteração promovida pela Lei n.º 30-G/2000, de 29 de dezembro, na sua redação atual, [...] nos termos do regime transitório previsto na alínea a) do n.º 2 do artigo 7.º da referida lei", "Lei n.º 30-G/2000"),
            # Not from a statute: two acts side by side, neither amending the other.
            ("nos termos da Lei n.º 50/2012, de 31 de agosto, e da Lei n.º 73/2013, de 3 de setembro, e do artigo 5.º da referida lei", "Lei n.º 73/2013"),
        ):
            found, _ = self._points_back_to(text)
            self.assertTrue(found.startswith(act), found)

    def test_anaphor_of_an_act_named_in_a_wording_in_time(self):
        # Decreto-Lei n.º 158/2006, artigo 1.º, n.º 4. "Alterada pela" only says which act is meant.
        before, after = "ao abrigo do regime constante dos artigos 30.º a 37.º da Lei n.º 6/2006, de 27 de fevereiro, ", " pela Lei n.º 31/2012, de 14 de agosto, aplicáveis após o decurso do período de cinco anos referido na alínea b) do n.º 7 e no n.º 9 do artigo 36.º e nos n.os 1, 2, 4 e 6 do artigo 35.º da referida Lei"
        for clause, expected in (("na redação que lhe foi conferida", True), ("alterada", False)):
            found, pinned = self._points_back_to(before + clause + after)
            self.assertTrue(found.startswith("Lei n.º 6/2006"), found)
            self.assertEqual(pinned, expected, clause)

    def test_nothing_is_broken_merely_for_not_being_ingested(self):
        conn = self.ws.db()
        instruments = {row[0] for row in conn.execute("SELECT id FROM instrument")}
        for ref in conn.execute("SELECT * FROM reference WHERE status IN (?, ?, ?)", (M.TARGET_MISSING, M.RESOLVED_REVOKED, M.RESOLVED_SUSPENDED)):
            self.assertIn(ref["target_instrument"], instruments, ref["quote"])
        # Acts outside the corpus: identified, and left alone.
        outside = {
            (row["source_id"].split("#")[1], row["quote"]): (row["status"], row["target_id"])
            for row in conn.execute("SELECT * FROM reference WHERE status IN (?, ?, ?)", (M.NOT_INGESTED, M.EXTERNAL_NAMED, M.EU))
        }
        conn.close()
        self.assertEqual(outside[("b1/art-1775/n-1/al-a", "artigos 272.º-A a 272.º-C do Decreto-Lei n.º 324/2007, de 28 de Setembro")], (M.NOT_INGESTED, None))
        self.assertEqual(outside[("b1/art-730", "n.os 1 e 2 do artigo 48.º da Lei da Arbitragem Voluntária")], (M.EXTERNAL_NAMED, None))
        self.assertEqual(outside[("b1/art-334", "artigos 481.º e seguintes do Código das Sociedades Comerciais")], (M.EXTERNAL_NAMED, None))

    def test_quotes_are_exact_and_uids_stable(self):
        conn = self.ws.db()
        rows = conn.execute("SELECT r.*, a.text AS article_text FROM reference r JOIN provision a ON a.id = r.source_article_id WHERE r.status != ?", (M.PARSER_ERROR,)).fetchall()
        conn.close()
        self.assertGreater(len(rows), 50)
        for row in rows:
            self.assertEqual(row["article_text"][row["start"] : row["end"]], row["quote"])
        self.assertEqual(len({row["uid"] for row in rows}), len(rows))
        # The same citation has the same uid in the full corpus (see reports/).
        self.assertEqual(self.ws.reference("b1/art-463/n-3", "alínea e) do número anterior")["uid"], "9ed284142f")
        self.assertEqual(reference_uid("x#b1/art-1", 3, 9, 0, ("x", 1, "2", None, None, None)), reference_uid("x#b1/art-1", 3, 9, 0, ("x", 1, "2", None, None, None)))

    def test_run_is_deterministic(self):
        conn = self.ws.db()
        before = conn.execute("SELECT uid, status, target_id FROM reference ORDER BY uid").fetchall()
        conn.close()
        extract_and_resolve(log=quiet)
        conn = self.ws.db()
        after = conn.execute("SELECT uid, status, target_id FROM reference ORDER BY uid").fetchall()
        conn.close()
        self.assertEqual([tuple(row) for row in before], [tuple(row) for row in after])

    # ---- graph -----------------------------------------------------------------------
    def test_incoming_and_outgoing(self):
        conn = self.ws.db()
        incoming = {row["source_id"].split("#")[1] for row in graph.incoming(conn, f"{CC}#b1/art-2192")}
        outgoing = {row["target_id"] for row in graph.outgoing(conn, f"{CC}#b1/art-2195")}
        conn.close()
        self.assertLessEqual({"b1/art-1937/al-d", "b1/art-2195/al-b"}, incoming)
        self.assertIn(f"{CC}#b1/art-2194", outgoing)

    def test_strongly_connected_components(self):
        edges = {"a": {"b"}, "b": {"c"}, "c": {"a"}, "d": {"a"}, "e": {"f"}, "f": {"e"}}
        components = sorted(sorted(component) for component in graph.strongly_connected(edges))
        self.assertEqual(components, [["a", "b", "c"], ["e", "f"]])

    # ---- classification --------------------------------------------------------------
    def _classes(self) -> dict:
        conn = self.ws.db()
        out = {row["id"]: row["classification"] for row in conn.execute("SELECT id, classification FROM finding WHERE rank IS NOT NULL")}
        conn.close()
        return out

    def _pretend_lean_passed(self) -> None:
        manifest = (paths.LEAN_DIR.parent / "manifest.json").read_bytes()
        paths.BUILD_DIR.mkdir(exist_ok=True)
        (paths.BUILD_DIR / "lean_check.json").write_text(json.dumps({"ok": True, "manifest_sha256": hashlib.sha256(manifest).hexdigest()}))

    def _review(self, verdict: str) -> None:
        path = paths.DATASETS_DIR / "reviews" / f"{AS_OF}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"finding": "F-9ed284142f", "verdict": verdict, "note": "test", "reviewer": "test", "date": AS_OF,
                 "checked_against": ["https://diariodarepublica.pt/dr/detalhe/lei/7-2009-602073"], "citing_words_found_in_an_act": True}  # fmt: skip
        path.write_text(json.dumps({"snapshot": AS_OF, "reviews": {"9ed284142f": entry}}))

    def test_a_defect_is_verified_only_with_proof_and_review(self):
        for name in ("lean_check.json",):
            (paths.BUILD_DIR / name).unlink(missing_ok=True)
        shutil.rmtree(paths.DATASETS_DIR / "reviews", ignore_errors=True)

        analyze(log=quiet)  # neither proof nor review
        self.assertEqual(set(self._classes().values()), {M.POTENTIAL_DEFECT})

        self._review("confirmed")
        analyze(log=quiet)  # review, but the Lean build has not been checked
        self.assertEqual(self._classes()["F-9ed284142f"], M.POTENTIAL_DEFECT)

        self._pretend_lean_passed()
        analyze(log=quiet)  # both
        classes = self._classes()
        self.assertEqual(classes["F-9ed284142f"], M.VERIFIED_DEFECT)
        self.assertEqual(classes["F-77c758b3d2"], M.POTENTIAL_DEFECT)  # proved, not reviewed

        (paths.LEAN_DIR.parent / "manifest.json").write_text((paths.LEAN_DIR.parent / "manifest.json").read_text(encoding="utf-8") + "\n", encoding="utf-8")
        analyze(log=quiet)  # the proofs that were checked are not the ones on disk
        self.assertEqual(self._classes()["F-9ed284142f"], M.POTENTIAL_DEFECT)
        generate(log=quiet)

        self._pretend_lean_passed()
        self._review("rejected")
        analyze(log=quiet)
        self.assertEqual(self._classes()["F-9ed284142f"], M.REJECTED)

    # ---- files -----------------------------------------------------------------------
    def test_export_import_round_trip_and_tamper_detection(self):
        out = self.ws.root / "roundtrip"
        export_snapshot(AS_OF, out_dir=out, log=quiet)
        for name in ("provision.jsonl.gz", "instrument.jsonl.gz", "amendment.jsonl.gz"):
            self.assertEqual(gzip.decompress((out / name).read_bytes()), gzip.decompress((FIXTURE / name).read_bytes()), name)
        self.assertEqual(json.loads((out / "MANIFEST.json").read_text(encoding="utf-8")), json.loads((FIXTURE / "MANIFEST.json").read_text(encoding="utf-8")))

        rows = [json.loads(line) for line in gzip.open(out / "provision.jsonl.gz", "rt", encoding="utf-8")]
        for row in rows:
            self.assertEqual(schema.errors(row, schema.load("provision")), [])
        self.assertTrue(any("text" not in row for row in rows))  # derived units carry offsets, not text

        victim = next(row for row in rows if row["kind"] == "artigo")
        victim["text"] = victim["text"].replace("a", "e", 1)
        data = gzip.compress("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows).encode(), mtime=0)
        (out / "provision.jsonl.gz").write_bytes(data)
        with self.assertRaises(SystemExit) as raised:
            import_snapshot(AS_OF, in_dir=out, db_path=self.ws.root / "other.sqlite", log=quiet)
        self.assertIn("does not match the hash", str(raised.exception))

    def test_download_snapshot_caches_and_verifies(self):
        served = self.ws.root / "served"
        export_snapshot(AS_OF, out_dir=served, log=quiet)

        requests: list[str] = []

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(served), **kwargs)

            def do_GET(self):
                requests.append(self.path)
                super().do_GET()

            def log_message(self, format, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)
        base_url = f"http://127.0.0.1:{server.server_address[1]}"

        dest = self.ws.root / "downloaded"
        download_snapshot(base_url, dest, as_of=AS_OF, log=quiet)
        self.assertIn("/MANIFEST.json", requests)
        self.assertIn("/provision.jsonl.gz", requests)
        import_snapshot(AS_OF, in_dir=dest, db_path=self.ws.root / "downloaded.sqlite", log=quiet)

        # Second download keeps verified files in place and only re-reads MANIFEST.json.
        requests.clear()
        download_snapshot(base_url, dest, as_of=AS_OF, log=quiet)
        self.assertEqual(requests, ["/MANIFEST.json"])

        # Wrong snapshot date and unsupported scheme are rejected.
        with self.assertRaises(SystemExit) as raised:
            download_snapshot(base_url, self.ws.root / "wrong-date", as_of="2099-01-01", log=quiet)
        self.assertIn("2099-01-01", str(raised.exception))
        with self.assertRaises(SystemExit) as raised:
            download_snapshot(f"file://{served}", self.ws.root / "bad-scheme", log=quiet)
        self.assertIn("unsupported URL scheme", str(raised.exception))

        # Corrupt table file is rejected and leaves no partial file behind.
        manifest_path = served / "MANIFEST.json"
        original_manifest = manifest_path.read_bytes()
        original_prov = (served / "provision.jsonl.gz").read_bytes()
        (served / "provision.jsonl.gz").write_bytes(gzip.compress(b"{}\n", mtime=0))
        bad_dest = self.ws.root / "corrupt"
        with self.assertRaises(SystemExit) as raised:
            download_snapshot(base_url, bad_dest, as_of=AS_OF, log=quiet)
        self.assertIn("does not match the hash", str(raised.exception))
        self.assertFalse((bad_dest / ".provision.jsonl.gz.part").exists())
        (served / "provision.jsonl.gz").write_bytes(original_prov)

        # Unexpected filenames in MANIFEST.json (e.g. path traversal) are rejected.
        bad_manifest = json.loads(original_manifest)
        bad_manifest["files"]["../escape.jsonl.gz"] = {"rows": 0, "sha256_of_content": "0" * 64, "bytes_of_content": 0}
        manifest_path.write_text(json.dumps(bad_manifest), encoding="utf-8")
        with self.assertRaises(SystemExit) as raised:
            download_snapshot(base_url, self.ws.root / "traversal", as_of=AS_OF, log=quiet)
        self.assertIn("unexpected file", str(raised.exception))
        manifest_path.write_bytes(original_manifest)

    def test_report_is_built_and_valid(self):
        self._review("confirmed")
        self._pretend_lean_passed()
        analyze(log=quiet)
        out = build_reports(log=quiet)
        report = json.loads((out / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(schema.errors(report, schema.load("report")), [])
        self.assertEqual(report["counts"]["instruments"], 3)
        self.assertEqual(report["counts"]["references"], sum(report["counts"]["by_status"].values()))
        top = report["defects"][0]
        self.assertEqual((top["rank"], top["id"], top["classification"]), (1, "F-9ed284142f", M.VERIFIED_DEFECT))
        self.assertIn("⟦alínea e) do número anterior⟧", top["context"])
        self.assertIn("F-9ed284142f", (out / "report.md").read_text(encoding="utf-8"))
        findings = [json.loads(line) for line in gzip.open(out / "findings.jsonl.gz", "rt", encoding="utf-8")]
        self.assertEqual([e for row in findings for e in schema.errors(row, schema.load("finding"))], [])


class Names(unittest.TestCase):
    def test_an_explicit_series_selects_only_that_portaria(self):
        from types import SimpleNamespace

        # Portaria n.º 108/2025/1, artigo 2.º. Add a namesake in the other series.
        first = {"numero": "328/2024/1", "ano": 2024}
        second = {"numero": "328/2024/2", "ano": 2024}
        key = ("port", "328")
        corpus = SimpleNamespace(by_number={key: [first, second]}, catalog={})

        def resolve(number):
            text = f"n.º 3 do artigo 3.º da Portaria n.º {number}, de 18 de dezembro"
            (citation,) = build_citations(text, tokenize(text))
            self.assertEqual(text[citation.start : citation.end], text)
            return _instrument_by_number(corpus, citation.inst.inst)

        self.assertEqual(resolve("328/2024/1"), first)
        self.assertEqual(resolve("328/2024/2"), second)
        with self.assertRaises(_Stop) as caught:
            resolve("328/2024")
        self.assertEqual(caught.exception.status, M.AMBIGUOUS)
        corpus.by_number[key] = [first]
        self.assertEqual(resolve("328/2024"), first)
        with self.assertRaises(_Stop) as caught:
            resolve("328/2024/2")
        self.assertEqual(caught.exception.status, M.NOT_INGESTED)

    def test_catalog_hint_must_match_the_region(self):
        from types import SimpleNamespace

        # Decreto Legislativo Regional n.º 1-A/2020/M, artigo 13.º, n.º 3, cites Madeira.
        text = "artigo 57.º do Decreto Legislativo Regional n.º 4/2007/M, de 11 de janeiro"
        (citation,) = build_citations(text, tokenize(text))
        azores = {"numero": "4/2007/A", "ano": 2007, "tipo": "decreto-legislativo-regional", "key": "2007-1039350185"}
        key = ("declegreg", "4")
        corpus = SimpleNamespace(by_number={key: [azores]}, catalog={key: [azores]})
        with self.assertRaises(_Stop) as caught:
            _instrument_by_number(corpus, citation.inst.inst)
        self.assertEqual(caught.exception.status, M.NOT_INGESTED)
        self.assertNotIn(azores["key"], caught.exception.note)

    def test_name_under_which_an_act_approves_its_code(self):
        # Sumário of Decreto-Lei n.º 433/99; DRE lists it as "Código de Procedimento e Processo Tributário - CPPT".
        self.assertEqual(_approved_names("Aprova o Código de Procedimento e de Processo Tributário"), ["Código de Procedimento e de Processo Tributário"])
        # Lei n.º 15/2001, artigo 1.º
        self.assertEqual(
            _approved_names("1 - É aprovado o Regime Geral das Infracções Tributárias anexo à presente lei e que dela faz parte integrante."),
            ["Regime Geral das Infracções Tributárias"],
        )
        # Sumário of Decreto-Lei n.º 287/2003: two codes approved, a third only amended.
        self.assertEqual(
            _approved_names(
                "No uso da autorização legislativa concedida pela Lei n.º 26/2003, de 30 de Julho, aprova o Código do Imposto Municipal sobre Imóveis e o "
                "Código do Imposto Municipal sobre as Transmissões Onerosas de Imóveis, altera o Código do Imposto do Selo, altera o Estatuto dos Benefícios Fiscais"
            ),
            ["Código do Imposto Municipal sobre Imóveis", "Código do Imposto Municipal sobre as Transmissões Onerosas de Imóveis"],
        )

    def test_an_act_that_speaks_of_another_acts_code_names_nothing(self):
        self.assertEqual(_approved_names("Altera o Decreto-Lei n.º 433/99, de 26 de outubro, que aprova o Código de Procedimento e de Processo Tributário"), [])
        self.assertEqual(_approved_names("É aprovado o Estatuto, anexo ao presente diploma"), [])

    def test_names_are_compared_across_the_spelling_agreement(self):
        self.assertEqual(_name_key("Regime Geral das Infracções Tributárias"), _name_key("Regime Geral das Infrações Tributárias"))
        self.assertNotEqual(_name_key("Código de Processo Civil"), _name_key("Código de Processo Penal"))

    def test_clauses_that_amend_or_repeal_what_they_cite(self):
        # Decreto Legislativo Regional n.º 37/2008/A, artigo 82.º; Decreto-Lei n.º 185/93, artigo 2.º
        self.assertTrue(_OPERATIVE.search("1 - São revogados o n.º 5 do artigo 4.º, os artigos 14.º a 18.º-A, 32.º, 33.º e 33.º-A do Decreto Legislativo Regional n.º 5/2003/A, de 11 de Março."))
        self.assertTrue(_OPERATIVE.search("Os artigos 162.º, 163.º, 164.º, 166.º, 167.º, 169.º, 170.º, 172.º e 173.º do Decreto-Lei n.º 314/78, de 27 de Outubro, passam a ter a seguinte redacção:"))
        self.assertTrue(_AMENDING_HEADING.search("Norma revogatória"))
        self.assertTrue(_AMENDING_HEADING.search("Alteração ao Decreto-Lei n.º 12/2004, de 9 de Janeiro"))
        # Decreto-Lei n.º 92/2017, artigo 12.º, n.º 3; Lei n.º 35/2012, artigo 6.º: ordinary references.
        self.assertFalse(_OPERATIVE.search("é aplicável o disposto no n.º 5 do artigo 106.º da Lei das Comunicações Eletrónicas, aprovada pela Lei n.º 5/2004, de 10 de fevereiro."))
        self.assertFalse(_OPERATIVE.search("a que se refere o n.º 3 do artigo 99.º da Lei n.º 5/2004, de 10 de fevereiro, alterada e republicada pela Lei n.º 51/2011, de 13 de setembro"))
        self.assertFalse(_AMENDING_HEADING.search("Custos líquidos do serviço universal"))


class NotTodaysText(unittest.TestCase):
    """Sentences that cite on purpose what is repealed or renumbered."""

    def test_citation_of_a_wording_in_time(self):
        # Decreto-Lei n.º 158/2006, artigo 19.º-A; Lei n.º 82/2023, artigo 236.º; Lei n.º 31/2012, artigo 11.º
        for after in (
            ", na redação que lhe foi conferida pela Lei n.º 31/2012, de 14 de agosto",
            ", na redação anterior à introduzida pela presente lei",
            ", na sua redação originária, e da respetiva legislação complementar",
            " na redacção vigente até àquela data.",
        ):
            self.assertTrue(_PINNED_WORDING.match(after), after)
        # Decreto-Lei n.º 84/2019, artigo 207.º: today's text.
        self.assertFalse(_PINNED_WORDING.match(", na sua redação atual;"))
        self.assertTrue(_CALLED_REPEALED.search("nos termos do já revogado "))

    def test_clause_on_how_references_are_read(self):
        # Decreto-Lei n.º 87/2024, artigo 12.º
        before, after = "Todas as referências e remissões feitas em diplomas legais ou regulamentares para o ", " consideram-se feitas para o n.º 14 do artigo 246.º do mesmo diploma."
        self.assertTrue(_REFERENCES_TO.search(before) and _READ_AS.search(after))
        # Lei n.º 52/2008, artigo 184.º: the provisions cited are those that contain the references.
        self.assertFalse(_REFERENCES_TO.search("As referências à lei de processo constantes no "))

    def test_clause_on_how_a_reference_made_in_what_it_cites_is_read(self):
        from ptlaw.analysis.pipeline import _MADE_TO, _REFERENCES_IN

        for before, after in (
            # Decreto-Lei n.º 141/2015, artigo 6.º, n.º 1
            ("1 - No processo de fusão do IICT, I.P., a referência efetuada no ", ", aprovada pela Lei n.º 35/2014, de 20 de junho, alterada pela Lei n.º 82-B/2014, de 31 de dezembro, considera-se feita ao reitor da UL"),
            # Decreto Legislativo Regional n.º 29/2016/M, artigo 3.º (artigo 24.º-A of Decreto Legislativo Regional n.º 34/2012/M)
            ("1 - As referências ao Instituto da Segurança Social, IP, constantes nos ", " do Decreto-Lei n.º 64/2007, de 14 de março, com as alterações introduzidas pelos Decretos-Leis n.os99/2011, de 28 de setembro, e 33/2014, de 4 de março, no que à segurança social respeita, consideram-se reportadas, na Região Autónoma da Madeira, ao ISSM, IP-RAM."),
        ):
            self.assertTrue(_REFERENCES_IN.search(before) and _MADE_TO.search(after), before)
        # Lei n.º 52/2008, artigo 184.º, n.º 2: after the verb is where the references go.
        self.assertFalse(_REFERENCES_IN.search("As referências à aprovação de decreto-lei no n.º 1 do artigo 20.º consideram-se feitas ao decreto-lei referido no "))

    def test_reference_made_in_a_repealed_provision(self):
        """A clause on how a reference made in what it cites is read has nothing to read once that is repealed."""
        from ptlaw.db import SCHEMA

        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript(SCHEMA)
        # Lei n.º 52/2008, artigo 184.º, n.º 2, as published; Lei n.º 62/2013, artigo 187.º, alínea a), repealed its artigos 1.º to 159.º.
        clause = (
            "As referências à aprovação de decreto-lei no n.º 1 do artigo 20.º, no artigo 22.º, no n.º 3 do artigo 29.º, nos n.os 1 e 7 do artigo 30.º, "
            "no n.º 1 do artigo 74.º, no n.º 1 do artigo 78.º, no n.º 4 do artigo 82.º, no n.º 3 do artigo 83.º, no n.º 3 do artigo 91.º, no n.º 1 do artigo 110.º, "
            "no n.º 3 do artigo 136.º e no artigo 148.º consideram-se feitas ao decreto-lei referido no número anterior."
        )
        # Decreto Legislativo Regional n.º 21/2010/M, artigo 3.º, n.º 5, as republished by Decreto Legislativo Regional n.º 21/2018/M;
        # Decreto-Lei n.º 45/2019, artigo 41.º, alínea b), repealed that número.
        regional = (
            "A referência feita ao Comandante Operacional Distrital no n.º 3 do artigo 40.º do Decreto-Lei n.º 241/2007, de 21 de junho, alterado pela Lei n.º 48/2009, "
            "de 4 de agosto, pelo Decreto-Lei n.º 249/2012, de 21 de novembro, e pela Lei n.º 38/2017, de 2 de junho, considera-se reportada na Região Autónoma da Madeira "
            "ao Presidente do Conselho Diretivo do Serviço Regional de Proteção Civil, IP-RAM."
        )
        # Decreto Legislativo Regional n.º 2/2005/A, artigo 9.º: the alíneas say what the references are to. Read as uncertain, and it stays a candidate.
        entities = "As referências às entidades a que aludem as alíneas a) e b) do n.º 3 do artigo 16.º da Lei n.º 2/2004, de 15 de Janeiro, reportam-se aos departamentos regionais e ao Conselho do Governo Regional."
        ord_ = 0

        def add(inst: str, tipo: str, numero: str, articles: dict[str, str]) -> None:
            nonlocal ord_
            acronimo, year = inst.split("/")[1], inst.split("/")[3]
            conn.execute(
                "INSERT INTO instrument (id, slug, name, tipo_diploma, acronimo, numero, ano, publication_date, dre_tipo, dre_key, source_url, original_url, as_of, principal_body, bodies)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, '2000-01-01', ?, ?, '', ?, '2026-12-10', 0, '[]')",
                (inst, inst, f"{tipo} n.º {numero}", tipo, acronimo, numero, int(year), acronimo, inst, f"https://dre.example/{inst}"),
            )
            for designation, status in articles.items():
                ord_ += 1
                art = f"{inst}#b0/art-{designation}"
                conn.execute(
                    "INSERT INTO provision (id, instrument_id, article_id, kind, body, label, designation, text, ord, level, status, version_date, provenance, content_hash)"
                    " VALUES (?, ?, ?, 'artigo', 0, ?, ?, 'Texto.', ?, 3, ?, '2000-01-01', 'dre:fragment', '')",
                    (art, inst, art, f"Artigo {designation}.º", designation, ord_, status),
                )
                if status == "revoked":
                    conn.execute("INSERT INTO amendment (provision_id, seq, action, amending_url, raw) VALUES (?, 0, 'revogado', 'https://dre.example/repealer', '')", (art,))

        cited = ("20", "22", "29", "30", "74", "78", "82", "83", "91", "110", "136", "148")
        add("pt/lei/52/2008", "Lei", "52/2008", {**{number: "revoked" for number in cited}, "184": "in_force"})
        add("pt/dec-lei/241/2007", "Decreto-Lei", "241/2007", {"40": "revoked"})
        add("pt/lei/2/2004", "Lei", "2/2004", {"16": "revoked"})
        add("pt/declegreg/21/2010/m", "Decreto Legislativo Regional", "21/2010/M", {"3": "in_force"})
        corpus = Corpus(conn)

        def statuses(citing: str, text: str) -> list[tuple[str, str]]:
            ctx = ArticleContext(corpus, dict(corpus.prov[citing], text=text))
            refs = [ref for i in range(len(ctx.citations)) for ref, _ in resolve_citation(ctx, i)]
            return [(ref.target_id.split("/art-")[1], ref.status) for ref in refs if ref.target_id and not ref.target_id.startswith(citing)]

        made_in = statuses("pt/lei/52/2008#b0/art-184", clause)
        self.assertEqual([number for number, _ in made_in], ["20", "22", "29", "30", "30", "74", "78", "82", "83", "91", "110", "136", "148"])
        self.assertEqual({status for _, status in made_in}, {M.HISTORICAL})
        self.assertEqual(statuses("pt/declegreg/21/2010/m#b0/art-3", regional), [("40", M.HISTORICAL)])
        self.assertEqual(statuses("pt/declegreg/21/2010/m#b0/art-3", entities), [("16", M.RESOLVED_REVOKED)] * 2)

    def test_act_that_redirects_references_to_what_it_repeals(self):
        for clause in (
            "Quando disposições legais ou contratuais remeterem para preceitos legais revogados pelo presente decreto-lei, entende-se que a remissão vale para as correspondentes disposições do RJACSR, salvo se a interpretação daquelas impuser solução diferente.",
            "remeterem para preceitos revogados por este decreto-lei, entende-se que a remissão vale para as correspondentes disposições do Código dos Valores Mobiliários",
            "3 - Todas as referências aos diplomas ora revogados entendem-se feitas para as correspondentes normas da presente lei.",  # Lei n.º 35/2014, artigo 42.º
            "As remissões legais e regulamentares para os diplomas identificados no artigo seguinte consideram-se feitas para o presente decreto-lei",  # Decreto-Lei n.º 102-D/2020, artigo 16.º
            "As referências feitas para os decretos-leis que agora se revogam consideram-se efectuadas para o presente decreto-lei.",  # Decreto-Lei n.º 194/2006, artigo 46.º
            "As remissões para as portarias revogadas devem entender-se como sendo feitas para a presente portaria.",  # Portaria n.º 79/2022, artigo 27.º
        ):
            self.assertTrue(_REDIRECTS.search(clause), clause)
        for clause in (
            # Decreto Legislativo Regional n.º 29/2010/A, artigo 207.º: the references this act makes.
            "As remissões do presente diploma para disposições legais e para actos legislativos supervenientemente revogados consideram-se feitas para as correspondentes disposições em vigor.",
            # Lei n.º 147/2015, artigo 33.º: European law.
            "As remissões constantes de disposições legais, regulamentares ou administrativas para as Diretivas revogadas pela Diretiva 2009/138/CE consideram-se feitas para as correspondentes normas desta Diretiva.",
            # Decreto-Lei n.º 1/2015, artigo 2.º: a body that changed its name.
            "As referências ao ISP em diplomas legais ou regulamentares, atos administrativos, documentos contratuais ou de outra natureza, consideram-se correspondentemente feitas para a ASF.",
        ):
            self.assertFalse(_REDIRECTS.search(clause), clause)

    def test_act_that_names_by_number_the_act_whose_references_it_redirects(self):
        def redirected(text: str) -> list[str]:
            return [f"{info['type']} {info['number']}/{info['year']}" for info in _redirected_by_number(text)]

        for clause, acts in (
            ("referências realizadas à Lei n.º 53/2006, de 7 de dezembro, e à «mobilidade especial», consideram-se feitas, respetivamente, para a presente lei e à «requalificação».", ["lei 53/2006"]),  # Lei n.º 80/2013, artigo 48.º
            ("remissões para a Lei n.º 5/2004, de 10 de fevereiro, consideram-se feitas para as correspondentes disposições da Lei das Comunicações Eletrónicas aprovada em anexo à presente lei.", ["lei 5/2004"]),  # Lei n.º 16/2022, artigo 8.º
            ("remissões constantes de disposições legais, regulamentares ou administrativas para o Decreto-Lei n.º 94-B/98, de 17 de abril, consideram-se feitas para as correspondentes normas do RJASR.", ["dec-lei 94-b/1998"]),  # Lei n.º 147/2015, artigo 33.º
            ("remissões feitas para o Decreto-Lei n.º 3/2008, de 7 de janeiro, alterado pela Lei n.º 21/2008, de 12 de maio, consideram-se feitas para o presente decreto-lei.", ["dec-lei 3/2008"]),  # Decreto-Lei n.º 54/2018, artigo 38.º: Lei n.º 21/2008 only amended it
            ("remissões legais ou regulamentares efetuadas para a Portaria n.º 149-A/2014, de 24 de julho, e para a Portaria n.º 34/2017, de 18 de janeiro, alterada pela Portaria n.º 95/2019, de 29 de março, designadamente no âmbito da legislação dos financiamentos comunitários, consideram-se efetuadas para o regime estabelecido na presente portaria.", ["port 149-a/2014", "port 34/2017"]),  # Portaria n.º 207/2020, artigo 22.º
            ("referências legais ao Decreto-Lei n.º 460/77, de 7 de novembro, na sua redação atual, devem considerar-se feitas à lei-quadro aprovada em anexo à presente lei, com as necessárias adaptações.", ["dec-lei 460/1977"]),  # Lei n.º 36/2021, artigo 18.º
            ("referências ou remissões feitas ao Decreto-Lei n.º 30/2006, de 15 de fevereiro, na sua redação atual e ao Decreto-Lei n.º 140/2006, de 26 de julho, na sua redação atual, consideram-se efetuadas para o presente decreto-lei.", ["dec-lei 30/2006", "dec-lei 140/2006"]),  # Decreto-Lei n.º 62/2020, artigo 159.º
            ("remissões constantes de disposições legais, regulamentares ou administrativas para o Decreto-Lei n.º 12/2006, de 20 de janeiro, consideram-se feitas para as correspondentes normas do RJFP.", ["dec-lei 12/2006"]),  # Lei n.º 27/2020, artigo 9.º
            ("remissões para o Decreto-Lei n.º 121/2002, de 3 de maio, na sua redação atual, devem entender-se como feitas para o Regulamento e para o presente decreto-lei.", ["dec-lei 121/2002"]),  # Decreto-Lei n.º 140/2017, artigo 20.º
            ("remissões feitas para o Decreto-Lei n.º 228/2012, de 25 de outubro, na sua redação atual, consideram-se feitas para o presente decreto-lei.", ["dec-lei 228/2012"]),  # Decreto-Lei n.º 36/2023, artigo 7.º
        ):
            self.assertEqual(redirected(clause), acts, clause)
        for clause in (
            # References made in the old act, about a body or a term of it.
            "referências feitas ao ICP - Autoridade Nacional de Comunicações (ICP-ANACOM) na Lei n.º 55/2012, de 6 de setembro, consideram-se feitas à Autoridade Nacional de Comunicações ou ANACOM.",  # Lei n.º 74/2020, artigo 8.º
            "referências a «zonas críticas», constantes do Decreto-Lei n.º 124/2006, de 28 de junho, na sua redação atual, consideram-se realizadas para as APPS definidas no presente decreto-lei.",  # Decreto-Lei n.º 82/2021, artigo 79.º
            "referências feitas pela Lei n.º 3/2004, de 15 de janeiro, aos ministérios e aos membros do Governo, reportam-se aos departamentos governamentais da administração regional autónoma da Madeira.",  # Decreto Legislativo Regional n.º 17/2007/M, artigo 30.º
            # To particular articles.
            "referências feitas nos n.os 4 a 8 do artigo 5.º do Decreto-Lei n.º 10-A/2020, de 13 de março, enquanto estes vigorarem por força do n.º 3 do artigo 3.º do Decreto-Lei n.º 15/2024, de 17 de janeiro, consideram-se feitas às unidades locais de saúde.",  # Decreto-Lei n.º 54/2024, artigo 27.º
            # Named only as the act amended, or reached through a description of it.
            "referências e remissões feitas nos diplomas regulamentares referidos no número anterior, bem como em quaisquer diplomas legais, a disposições do Decreto-Lei n.º 12/2004, de 9 de Janeiro, alterado pelo Decreto-Lei n.º 18/2008, de 29 de Janeiro, e do Decreto-Lei n.º 211/2004, de 20 de Agosto, consideram-se reportadas às disposições equivalentes dos mesmos diplomas com as redacções conferidas pelo presente decreto-lei.",  # Decreto-Lei n.º 69/2011, artigo 10.º
            "referências feitas, em qualquer diploma em vigor, ao regime jurídico que regula o acesso à atividade das instituições de pagamento, aprovado pelo Decreto-Lei n.º 317/2009, de 30 de outubro, consideram-se feitas às normas correspondentes do Regime Geral.",  # Decreto-Lei n.º 91/2018, artigo 2.º: the act is named through its regime, and the rule does not follow that
            # Some references only.
            "referências ao Decreto-Lei n.º 550/99, de 15 de Dezembro, constantes das normas que se mantêm em vigor na Portaria n.º 1165/2000, de 9 de Dezembro, consideram-se feitas para as correspondentes disposições da presente lei.",  # Lei n.º 11/2011, artigo 37.º
            # Written after Lei n.º 59/2019, artigo 67.º, n.º 3, as docs/limitations.md describes it (the act is not in the corpus): only data processed to prevent, investigate or punish crime.
            "remissões para a Lei n.º 67/98, de 26 de outubro, consideram-se feitas para a presente lei quando respeitem a dados tratados para efeitos de prevenção, investigação ou repressão de infrações penais.",
            # A subject, not the act.
            "referências feitas na legislação em vigor à equivalência de graus académicos, nos termos previstos no Decreto-Lei n.º 283/83, de 21 de junho, alterado pelo Decreto-Lei n.º 341/2007, de 12 de outubro, consideram-se feitas para o reconhecimento específico previsto no presente decreto-lei.",  # Decreto-Lei n.º 66/2018, artigo 27.º
            # An act that only amends: the old act goes on.
            "referências legais ao Decreto-Lei n.º 555/99, de 16 de dezembro, nomeadamente no que respeita ao procedimento de comunicação prévia, consideram-se feitas às correspondentes disposições legais decorrentes das alterações introduzidas pelo presente decreto-lei.",  # Decreto-Lei n.º 136/2014, artigo 7.º
            "referências ao Decreto-Lei n.º 555/99, de 16 de dezembro, consideram-se feitas às correspondentes disposições legais decorrentes das alterações introduzidas pelo presente decreto-lei.",
        ):
            self.assertEqual(redirected(clause), [], clause)

    def test_clause_that_repeals_acts_as_a_whole(self):
        from ptlaw.analysis.pipeline import _whole_act_repeals

        def repealed(text: str) -> list[tuple[str, list[str]]]:
            return [(f"{info['type']} {info['number']}/{info['year']}", sorted(kept)) for info, kept, _ in _whole_act_repeals(text)]

        for clause, acts in (
            # Decreto-Lei n.º 171/2015, artigo 38.º: it keeps two articles of the first act.
            ("São revogados:\na) O Decreto-Lei n.º 381/98, de 27 de novembro, alterado pelos Decretos-Leis n.os 20/2007, de 23 de janeiro, e 288/2009, de 8 de outubro, com exceção do artigo 33.º e do artigo 38.º, que se mantêm em vigor até à entrada em vigor do despacho e da portaria previstos, respetivamente, no n.º 2 do artigo 23.º e no n.º 1 do artigo 35.º do presente decreto-lei;\nb) O Decreto-Lei n.º 62/99, de 29 de março, alterado pelo Decreto-Lei n.º 288/2009, de 8 de outubro;\nc) O Decreto-Lei n.º 323-E/2000, de 20 de dezembro.",
             [("dec-lei 381/1998", ["33", "38"]), ("dec-lei 62/1999", []), ("dec-lei 323-e/2000", [])]),
            # Portaria n.º 242/2012, artigo 32.º
            ("É revogada a Portaria n.º 550-E/2004, de 21 de maio, na sua redação atual, e a Portaria n.º 91/2012, de 30 de março.",
             [("port 550-e/2004", []), ("port 91/2012", [])]),
            # Decreto-Lei n.º 37/2018, artigo 85.º: an alínea that ends in a comma.
            ("1 - São revogados:\na) O Decreto-Lei n.º 163/93, de 7 de maio, na sua redação atual;\nb) O Decreto-Lei n.º 135/2004, de 3 de junho, na sua redação atual,\nc) O Decreto-Lei n.º 163/2013, de 6 de dezembro.\n2 - Os acordos gerais de adesão e os acordos de colaboração celebrados ao abrigo dos regimes referidos no número anterior que ainda vigorem",
             [("dec-lei 163/1993", []), ("dec-lei 135/2004", []), ("dec-lei 163/2013", [])]),
            # Decreto-Lei n.º 18/2008, artigo 14.º, n.º 1, alíneas e) to g): a range of articles kept.
            ("1 - São revogados: \ne) O Decreto-Lei n.º 196/99, de 8 de Junho; \nf) O Decreto-Lei n.º 197/99, de 8 de Junho, com excepção dos artigos 16.º a 22.º e 29.º; \ng) O n.º 9 do artigo 107.º do Decreto-Lei n.º 555/99, de 16 de Dezembro; \n",
             [("dec-lei 196/1999", []), ("dec-lei 197/1999", ["16", "17", "18", "19", "20", "21", "22", "29"])]),
            # Decreto-Lei n.º 55/2018, artigo 37.º: the first repeal is put off by a calendar.
            ("São revogados:\na) O Decreto-Lei n.º 139/2012, de 5 de julho, na sua redação atual, de acordo com a calendarização de produção de efeitos fixada no artigo seguinte;\nb) Os artigos 4.º e 5.º do Decreto-Lei n.º 176/2012, de 2 de agosto, na sua redação atual;\nc) A Portaria n.º 341/2015, de 9 de outubro.",
             [("port 341/2015", [])]),
            # Decreto-Lei n.º 322-A/2001, artigo 2.º, n.º 1, alíneas a) to c): some provisions of the Portaria are kept.
            ("1 - São revogados:\na) O Decreto-Lei n.º 171/91, de 10 de Maio;\nb) A Portaria n.º 996/98, de 25 de Novembro, excepto nas disposições relativas aos emolumentos pessoais e respectivas regras de distribuição;                  \nc) A Portaria n.º 709/2000, de 4 de Setembro;",
             [("dec-lei 171/1991", []), ("port 709/2000", [])]),
            # Lei n.º 36/2021, artigo 19.º: parts of other acts are not acts repealed as a whole.
            ("São revogados:\na) O n.º 2 do artigo 3.º da Lei n.º 9/79, de 19 de março;\nq) O Decreto-Lei n.º 57/78, de 1 de abril, exceto para efeitos do disposto no n.º 4 do artigo 17.º;\ns) O Decreto-Lei n.º 52/80, de 26 de março;",
             [("dec-lei 52/1980", [])]),
        ):
            self.assertEqual(repealed(clause), acts, clause)
        for clause in (
            # Decreto-Lei n.º 29/2024, artigo 53.º: its artigo 52.º keeps parts of the act in force.
            "Sem prejuízo do disposto no artigo anterior, é revogado o Decreto-Lei n.º 145/2009, de 17 de junho, na sua redação atual.",
            # Decreto-Lei n.º 139/2019, artigo 39.º: parts of articles are kept.
            "É revogado o Decreto-Lei n.º 11/2008, de 17 de janeiro, na sua redação atual, com exceção do n.º 1 do artigo 44.º-A e dos n.os 1 e 3 do artigo 44.º-B.",
            # Portaria n.º 181/2017, artigo 8.º: the repeal is put off.
            "1 - É revogada a Portaria n.º 145/2010, de 10 de março, com efeitos a partir de 31 de julho de 2017.\n2 - Sem prejuízo do disposto no número anterior, a consulta de certidões permanentes de registo de nascimento mantém-se disponível até ao termo do respetivo prazo de validade.",
        ):
            self.assertEqual(repealed(clause), [], clause)

    def test_citation_of_what_an_act_repealed_and_a_clause_names_by_number(self):
        """The clause counts for the instruments it names, in the act that repealed their articles."""
        from ptlaw.db import SCHEMA

        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript(SCHEMA)
        clause = "As remissões para a Lei n.º 90/2000, de 1 de março, e para a Lei n.º 93/2000, de 1 de março, consideram-se feitas para a presente lei."
        elsewhere = clause.replace("90/2000", "92/2000")
        ord_ = 0

        def add(slug: str, numero: str, text: str = "", repealed_by: str | None = None, earlier: str | None = None) -> str:
            nonlocal ord_
            ord_ += 1
            inst = f"pt/lei/{numero.split('/')[0]}/{numero.split('/')[1]}"
            conn.execute(
                "INSERT INTO instrument (id, slug, name, tipo_diploma, acronimo, numero, ano, publication_date, dre_tipo, dre_key, source_url, original_url, as_of, principal_body, bodies)"
                " VALUES (?, ?, ?, 'Lei', 'lei', ?, ?, '2000-01-01', 'lei', ?, '', ?, '2026-12-10', 0, '[]')",
                (inst, slug, f"Lei n.º {numero}", numero.split("/")[0], int(numero.split("/")[1]), slug, f"https://dre.example/{slug}"),
            )
            art = f"{inst}#b0/art-1"
            conn.execute(
                "INSERT INTO provision (id, instrument_id, article_id, kind, body, label, designation, text, ord, level, status, version_date, provenance, content_hash)"
                " VALUES (?, ?, ?, 'artigo', 0, 'Artigo 1.º', '1', ?, ?, 3, ?, '2020-01-01', 'dre:fragment', '')",
                (art, inst, art, text or "Texto.", ord_, "revoked" if repealed_by else "in_force"),
            )
            if repealed_by:
                conn.execute("INSERT INTO amendment (provision_id, seq, action, amending_url, raw) VALUES (?, 0, 'revogado', ?, '')", (art, f"https://dre.example/{repealed_by}"))
            if earlier:
                conn.execute("INSERT INTO amendment (provision_id, seq, action, amending_url, raw) VALUES (?, 1, 'revogado', ?, '')", (art, f"https://dre.example/{earlier}"))
            return art

        # Lei n.º 90/2000 and Lei n.º 91/2000 are repealed by Lei n.º 100/2020, whose clause names the first only.
        # Lei n.º 92/2000 is repealed by Lei n.º 101/2020, which has no clause; Lei n.º 102/2020 has one for it and repealed nothing.
        # Lei n.º 93/2000 is named by the clause too, but Lei n.º 101/2020 had repealed its article before Lei n.º 100/2020 did.
        named, not_named, other_repealer = add("a", "90/2000", repealed_by="r"), add("b", "91/2000", repealed_by="r"), add("c", "92/2000", repealed_by="s")
        repealed_twice = add("d", "93/2000", repealed_by="r", earlier="s")
        add("r", "100/2020", clause)
        add("s", "101/2020")
        add("t", "102/2020", elsewhere)
        citing = add("u", "103/2020", "Aplica-se o disposto no artigo 1.º da Lei n.º 90/2000.")
        corpus = Corpus(conn)
        self.assertEqual(corpus.redirected[named], "Artigo 1.º of Lei n.º 100/2020")
        self.assertEqual((corpus.redirected[not_named], corpus.redirected[other_repealer], corpus.redirected[repealed_twice]), ("", "", ""))

        def status(number: str, art: str) -> str:
            ctx = ArticleContext(corpus, dict(corpus.prov[citing], text=f"o disposto no artigo 1.º da Lei n.º {number}."))
            ref, = [r for i in range(len(ctx.citations)) for r, _ in resolve_citation(ctx, i)]
            self.assertEqual(ref.target_id, art)
            return ref.status

        self.assertEqual(status("90/2000", named), M.AMBIGUOUS)
        self.assertEqual(status("91/2000", not_named), M.RESOLVED_REVOKED)
        self.assertEqual(status("92/2000", other_repealer), M.RESOLVED_REVOKED)
        self.assertEqual(status("93/2000", repealed_twice), M.RESOLVED_REVOKED)

    def test_citing_act_repealed_by_a_clause_that_dre_does_not_record(self):
        """Decreto-Lei n.º 381/98 cites Lei n.º 57/98, which Lei n.º 37/2015 repealed. Decreto-Lei
        n.º 171/2015, artigo 38.º, repealed Decreto-Lei n.º 381/98 but for two articles, and DRE
        shows all 41 articles of it in force, with no note of that repeal."""
        from ptlaw.db import SCHEMA

        clause = (
            "São revogados:\na) O Decreto-Lei n.º 381/98, de 27 de novembro, alterado pelos Decretos-Leis n.os 20/2007, de 23 de janeiro, e 288/2009, "
            "de 8 de outubro, com exceção do artigo 33.º e do artigo 38.º, que se mantêm em vigor até à entrada em vigor do despacho e da portaria "
            "previstos, respetivamente, no n.º 2 do artigo 23.º e no n.º 1 do artigo 35.º do presente decreto-lei;\nb) O Decreto-Lei n.º 62/99, de 29 de "
            "março, alterado pelo Decreto-Lei n.º 288/2009, de 8 de outubro;\nc) O Decreto-Lei n.º 323-E/2000, de 20 de dezembro."
        )
        destroyed = (  # Decreto-Lei n.º 381/98, artigo 36.º, n.º 1, alínea b)
            "b) Os documentos contendo informação sobre identificação criminal que já não possa ser mantida em ficheiro, "
            "nos termos do artigo 24.º da Lei n.º 57/98, de 18 de Agosto;"
        )

        def corpus(*elsewhere: str, dre_note: bool = False, amended_on: str = "2009-10-08") -> Corpus:
            conn = sqlite3.connect(":memory:")
            conn.row_factory = sqlite3.Row
            conn.executescript(SCHEMA)
            for ord_, (inst, kind, numero, published, articles) in enumerate((
                ("pt/lei/57/1998", "Lei", "57/98", "1998-08-18", [("24", "(Revogado.)", "revoked", "1998-08-18")]),
                ("pt/dec-lei/381/1998", "Decreto-Lei", "381/98", "1998-11-27", [("33", "O certificado pode ser remetido directamente aos interessados, mediante prévio pagamento da franquia postal e das despesas de remessa, nas condições a fixar por despacho do director-geral da Administração da Justiça.", "in_force", amended_on), ("36", destroyed, "in_force", "1998-11-27")]),
                ("pt/dec-lei/171/2015", "Decreto-Lei", "171/2015", "2015-08-25", [("38", clause, "in_force", "2015-08-25"), *((str(40 + i), text, "in_force", "2015-08-25") for i, text in enumerate(elsewhere))]),
            )):
                acronimo = "lei" if kind == "Lei" else "dec-lei"
                conn.execute(
                    "INSERT INTO instrument (id, slug, name, tipo_diploma, acronimo, numero, ano, publication_date, dre_tipo, dre_key, source_url, original_url, as_of, principal_body, bodies)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, '2026-12-10', 0, '[]')",
                    (inst, inst, f"{kind} n.º {numero}", kind, acronimo, numero, int(published[:4]), published, acronimo, inst, f"https://dre.example/{inst}"),
                )
                for designation, text, status, version in articles:
                    art = f"{inst}#b0/art-{designation}"
                    conn.execute(
                        "INSERT INTO provision (id, instrument_id, article_id, kind, body, label, designation, text, ord, level, status, version_date, provenance, content_hash)"
                        " VALUES (?, ?, ?, 'artigo', 0, ?, ?, ?, ?, 3, ?, ?, 'dre:fragment', '')",
                        (art, inst, art, f"Artigo {designation}.º", designation, text, ord_ * 100 + int(designation), status, version),
                    )
            conn.execute("INSERT INTO amendment (provision_id, seq, action, amending_url, raw) VALUES ('pt/lei/57/1998#b0/art-24', 0, 'revogado', 'https://dre.example/pt/lei/37/2015', '')")
            if dre_note:  # DRE notes the repeal on one article and leaves the others in force on purpose
                conn.execute("INSERT INTO amendment (provision_id, seq, action, amending_url, raw) VALUES ('pt/dec-lei/381/1998#b0/art-33', 0, 'revogado', 'https://dre.example/pt/dec-lei/171/2015', '')")
            return Corpus(conn)

        def reading(corpus: Corpus, designation: str):
            article = corpus.prov[f"pt/dec-lei/381/1998#b0/art-{designation}"]
            ctx = ArticleContext(corpus, dict(article, text=destroyed))
            ref, = [r for i in range(len(ctx.citations)) for r, _ in resolve_citation(ctx, i)]
            self.assertEqual(ref.target_id, "pt/lei/57/1998#b0/art-24")
            return ref.status, ref.note

        status, note = reading(corpus(), "36")
        self.assertEqual(status, M.HISTORICAL)
        self.assertIn("Artigo 38.º of Decreto-Lei n.º 171/2015 repeals the citing act as a whole", note)
        # Artigo 33.º is kept by the clause.
        self.assertEqual(reading(corpus(), "33")[0], M.RESOLVED_REVOKED)
        for repealing_act_keeps in (
            # Lei n.º 37/2015, artigo 46.º, n.º 2, in the act that repeals.
            "2 - O Decreto-Lei n.º 381/98, de 27 de novembro, alterado pelos Decretos-Leis n.os 20/2007, de 23 de janeiro, e 288/2009, de 8 de outubro, mantém-se em vigor até à publicação da regulamentação referida no artigo anterior.",
            # Decreto-Lei n.º 15/2022, artigo 306.º: nothing named, the regulation kept.
            "A regulamentação vigente e relativa aos decretos-leis revogados nos termos do artigo anterior, bem como as respetivas disposições sancionatórias, mantém-se em vigor, em tudo o que não contrarie o disposto no presente decreto-lei, até à respetiva atualização.",
            # Decreto-Lei n.º 62/99, artigo 9.º, n.º 2: the act named again, to apply it.
            "2 - O acesso, por outras entidades, ao ficheiro onomástico de identificação criminal e de contumazes e ao ficheiro central do registo de contumácias rege-se pelas disposições aplicáveis da Lei n.º 57/98, de 18 de Agosto, e do Decreto-Lei n.º 381/98, de 27 de Novembro.",
        ):
            self.assertEqual(reading(corpus(repealing_act_keeps), "36")[0], M.RESOLVED_REVOKED, repealing_act_keeps)
        # DRE recorded the repeal on one article only, or an article was changed after the clause.
        self.assertEqual(reading(corpus(dre_note=True), "36")[0], M.RESOLVED_REVOKED)
        self.assertEqual(reading(corpus(amended_on="2016-01-01"), "36")[0], M.RESOLVED_REVOKED)

    def test_clause_that_reprints_another_act(self):
        # Decreto-Lei n.º 136/2014, artigo 10.º
        self.assertTrue(_REPUBLISHES.search("1 - É republicado, em anexo ao presente decreto-lei, do qual faz parte integrante, o Decreto-Lei n.º 555/99, de 16 de dezembro, com a redação atual."))
        # Lei n.º 31/2003, artigo 6.º: several texts, and which annex is which was not read.
        self.assertFalse(_REPUBLISHES.search("São republicados em anexo o título IV do livro IV do Código Civil, os capítulos III, IV e V do Decreto-Lei n.º 185/93, de 22 de Maio"))
        # Decreto-Lei n.º 191-B/79, artigo 1.º: the wording it gives to another act, heading in capitals.
        self.assertTrue(_EMBEDDED_HEADING.search("4 - ...\nARTIGO 10.º\n(Casos especiais de retroacção e contagem)\nOs contribuintes abrangidos pelo n.º 1 do artigo 4.º"))

    def test_member_of_an_enumeration_whose_last_member_names_the_article(self):
        from types import SimpleNamespace

        from ptlaw.parsers.references import build_citations, tokenize

        def later(text: str):
            ctx = SimpleNamespace(citations=build_citations(text, tokenize(text)), _names_other_article=ArticleContext._names_other_article)
            found = ArticleContext.article_of_a_later_member(ctx, 0)
            return text[found.start : found.end] if found else None

        # Portaria n.º 64/2009, artigo 5.º: "alínea a)" is of n.º 4 of the article before, not of this one.
        self.assertEqual(later("os requisitos estabelecidos na alínea a), na subalínea i) da alínea b) e na alínea c) do n.º 4 do artigo anterior;"), "alínea c) do n.º 4 do artigo anterior")
        # The article is a member of its own, and a sentence is not an enumeration.
        self.assertIsNone(later("nos termos dos n.os 1 e 2 e do artigo 5.º"))
        self.assertIsNone(later("O disposto no n.º 2 aplica-se aos casos previstos no n.º 3 do artigo 5.º"))

    def test_heading_of_a_clause_on_when_the_act_applies(self):
        for heading in ("Entrada em vigor", "Produção de efeitos", "Entrada em vigor e produção de efeitos", "Vigência", "(Entrada em vigor)", "Aplicação no tempo"):
            self.assertTrue(_TEMPORAL_HEADING.search(heading), heading)
        # Código do IRS, artigo 72.º-A (the bracket is DRE's); Decreto-Lei n.º 72/2008, artigo 20.º; Código Penal Militar
        for heading in ("Sobretaxa extraordinária [cessou vigência]", "Informação na vigência do contrato", "Produção de efeitos das penas", "Custos líquidos do serviço universal"):
            self.assertFalse(_TEMPORAL_HEADING.search(heading), heading)

    def test_article_number_outside_the_numbering_of_the_act(self):
        class Acts:
            numbers = {("act", 0): set(range(1, 60)) - {10}}

        act = {"id": "act", "name": "Lei"}
        # Lei n.º 41/2015 has 59 articles: "artigo 386.º, ambos do CCP" names no act the parser knows.
        self.assertEqual(_outside_numbering(Acts, act, 0, "386", named=False)[0], M.AMBIGUOUS)
        # Portaria n.º 298/2016, artigo 1.º: "n.º 2 do artigo 65.º do Decreto-Lei n.º 53/2007, de 31 de agosto" stays a missing target.
        self.assertIsNone(_outside_numbering(Acts, act, 0, "65", named=True))
        # Regime jurídico do referendo local: DRE's data has artigo 9.º and artigo 11.º.
        self.assertEqual(_outside_numbering(Acts, act, 0, "10", named=True)[0], M.UNVERIFIABLE)
        # "artigo 13.º-A" where there is an artigo 13.º: nothing explains its absence.
        self.assertIsNone(_outside_numbering(Acts, act, 0, "13-A", named=False))

    def test_article_that_the_data_keeps_under_a_fragment_id(self):
        class Acts:
            unread = {("lei", "18-A"): "18.º-A"}
            twins = {("portaria", 0, "20"): 1}

        # Lei n.º 2/2020, artigo 213.º: "artigo 18.º-A da Lei n.º 45/2011, de 24 de junho", which DRE labels " 18.º-A".
        self.assertEqual(_BARE_ARTICLE_LABEL.match(" 18.º-A").groups(), ("18", "A"))
        self.assertEqual(_BARE_ARTICLE_LABEL.match("Artigo 230.º-EEEE").groups(), ("230", "EEEE"))
        self.assertEqual(_kept_apart(Acts, {"id": "lei"}, 0, "18-A", found=False)[0], M.UNVERIFIABLE)
        self.assertIsNone(_kept_apart(Acts, {"id": "lei"}, 0, "19", found=False))
        # "Cláusula 3.º" of a licence annexed to Portaria n.º 1213/2010 is not its artigo 3.º.
        self.assertIsNone(_BARE_ARTICLE_LABEL.match("Cláusula 3.º"))
        # Portaria n.º 996/98: the tables of the registo comercial and of the notariado both have an artigo 20.º.
        self.assertEqual(_kept_apart(Acts, {"id": "portaria"}, 0, "20", found=True)[0], M.AMBIGUOUS)
        self.assertIsNone(_kept_apart(Acts, {"id": "portaria"}, 0, "21", found=True))

    def test_relative_form_in_an_article_that_could_not_be_split(self):
        # Decreto-Lei n.º 373/84, artigo 12.º, begins "- 1 - A dotação ... sem prejuízo do disposto no número seguinte."
        from types import SimpleNamespace

        token = SimpleNamespace(plural=False, which="seguinte")
        for structure_ok, status in ((0, M.UNVERIFIABLE), (1, M.TARGET_MISSING)):
            with self.assertRaises(_Stop) as stop:
                _relative_unit(SimpleNamespace(article={"id": "a", "structure_ok": structure_ok}), None, token, None, "numero", True)
            self.assertEqual(stop.exception.status, status)

    def test_budget_of_one_year(self):
        for name, year in (
            ("Orçamento do Estado para 2011", "2011"),
            ("Estabelece as normas de execução do Orçamento do Estado para 2017", "2017"),
            ("Orçamento da Região Autónoma dos Açores para o ano de 2021", "2021"),
            ("Orçamento do Estado 2015", "2015"),  # DRE's name for Lei n.º 82-B/2014
        ):
            self.assertEqual(_BUDGET_YEAR.search(name).group(1), year)
        self.assertIsNone(_BUDGET_YEAR.search("Lei de Enquadramento Orçamental"))

    def test_budget_citing_what_was_repealed_during_its_year(self):
        def budget(name, published, as_of="2026-12-10"):
            return {"name": name, "publication_date": published, "as_of": as_of}

        # Lei n.º 2/2020, art. 299.º, alínea i): "Artigo 33.º do Decreto-Lei n.º 38/2013", which
        # Decreto-Lei n.º 12/2020 repealed a week after the budget was published.
        self.assertIn("its year is over", _spent_budget(budget("Orçamento do Estado para 2020", "2020-03-31"), "2020-04-07", True))
        # Lei n.º 55-A/2010, art. 164.º: Decreto-Lei n.º 252/92, repealed in November 2011.
        self.assertTrue(_spent_budget(budget("Orçamento do Estado para 2011", "2010-12-31"), "2011-11-30", True))
        # What outlived the year, as before.
        self.assertIn("stayed in force until", _spent_budget(budget("Orçamento do Estado para 2011", "2010-12-31"), "2014-01-01", True))
        # Lei n.º 83-C/2013, art. 38.º: repealed on 1 December 2013, before the budget for 2014
        # was published. Still a candidate.
        self.assertEqual(_spent_budget(budget("Orçamento do Estado para 2014", "2013-12-31"), "2013-12-01", True), "")
        # Lei n.º 82-B/2014, art. 259.º-A (added by Lei n.º 159-E/2015, effective 2015-12-31):
        # cites Lei n.º 63-A/2008, art. 16.º, n.º 7, already repealed on 2015-03-31. Still a candidate.
        self.assertEqual(_spent_budget(budget("Orçamento do Estado 2015", "2014-12-31"), "2015-03-31", True, added_on="2015-12-31"), "")
        # An article added later that cites what was still in force when it was added is spent.
        self.assertTrue(_spent_budget(budget("Orçamento do Estado para 2020", "2020-03-31"), "2023-07-05", True, added_on="2020-07-25"))
        # The year has not ended on the day of the snapshot. Still a candidate.
        self.assertEqual(_spent_budget(budget("Orçamento do Estado para 2026", "2025-12-31"), "2026-09-10", True), "")
        # Not a budget, or no date to compare.
        self.assertEqual(_spent_budget(budget("Lei de Enquadramento Orçamental", "2015-09-11"), "2020-01-01", True), "")
        self.assertEqual(_spent_budget(budget("Orçamento do Estado para 2020", "2020-03-31"), "", False), "")

    def test_name_followed_by_the_act_that_approved_it(self):
        # Decreto-Lei n.º 187/2014, artigo 2.º, in the wording of Decreto-Lei n.º 19/2022.
        text = "e no artigo 27.º da Lei Orgânica de Bases da Organização das Forças Armadas (LOBOFA), aprovada pela Lei Orgânica n.º 2/2021, de 9 de agosto;"
        act = approving_act(text, text.index(" (LOBOFA)"))
        self.assertEqual((act["type"], act["number"], act["year"]), ("leiorg", "2", 2021))
        # Decreto-Lei n.º 107/2009, artigo 2.º: no abbreviation between the name and the act.
        text = "nos termos previstos na alínea a) do n.º 1 do artigo 7.º da Lei da Água, aprovada pela Lei n.º 58/2005, de 29 de Dezembro, e no"
        self.assertEqual(approving_act(text, text.index(", aprovada"))["number"], "58")
        # Decreto-Lei n.º 262/2012, artigo 10.º: the text says nothing of who approved it.
        text = "a que se refere o artigo 10.º do Decreto-Lei n.º 174/2002, de 25 de julho, na sua redação atual."
        self.assertIsNone(approving_act(text, text.index(", na sua")))

    def test_sentence_that_revives_what_it_cites_or_says_when_it_starts(self):
        # Lei n.º 83-C/2013, artigo 225.º
        self.assertTrue(_REVIVES.search("Sem prejuízo do disposto no número seguinte, são repristinados, durante o ano de 2014, o "))
        # Decreto-Lei n.º 312/90, artigo 14.º: "O disposto nos artigos 3.º a 11.º entra em vigor ..."
        self.assertTrue(_TAKES_EFFECT.match(" entra em vigor 60 dias após a data de publicação do presente diploma."))
        self.assertFalse(_TAKES_EFFECT.match(" do diploma que entra em vigor"))
        # Decreto-Lei n.º 519-F2/79, artigo 96.º: "... os artigos 42.º, 43.º, 89.º e 90.º, que entram ..."
        self.assertTrue(_TAKES_EFFECT.match(", que entram imediatamente em vigor."))

    def test_decree_for_one_period_of_emergency(self):
        # The summaries of Decreto n.º 7/2021, Decreto n.º 2-C/2020, Decreto n.º 9/2020 and Decreto n.º 2-A/2020.
        for summary in (
            "Regulamenta o estado de emergência decretado pelo Presidente da República",
            "Regulamenta a prorrogação do estado de emergência decretado pelo Presidente da República",
            "Regulamenta a aplicação do estado de emergência decretado pelo Presidente da República",
            "Procede à execução da declaração do estado de emergência efetuada pelo Decreto do Presidente da República n.º 14-A/2020, de 18 de março",
        ):
            self.assertTrue(_EMERGENCY_DECREE.search(summary), summary)
        # Portaria n.º 91/2020 lasts longer than any one period.
        self.assertFalse(_EMERGENCY_DECREE.search("Define, em execução do disposto no n.º 2 do artigo 3.º da Lei n.º 4-C/2020, de 6 de abril, que estabelece um regime excecional"))

    def test_reprint_numbers_do_not_start_inside_an_act_suffix(self):
        self.assertEqual(_ACT_NUMBER.findall("519-F2/79, 328/2024/1"), [("519-F2", "79", ""), ("328", "2024", "1")])

    def test_annex_that_reprints_an_act_named_before_the_verb(self):
        from collections import defaultdict
        from types import SimpleNamespace

        # Decreto-Lei n.º 57/2002, artigo 5.º, the first articles of its annex and those of Decreto-Lei n.º 168/97.
        clause = "O Decreto-Lei n.º 168/97, de 4 de Julho, é republicado em anexo com as devidas alterações."
        self.assertTrue(_REPUBLISHED.search(clause))
        self.assertEqual(_ACT_NUMBER.findall(clause), [("168", "97", "")])
        # Decreto Legislativo Regional n.º 17/2009/A, artigo 23.º
        self.assertEqual(_ACT_NUMBER.findall("n.os 50/2006/A, de 12 de Dezembro, 12/2008/A, de 19 de Maio, e 41/2008/A"), [("50", "2006", "A"), ("12", "2008", "A"), ("41", "2008", "A")])
        openings = (
            "1 - São estabelecimentos de restauração, qualquer que seja a sua denominação, os estabelecimentos destinados a",
            "Para efeitos do presente diploma, considera-se instalação de estabelecimentos de restauração ou de bebidas o p",
            "1 - Os processos respeitantes à instalação de estabelecimentos de restauração ou de bebidas são organizados pe",
        )

        def reprints(home_status: str, home_date: str) -> dict:
            new, home = "pt/dec-lei/57/2002", "pt/dec-lei/168/1997"
            prov = {f"{new}#b0/art-5": {"text": clause, "designation": "5", "status": "in_force", "version_date": "2002-03-11"}}
            articles = defaultdict(list, {(new, 0): [f"{new}#b0/art-5"]})
            for number, text in enumerate(openings, 1):
                prov[f"{new}#b1/art-{number}"] = {"text": text, "designation": str(number), "status": "in_force", "version_date": "2002-03-11", "path": f"Diploma > Anexo > Artigo {number}.º"}
                prov[f"{home}#b0/art-{number}"] = {"text": text, "designation": str(number), "status": home_status, "version_date": home_date}
                articles[(new, 1)].append(f"{new}#b1/art-{number}")
                articles[(home, 0)].append(f"{home}#b0/art-{number}")
            corpus = SimpleNamespace(
                instruments={new: {"id": new, "numero": "57/2002", "ano": 2002}, home: {"id": home, "numero": "168/97", "ano": 1997}},
                prov=prov, articles=articles, bodies={new: [0, 1], home: [0]}, checked=set(), reprints={},
                names_folded={}, by_slug={}, designations={},
            )
            Corpus._reprints_by_text(corpus)
            return corpus.reprints

        # Decreto-Lei n.º 168/97 was repealed as a whole in 2007: its last text is its own.
        self.assertEqual(reprints("revoked", "2007-06-19"), {("pt/dec-lei/57/2002", 1): "pt/dec-lei/168/1997"})
        self.assertEqual(reprints("in_force", "2005-01-01"), {("pt/dec-lei/57/2002", 1): "pt/dec-lei/168/1997"})
        # Lei n.º 72/2013 and Decreto-Lei n.º 44/2005: where the act named stopped earlier than the
        # annex, it is the annex that DRE keeps up to date.
        self.assertEqual(reprints("in_force", "2001-01-01"), {})

    def test_annex_reprinted_by_a_clause_outside_the_first_numbering_or_by_name(self):
        from collections import defaultdict
        from types import SimpleNamespace

        def reprints(new, clause_id, clause, annex_body, annex_path, home, home_body, openings, designations, clause_path="Diploma > Capítulo VI > Secção III > Artigo 41.º"):
            prov = {clause_id: {"text": clause, "designation": clause_id.rsplit("-", 1)[1], "status": "in_force", "version_date": "2017-08-31", "path": clause_path}}
            clause_body = int(clause_id.split("#b")[1].split("/")[0])
            articles = defaultdict(list, {(new[0], clause_body): [clause_id]})
            for number, text in enumerate(openings, 1):
                mine, theirs = f"{new[0]}#b{annex_body}/art-{number}", f"{home[0]}#b{home_body}/art-{number}"
                prov[mine] = {"text": text, "designation": str(number), "status": "in_force", "version_date": "2017-08-31", "path": f"{annex_path} > Artigo {number}.º"}
                prov[theirs] = {"text": text, "designation": str(number), "status": "in_force", "version_date": "2021-05-21", "path": f"Diploma > Artigo {number}.º"}
                articles[(new[0], annex_body)].append(mine)
                articles[(home[0], home_body)].append(theirs)
            corpus = SimpleNamespace(
                instruments={new[0]: {"id": new[0], "numero": new[1], "ano": new[2]}, home[0]: {"id": home[0], "numero": home[1], "ano": home[2]}},
                prov=prov, articles=articles, bodies={new[0]: sorted({0, clause_body, annex_body}), home[0]: [home_body]}, checked=set(), reprints={},
                names_folded={}, by_slug={}, designations=designations,
            )
            Corpus._reprints_by_text(corpus)
            return corpus.reprints

        # Decreto-Lei n.º 68-A/2015: artigo 41.º comes after the articles that amend other acts, in
        # a numbering of its own, and anexo X begins as Decreto-Lei n.º 23/2010 does.
        cogeneration = (
            "1 - O presente decreto-lei estabelece a disciplina da atividade de cogeração e procede à transposição para a ord",
            "1 - O presente decreto-lei aplica-se à produção de energia eléctrica e mecânica e de calor útil produzidos em co",
            "1 - A produção em cogeração classifica-se em:\ra) Cogeração de elevada eficiência;\rb) Cogeração eficiente.",
        )
        clause = "É republicado, no anexo X ao presente decreto-lei, do qual faz parte integrante, o Decreto-Lei n.º 23/2010, de 25 de março, com a redação atual."
        new, home = ("pt/dec-lei/68-a/2015", "68-A/2015", 2015), ("pt/dec-lei/23/2010", "23/2010", 2010)
        self.assertEqual(
            reprints(new, f"{new[0]}#b1/art-41", clause, 2, "Diploma > Anexo X > Capítulo I", home, 0, cogeneration, {}),
            {(new[0], 2): home[0]},
        )
        # The same words inside another annex are that annex's, not a clause of the act.
        self.assertEqual(
            reprints(new, f"{new[0]}#b1/art-41", clause, 2, "Diploma > Anexo X > Capítulo I", home, 0, cogeneration, {}, clause_path="Diploma > Anexo IX > Artigo 41.º"),
            {},
        )

        # Decreto-Lei n.º 111-B/2017, artigo 11.º, n.º 1: the code is named, and no act by number.
        code = (
            "1 - O presente Código estabelece a disciplina aplicável à contratação pública e o regime substantivo dos contrat",
            "1 - São entidades adjudicantes:\na) O Estado;\nb) As Regiões Autónomas;\nc) As autarquias locais;",
            "1 - Para efeitos do presente Código, entende-se por contraentes públicos:\na) As entidades referidas no n.º 1 do",
        )
        clause = "1 - É republicado, no anexo iii ao presente decreto-lei, do qual faz parte integrante, o Código dos Contratos Públicos, com a redação atual."
        new, home = ("pt/dec-lei/111-b/2017", "111-B/2017", 2017), ("pt/dec-lei/18/2008", "18/2008", 2008)
        named = {"codigo dos contratos publicos": [home[0]], "nona alteracao ao codigo dos contratos publicos": [new[0]]}
        self.assertEqual(
            reprints(new, f"{new[0]}#b0/art-11", clause, 1, "Diploma > Anexo III > Parte I > Título I", home, 1, code, named),
            {(new[0], 1): home[0]},
        )
        # Whole words only: the "Código dos Contratos Público-Privados" is not named here.
        self.assertEqual(reprints(new, f"{new[0]}#b0/art-11", clause, 1, "Diploma > Anexo III > Parte I > Título I", home, 1, code, {"codigo dos contratos publico": [home[0]]}), {})
        # A name of one word could be any act's.
        self.assertEqual(reprints(new, f"{new[0]}#b0/art-11", clause, 1, "Diploma > Anexo III > Parte I > Título I", home, 1, code, {"codigo": [home[0]]}), {})

    def test_unit_with_no_date_of_repeal(self):
        from types import SimpleNamespace

        # Lei n.º 73/2013, artigo 34.º: n.º 2 is "(Revogado.)" with no date, and the article's
        # only note is of Lei n.º 51/2018, with effect from 2019-01-01.
        corpus = SimpleNamespace(
            prov={"art-34/n-2": {"repealed_on": None, "article_id": "art-34"}, "art-35": {"repealed_on": "2019-01-01", "article_id": None}, "art-36/n-7": {"repealed_on": None, "article_id": "art-36"}},
            first_changed={"art-34": "2019-01-01"},
            first_repealed={},
        )
        self.assertEqual(Corpus.in_force_until(corpus, "art-34/n-2"), ("2019-01-01", False))
        self.assertEqual(Corpus.in_force_until(corpus, "art-35"), ("2019-01-01", True))
        # An article with a note that has no date says nothing.
        self.assertEqual(Corpus.in_force_until(corpus, "art-36/n-7"), ("", False))

    def test_article_repealed_twice(self):
        from types import SimpleNamespace

        # Lei n.º 53/2006, artigo 32.º: repealed by Lei n.º 64-B/2011 from 2012-01-01 and again,
        # with the whole law, by Lei n.º 80/2013 from 2013-12-01, which is the day DRE gives.
        # Artigo 31.º has the second note alone.
        corpus = SimpleNamespace(
            prov={
                "art-32/n-5": {"repealed_on": "2013-12-01", "article_id": "art-32"}, "art-32": {"repealed_on": "2013-12-01", "article_id": None}, "art-31/n-3": {"repealed_on": "2013-12-01", "article_id": "art-31"},
                "ebf-41": {"repealed_on": "2014-11-05", "article_id": None}, "ebf-41/n-3": {"repealed_on": "2014-11-05", "article_id": "ebf-41"}, "art-9": {"repealed_on": "2000-01-01", "article_id": None},
            },
            first_changed={"art-32": "2008-02-21"},
            first_repealed={"art-32": ("2012-01-01", "2012-01-01"), "ebf-41": ("2014-11-05", "2007-01-01"), "art-9": ("2000-01-01", "1998-08-16")},
        )
        self.assertEqual(Corpus.in_force_until(corpus, "art-32/n-5"), ("2012-01-01", False))
        self.assertEqual(Corpus.in_force_until(corpus, "art-32"), ("2012-01-01", False))
        self.assertEqual(Corpus.in_force_until(corpus, "art-31/n-3"), ("2013-12-01", True))
        # Estatuto dos Benefícios Fiscais, artigo 41.º: a repeal note of 2007 (Lei n.º 53-A/2006),
        # changed until 2014 and repealed that year by Decreto-Lei n.º 162/2014. The article stood
        # until then; a número of it may have gone in 2007.
        self.assertEqual(Corpus.in_force_until(corpus, "ebf-41"), ("2014-11-05", True))
        self.assertEqual(Corpus.in_force_until(corpus, "ebf-41/n-3"), ("2007-01-01", False))
        # Decreto-Lei n.º 325/93, artigo 9.º: repealed and put back on 1998-08-16, repealed in 2000.
        self.assertEqual(Corpus.in_force_until(corpus, "art-9"), ("2000-01-01", True))
        # Lei n.º 66-B/2012, art. 34.º, the budget for 2013, cites artigo 32.º a year after that
        # first repeal: still a candidate. Its citation of artigo 31.º is spent.
        budget = {"name": "Orçamento do Estado para 2013", "publication_date": "2012-12-31", "as_of": "2026-12-10"}
        self.assertEqual(_spent_budget(budget, *Corpus.in_force_until(corpus, "art-32/n-5")), "")
        self.assertIn("its year is over", _spent_budget(budget, *Corpus.in_force_until(corpus, "art-31/n-3")))

    def test_act_repealed_as_a_whole_with_an_article_left_in_force(self):
        from types import SimpleNamespace

        # Portaria n.º 207/2017: DRE shows artigo 2.º in force under the note of Portaria
        # n.º 281/2026/1, artigo 16.º, "É revogada a Portaria n.º 207/2017, de 11 de julho".
        repeal = {"action": "revogado", "amending_url": "portaria/281-2026-1", "amending_title": "Portaria n.º 281/2026/1 - Diário da República n.º 124/2026, Série I de 2026-06-30", "effective_date": "2026-07-01"}
        inst = {"id": "p", "as_of": "2026-12-10"}

        def repealer(notes: dict, statuses: dict) -> str:
            corpus = SimpleNamespace(bodies={"p": [0]}, articles={("p", 0): list(statuses)}, prov={art: {"status": status} for art, status in statuses.items()}, newest_note=notes, _repealed_whole={})
            return Corpus.repealed_as_a_whole_by(corpus, inst)

        self.assertEqual(repealer({"a1": repeal, "a2": repeal}, {"a1": "revoked", "a2": "in_force"}), "Portaria n.º 281/2026/1")
        # Decreto-Lei n.º 91/2009: Decreto-Lei n.º 166/2026 repealed some of its articles, and the others stand.
        self.assertEqual(repealer({"a1": repeal, "a2": repeal}, {"a1": "revoked", "a2": "in_force", "a3": "in_force"}), "")
        self.assertEqual(repealer({"a2": repeal, "a3": {**repeal, "action": "alterado"}}, {"a2": "in_force", "a3": "in_force"}), "")
        # Decreto-Lei n.º 165/2006 on the day of the snapshot: repealed with effect from the day after.
        self.assertEqual(repealer({"a2": {**repeal, "effective_date": "2026-12-11"}}, {"a2": "in_force"}), "")

    def test_time_limit_counted_from_the_act_itself(self):
        for sentence, number, unit in (
            # Lei n.º 52/2008, artigo 184.º, n.º 3
            ("e nos n.os 2 e 3 do artigo 159.º são publicadas no prazo de 60 dias após a publicação da presente lei.", "60", "dias"),
            # Lei n.º 58/2005, artigo 102.º, n.º 3
            ("O Governo deve regular no prazo de um ano após a entrada em vigor da presente lei as matérias versadas no n.º 3 do artigo 6.º", "um", "ano"),
            # Decreto-Lei n.º 95/2019, artigo 17.º, n.º 1
            ("No prazo de 60 dias a contar da data de publicação do presente decreto-lei, são aprovados os seguintes diplomas regulamentares:", "60", "dias"),
            # Decreto-Lei n.º 55/2020, artigo 16.º, n.º 1
            ("No prazo de 30 dias corridos após a entrada em vigor do presente decreto-lei, e no que reporta às competências previstas nos artigos 10.º e 11.º", "30", "dias"),
            # Decreto-Lei n.º 252-A/82, artigo 138.º, n.º 2
            ("a abrir no prazo de 30 dias após a entrada em vigor deste decreto-lei, para verificadores superiores estagiários", "30", "dias"),
        ):
            self.assertEqual(_OWN_DEADLINE.search(sentence).groups(), (number, unit), sentence)
        # Decreto-Lei n.º 111/91, artigo 5.º, n.º 3: counted from the publication of another act.
        self.assertIsNone(_OWN_DEADLINE.search("no prazo máximo de um ano contado a partir da data da publicação da portaria referida no número anterior, sob pena de"))
        # Código do Trabalho, artigo 387.º: a time limit for a person, counted from something else.
        self.assertIsNone(_OWN_DEADLINE.search("no prazo de 60 dias, contados a partir da receção da comunicação de despedimento"))

    def test_numeros_listed_after_their_article(self):
        # Decreto-Lei n.º 106/98, artigo 32.º
        text = "competências que nos artigos 10.º, 12.º, n.º 2, 14.º, n.º 1, 20.º, 21.º, 22.º, 24.º, 25.º, n.os 4, 6 e 8, 33.º, n.º 2, e 36.º, n.º 2, são cometidas a membros do Governo"
        start, end = text.index("n.os 4, 6 e 8"), text.index(", 33.º")
        self.assertTrue(_ARTICLE_THEN.search(text[:start]) and _THEN_ARTICLE.match(text, end))
        # Código do Trabalho, artigo 3.º: the números come before their article.
        text = "nos termos dos n.os 1 e 2 do artigo 10.º, sem prejuízo"
        self.assertFalse(_ARTICLE_THEN.search(text[: text.index("n.os")]))

    def test_numero_of_the_act_itself(self):
        # Portaria n.º 4/2019, artigo 5.º-A: "... no despacho a que se refere o n.º 2 da presente portaria."
        self.assertTrue(_OF_THE_ACT.match(" da presente portaria."))
        self.assertTrue(_OF_THE_ACT.match(" desta portaria e não ter nos seus registos"))
        self.assertFalse(_OF_THE_ACT.match(" do artigo 3.º da presente portaria"))

    def test_article_heading_inside_another_article(self):
        # Decreto-Lei n.º 215/2012, artigo 21.º-B, as DRE stores it.
        text = "fixadas para o cargo de direção intermédia de 2.º grau.<br/>Artigo 21.º-C<br/>Remuneração do cargo de diretor adjunto de estabelecimento prisional<br/>O diretor adjunto"
        self.assertEqual(text[_EMBEDDED_HEADING.search(text).start() :][:13], "Artigo 21.º-C")
        self.assertIsNone(_EMBEDDED_HEADING.search("nos termos do<br/>Artigo 21.º-C do presente diploma"))
        # Portaria 86/2026/1, art. 2.º, has a stray heading after the closing quote.
        text = "«\nArtigo 230.º-EEEE\n\n[…] candidaturas.»\n\nArtigo 3.\r\n"
        self.assertEqual(_quoted_spans(text), [(0, text.index("»") + 1)])


class Snapshots(unittest.TestCase):
    def test_diff_between_two_days(self):
        from ptlaw.analysis.diff import diff, text

        with Workspace() as ws:
            extract_and_resolve(log=quiet)
            later = ws.root / "later.sqlite"
            shutil.copy(paths.DB_PATH, later)
            conn = sqlite3.connect(later)
            # What a repeal looks like one day later: the unit is there, marked revoked,
            # and the citation of it becomes a candidate.
            target, uid = conn.execute("SELECT target_id, uid FROM reference WHERE status = 'resolved' AND target_id LIKE '%/n-%' LIMIT 1").fetchone()
            conn.execute("UPDATE provision SET status = 'revoked', repealed_on = '2026-12-11' WHERE id = ?", (target,))
            conn.execute("UPDATE reference SET status = 'resolved_revoked' WHERE uid = ?", (uid,))
            conn.execute("UPDATE instrument SET as_of = '2026-12-11'")
            conn.commit()
            conn.close()
            result = diff(paths.DB_PATH, later)
            self.assertEqual((result["from"], result["to"]), ("2026-12-10", "2026-12-11"))
            self.assertEqual([(p["id"], p["was"], p["is"]) for p in result["provisions"]["status_changed"]], [(target, "in_force", "revoked")])
            self.assertEqual([r["uid"] for r in result["references"]["candidates_new"]], [uid])
            self.assertEqual(result["references"]["candidates_gone"], [])
            regression, = result["references"]["regressions"]
            self.assertEqual((regression["uid"], regression["previous_target_id"], regression["status"]),
                             (uid, target, M.RESOLVED_REVOKED))
            self.assertIn("previously resolved", text(result))
            self.assertEqual(diff(later, paths.DB_PATH)["references"]["regressions"], [])
            self.assertEqual(result["references"]["status_changed"], [{"was": "resolved", "is": "resolved_revoked", "count": 1}])
            self.assertIn(f"F-{uid}", text(result))
            self.assertEqual(diff(paths.DB_PATH, paths.DB_PATH)["provisions"]["status_changed"], [])
            # SQLite URI syntax must not reinterpret literal characters in either filename.
            old_named = ws.root / "old snapshot #%.sqlite"
            new_named = ws.root / "new snapshot %23.sqlite"
            shutil.copy(paths.DB_PATH, old_named)
            shutil.copy(later, new_named)
            for old, new in ((old_named, later), (paths.DB_PATH, new_named), (old_named, new_named)):
                with self.subTest(old=old.name, new=new.name):
                    self.assertEqual(diff(old, new), result)

    def test_diff_rechecks_a_suspension_against_the_new_snapshot(self):
        from contextlib import closing

        from ptlaw.analysis.diff import diff

        with Workspace() as ws:
            extract_and_resolve(log=quiet)
            old = ws.root / "old.sqlite"
            shutil.copy(paths.DB_PATH, old)
            target = "pt/dec-lei/47344/1966#b1/art-2192/n-2"
            with closing(ws.db()) as conn:
                conn.execute("UPDATE provision SET status='suspended' WHERE id=?", (target,))
                conn.commit()
            extract_and_resolve(log=quiet)
            row, = diff(old, paths.DB_PATH)["references"]["regressions"]
            self.assertEqual((row["previous_target_id"], row["status"]), (target, M.RESOLVED_SUSPENDED))
            with closing(ws.db()) as conn:
                conn.execute("UPDATE reference SET quote='artigo anterior' WHERE uid=?", (row["uid"],))
                conn.commit()
            self.assertEqual(diff(old, paths.DB_PATH)["references"]["regressions"], [])

    def test_diff_alerts_on_a_moved_citation_only_if_its_target_disappears(self):
        from contextlib import closing, redirect_stdout
        from io import StringIO

        from ptlaw.cli import main

        with Workspace() as ws:
            extract_and_resolve(log=quiet)
            later = ws.root / "later.sqlite"
            shutil.copy(paths.DB_PATH, later)
            # Código Civil, art. 2195.º, b): "n.º 2 do artigo 2192.º".
            target = "pt/dec-lei/47344/1966#b1/art-2192/n-2"
            with closing(sqlite3.connect(later)) as conn:
                conn.execute("UPDATE reference SET uid='moved', start=start+1, end=end+1, status=?, target_id=? "
                             "WHERE target_id=?", (M.TARGET_MISSING, target.rsplit('/', 1)[0], target))
                conn.commit()
            report = ws.root / "diff.json"
            args = ["diff", str(paths.DB_PATH), str(later), "--json", str(report)]
            with redirect_stdout(StringIO()):
                # A resolver change alone is not evidence that the legislation changed.
                main(args + ["--fail-on-regression"])
                with closing(sqlite3.connect(later)) as conn:
                    conn.execute("DELETE FROM provision WHERE id=?", (target,))
                    conn.commit()
                main(args)
                with self.assertRaises(SystemExit) as stopped:
                    main(args + ["--fail-on-regression"])
            self.assertEqual(stopped.exception.code, 3)
            row, = json.loads(report.read_text(encoding="utf-8"))["references"]["regressions"]
            self.assertEqual((row["uid"], row["previous_target_id"]), ("moved", target))
            with closing(sqlite3.connect(later)) as conn:
                conn.execute("DELETE FROM instrument WHERE id=?", (target.split("#")[0],))
                conn.commit()
            with redirect_stdout(StringIO()):
                main(args + ["--fail-on-regression"])
            self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["references"]["regressions"], [])


class Schema(unittest.TestCase):
    def test_checker_reports_what_is_wrong(self):
        spec = {"type": "object", "required": ["id"], "additionalProperties": False,
                "properties": {"id": {"type": "string", "pattern": "^F-"}, "rank": {"type": ["integer", "null"], "minimum": 1}, "kind": {"enum": ["a", "b"]}}}  # fmt: skip
        self.assertEqual(schema.errors({"id": "F-1", "rank": None, "kind": "a"}, spec), [])
        found = schema.errors({"id": "X", "rank": 0, "kind": "c", "extra": 1}, spec)
        self.assertEqual(len(found), 4, found)
        self.assertEqual(schema.errors({"rank": True}, spec), ["$: missing 'id'", "$.rank: expected integer or null, got bool"])



class _FakeDre:
    """Stands in for DRE: three listed diplomas, one of which does not exist."""

    module_version = "test"
    sitemap = "".join(f"<loc>https://diariodarepublica.pt/dr/legislacao-consolidada/lei/{key}</loc>" for key in ("2001-1", "2002-2", "2003-3"))

    def __init__(self, broken=()):
        self.requests_made = 0
        self.broken = set(broken)

    def get_text(self, _url):
        return self.sitemap

    def consolidated_header(self, tipo, key):
        self.requests_made += 1
        if key in self.broken:
            raise DreError("Giving up on https://diariodarepublica.pt after 6 attempts: timed out")
        if key == "2002-2":
            raise DreError(f"No consolidated diploma at {tipo}/{key} (empty default record)")
        return {"ConsolidadaConteudoDetalhe": {"DiplomaFrag": {"DiplomaLegisId": "7", "Designacao": f"Lei {key}"}}}

    def consolidated_snapshot(self, _tipo, key, _as_of, _header):
        self.requests_made += 1
        return {"LegConsBase": {"List": [{"Id": key}]}}


class FetchAll(unittest.TestCase):
    def setUp(self):
        self.raw = Path(tempfile.mkdtemp(prefix="ptlaw-fetch-"))
        self.addCleanup(shutil.rmtree, self.raw, True)

    def test_a_second_run_asks_dre_for_nothing(self):
        first = _FakeDre()
        result = fetch_all(first, self.raw, AS_OF, log=quiet)
        self.assertEqual((result["downloaded"], result["failed"], result["left"]), (2, 1, 0))
        self.assertEqual(first.requests_made, 5)  # two diplomas at two requests, one at one
        headers = [json.loads(line) for line in (self.raw / "catalog" / "headers.jsonl").read_text("utf-8").splitlines()]
        self.assertEqual([h["key"] for h in headers], ["2001-1", "2003-3"])

        second = _FakeDre()
        fetch_all(second, self.raw, AS_OF, log=quiet)
        self.assertEqual(second.requests_made, 0)

    def test_failures_in_a_row_stop_the_run_and_are_retried_later(self):
        with self.assertRaisesRegex(DreError, "stopped after 2 failures in a row"):
            fetch_all(_FakeDre(broken={"2001-1", "2002-2"}), self.raw, AS_OF, max_streak=2, log=quiet)
        healthy = _FakeDre()
        self.assertEqual(fetch_all(healthy, self.raw, AS_OF, log=quiet)["downloaded"], 2)


if __name__ == "__main__":
    unittest.main()
