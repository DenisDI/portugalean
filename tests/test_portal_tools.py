"""The tools of the portal: the citation of an article and of each unit in Portuguese legal
style, the full-text index and its search in the browser, the working folder and the command
palette. Built from the fixture; the browser code is run with node when it is installed, and
a few citations that need the full corpus (an article "72.º-A", the approving decree, an
annex, the Constitution) are checked when build/ptlaw.sqlite exists."""

import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ptlaw import paths
from ptlaw.analysis.pipeline import extract_and_resolve
from tests.support import AS_OF, REAL_ROOT, Workspace, quiet

PORTAL = Path(__file__).resolve().parent.parent / "portal"
sys.path.insert(0, str(PORTAL))
import build as portal  # noqa: E402
from features import tools  # noqa: E402

NODE = shutil.which("node")


def node(script: str):
    run = subprocess.run([NODE, "--input-type=module"], input=script, capture_output=True, encoding="utf-8")
    if run.returncode:
        raise AssertionError(run.stderr)
    return json.loads(run.stdout)


def cite_blob(page: str) -> dict:
    m = re.search(r"data-cite='([^']*)'", page)
    return json.loads(html.unescape(m.group(1)))


class Tools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ws = Workspace().__enter__()
        cls.addClassCleanup(cls.ws.__exit__)
        extract_and_resolve(log=quiet)
        cls.out = Path(tempfile.mkdtemp(prefix="portal-tools-")) / "lei"
        cls.addClassCleanup(shutil.rmtree, cls.out.parent, True)
        cls.c = portal.build(paths.DB_PATH, AS_OF, cls.out)

    def page(self, slug: str, key: str) -> str:
        return (self.out / slug / f"{key}.html").read_text(encoding="utf-8")

    # ---- citation ----------------------------------------------------------------------------

    def test_citation_of_an_article_and_its_units(self):
        # Código do Trabalho, art. 463.º, n.º 1, alínea e): the unit art. 463.º, n.º 2 cites.
        self.assertEqual(tools.citation(self.c, "pt/lei/7/2009#b1/art-463"), "artigo 463.º do Código do Trabalho")
        self.assertEqual(tools.citation(self.c, "pt/lei/7/2009#b1/art-463/n-1/al-e"), "artigo 463.º, n.º 1, alínea e), do Código do Trabalho")
        self.assertEqual(tools.citation(self.c, "pt/dec-lei/47344/1966#b1/art-2192/n-3"), "artigo 2192.º, n.º 3, do Código Civil")
        self.assertEqual(tools.citation(self.c, "pt/dec-lei/47344/1966#b1/art-1937/al-d"), "artigo 1937.º, alínea d), do Código Civil")

    def test_citation_with_the_wording(self):
        # Art. 2192.º CC was last worded by Lei n.º 49/2018 (published 14 Aug 2018), which repealed its n.º 3.
        self.assertEqual(
            tools.citation(self.c, "pt/dec-lei/47344/1966#b1/art-2192", with_wording=True),
            "artigo 2192.º do Código Civil, na redação dada pela Lei n.º 49/2018, de 14 de agosto",
        )
        self.assertIn("pelo Decreto-Lei n.º 227/94, de 8 de setembro", tools.citation(self.c, "pt/dec-lei/47344/1966#b1/art-1937", True))
        # The wording is the article's: a unit says so.
        self.assertEqual(
            tools.citation(self.c, "pt/dec-lei/47344/1966#b1/art-2192/n-1", True),
            "artigo 2192.º, n.º 1, do Código Civil, na redação dada ao artigo pela Lei n.º 49/2018, de 14 de agosto",
        )
        self.assertEqual(tools.citation(self.c, "pt/lei/7/2009#b1/art-463/n-1", True), "artigo 463.º, n.º 1, do Código do Trabalho")

    def test_act_designations(self):
        self.assertEqual(tools.act_designation("Decreto-Lei n.º 47344", "1966-11-25"), "Decreto-Lei n.º 47344, de 25 de novembro de 1966")
        self.assertEqual(tools.act_designation("Decreto-Lei n.º 48/95", "1995-03-15"), "Decreto-Lei n.º 48/95, de 15 de março")
        self.assertEqual(tools.act_designation("Lei n.º 82-E/2014", "2014-12-31"), "Lei n.º 82-E/2014, de 31 de dezembro")
        self.assertEqual(tools.of("Constituição da República Portuguesa"), "da Constituição da República Portuguesa")
        self.assertEqual(tools.of("Decreto-Lei n.º 47344"), "do Decreto-Lei n.º 47344")
        self.assertEqual(tools.by("Lei n.º 13/2019"), "pela Lei n.º 13/2019")

    def test_toolbar_data_on_article_pages(self):
        text = self.page("ct", "463")
        data = cite_blob(text)
        self.assertEqual((data["art"], data["of"], data["key"], data["code"]), ("artigo 463.º", "do Código do Trabalho", "463", "ct"))
        self.assertEqual((data["units"]["n-1"], data["units"]["n-1-al-e"]), ("n.º 1", "alínea e)"))
        for anchor in data["units"]:
            self.assertIn(f'id="{anchor}"', text)
        self.assertIn("pt/lei/7/2009#b1/art-463</code>", text)
        self.assertIn('href="../pasta.html"', text)

    def test_toolbar_escapes_the_data(self):
        article = dict(self.c.provisions["pt/lei/7/2009#b1/art-463"], epigrafe="<b>Fim' & \"x\"</b>")
        out = tools.toolbar(self.c, article, "../")
        self.assertNotIn("<b>", out)
        self.assertEqual(cite_blob(out)["epi"], "<b>Fim' & \"x\"</b>")

    # ---- pages and data ----------------------------------------------------------------------

    def test_pages_and_scripts(self):
        search = (self.out / "pesquisa.html").read_text(encoding="utf-8")
        self.assertIn('id="ft-q"', search)
        self.assertIn("assets/search-text.js", search)
        self.assertIn('<option value="ct">Código do Trabalho</option>', search)
        self.assertIn('id="pasta-list"', (self.out / "pasta.html").read_text(encoding="utf-8"))
        article = self.page("cc", "1937")
        self.assertIn('href="../pesquisa.html">Pesquisar</a>', article)
        for name in ("dossier.js", "cite.js", "palette.js"):
            self.assertIn(f"assets/{name}", article)
        self.assertLess(article.index("dossier.js"), article.index("cite.js"))
        for page in ("index.html", "verificar.html", "cc/index.html", "pasta.html"):
            self.assertIn("assets/palette.js", (self.out / page).read_text(encoding="utf-8"), page)
        self.assertNotIn("search-text.js", article)
        for name in ("search-text.js", "cite.js", "dossier.js", "palette.js"):
            self.assertTrue((self.out / "assets" / name).exists())
        self.assertIn(".pal-back", (self.out / "assets/style.css").read_text(encoding="utf-8"))

    def test_palette_pages(self):
        pages = json.loads((self.out / "data/palette.json").read_text(encoding="utf-8"))["pages"]
        hrefs = [p[0] for p in pages]
        for href in ("index.html", "pesquisa.html", "pasta.html", "verificar.html", "rever.html"):
            self.assertIn(href, hrefs)
            self.assertTrue((self.out / href).exists(), href)
        self.assertEqual(len(hrefs), len(set(hrefs)))
        self.assertFalse(any("<" in p[1] for p in pages))

    def test_text_index(self):
        data = json.loads((self.out / "data/text/cc.json").read_text(encoding="utf-8"))
        articles = self.c.articles["pt/dec-lei/47344/1966"]
        self.assertEqual([d[0] for d in data["docs"]], [portal.article_key(self.c.by_slug["cc"], a["id"]) for a in articles])
        for doc, article in zip(data["docs"], articles):
            # The indexed text is the text the page shows, unchanged.
            self.assertEqual(doc[5], portal.plain(article["text"] or ""))
            page = self.page("cc", doc[0])
            for _, anchor in doc[6]:
                if anchor:
                    self.assertIn(f'id="{anchor}"', page)
        # Each word's list of articles, rebuilt from the gaps, holds exactly the articles with it.
        for word in ("legado", "tutor", "renda"):
            at, ids = 0, []
            for gap in data["index"].get(word, []):
                at += gap
                ids.append(at)
            want = [i for i, d in enumerate(data["docs"]) if word in tools.tokens(d[2] + " " + d[5])]
            self.assertEqual(ids, want, word)
        # Art. 1937.º d) starts at "d)": a hit there links to #al-d.
        doc = next(d for d in data["docs"] if d[0] == "1937")
        at = doc[5].index("d) ")
        anchor = [a for pos, a in doc[6] if pos <= at][-1]
        self.assertEqual(anchor, "al-d")

    def test_folding_of_old_spelling_and_accents(self):
        for old, new in (("Acção", "ação"), ("efectivo", "efetivo"), ("excepção", "exceção"), ("adopção", "adoção"), ("actos", "atos"), ("direcção", "direção")):
            self.assertEqual(tools.norm(old), tools.norm(new), old)
        for a, b in (("apto", "ato"), ("rapto", "rato")):
            self.assertNotEqual(tools.norm(a), tools.norm(b))

    # ---- browser code ------------------------------------------------------------------------

    @unittest.skipUnless(NODE, "node is not installed")
    def test_browser_normalisation_matches_the_build(self):
        texts = ["Acção executiva, ÓPTIMO, excepção, adopção, efectivo; apto e rapto.", *(d[5] for d in json.loads((self.out / "data/text/ct.json").read_text(encoding="utf-8"))["docs"][:4])]
        out = node(f"""
        await import({json.dumps((PORTAL / 'assets/search-text.js').as_uri())});
        const T = globalThis.portalText;
        const texts = {json.dumps(texts, ensure_ascii=False)};
        console.log(JSON.stringify(texts.map((t) => {{
          const m = T.normMap(t);
          // Every character of the normalised text comes from the character the map names.
          const ok = [...m.text].every((ch, i) => T.norm(t[m.pos[i]]).includes(ch));
          return [T.norm(t), m.text === T.norm(t), ok];
        }})));
        """)
        for text, (normed, same, mapped) in zip(texts, out):
            self.assertEqual(normed, tools.norm(text))
            self.assertTrue(same and mapped, text[:60])

    @unittest.skipUnless(NODE, "node is not installed")
    def test_browser_search(self):
        files = {s: json.loads((self.out / f"data/text/{s}.json").read_text(encoding="utf-8")) for s in self.c.slugs}
        queries = {
            # CT art. 463.º says "regime de protecção": the phrase in today's spelling finds it.
            '"regime de proteção previsto"': None,
            "renda": None,
            "rendas": None,
            "legado": None,
            "LEGÁDO": None,
            "arrend*": None,
            "tutor": None,
        }
        out = node(f"""
        await import({json.dumps((PORTAL / 'assets/search-text.js').as_uri())});
        const T = globalThis.portalText;
        const ix = Object.values({json.dumps(files, ensure_ascii=False)}).map(T.prepare);
        const qs = {json.dumps(list(queries), ensure_ascii=False)};
        const run = (q, o) => {{ const r = T.search(ix, q, o); return r.hits.map((h) => h.doc.code + '/' + h.doc.key); }};
        const res = Object.fromEntries(qs.map((q) => [q, run(q)]));
        res.inForce = run('legado', {{ inForce: true }});
        const r = T.search(ix, 'legado');
        res.snip = r.hits.length ? T.snippet(r.hits[0].doc, r.terms, (s) => s.replace(/</g, '&lt;')).html : '';
        // A phrase with no word of two letters searches every article for it.
        res.short = run('"n.º 1"');
        res.dot = run('"a"').length > 0;
        res.label = T.unitLabel('n-2-al-a');
        res.label2 = T.unitLabel('n-3-al-c-item-1');
        console.log(JSON.stringify(res));
        """)
        docs = {f"{s}/{d[0]}": d for s, f in files.items() for d in f["docs"]}

        def has(key, words):
            return all(w in tools.norm(docs[key][2] + " " + docs[key][5]) for w in words)

        for q in ("renda", "legado", "tutor"):
            want = {k for k in docs if re.search(rf"(?<![a-z0-9]){q}s?(?![a-z0-9])", tools.norm(docs[k][2] + " " + docs[k][5]))}
            self.assertEqual(set(out[q]), want, q)
        self.assertEqual(out["rendas"], out["renda"])
        self.assertEqual(out["LEGÁDO"], out["legado"])
        self.assertTrue(all(has(k, ["arrend"]) for k in out["arrend*"]) and out["arrend*"])
        phrase = out['"regime de proteção previsto"']
        self.assertIn("ct/463", phrase)
        for k in phrase:
            self.assertIn(tools.norm("regime de proteção previsto"), re.sub(r"\s+", " ", tools.norm(docs[k][5])))
        self.assertTrue(set(out["inForce"]) <= set(out["legado"]))
        self.assertTrue(all(docs[k][3] == "in_force" for k in out["inForce"]))
        self.assertRegex(out["snip"].lower(), r"<mark>legados?</mark>")
        want = {k for k in docs if re.search(r"(?<![a-z0-9])n\.º\s+1(?![a-z0-9])", tools.norm(docs[k][2] + " " + docs[k][5]))}
        self.assertTrue(want)
        self.assertEqual(set(out["short"]), want)
        self.assertTrue(out["dot"])
        self.assertEqual(out["label"], "n.º 2, alínea a)")
        self.assertEqual(out["label2"], "n.º 3, alínea c), n.º 1)")

    @unittest.skipUnless(NODE, "node is not installed")
    def test_browser_citation_matches_the_build(self):
        cases = {}
        for slug in self.c.slugs:
            for a in self.c.articles[self.c.by_slug[slug]["id"]]:
                page = self.page(slug, portal.article_key(self.c.by_slug[slug], a["id"]))
                want = {"": tools.citation(self.c, a["id"]), "+": tools.citation(self.c, a["id"], True)}
                for u in self.c.units.get(a["id"], []):
                    want[portal.unit_anchor(u["id"], a["id"])] = tools.citation(self.c, u["id"])
                    want["+" + portal.unit_anchor(u["id"], a["id"])] = tools.citation(self.c, u["id"], True)
                cases[a["id"]] = [cite_blob(page), want]
        out = node(f"""
        import {{ readFileSync }} from 'node:fs';
        const src = readFileSync({json.dumps(str(PORTAL / 'assets/cite.js'))}, 'utf8');
        const cases = {json.dumps(cases, ensure_ascii=False)};
        const stub = () => ({{ addEventListener() {{}}, setAttribute() {{}}, appendChild() {{}}, querySelector: () => null, querySelectorAll: () => [], dataset: {{}}, style: {{}}, checked: false }});
        const got = {{}};
        for (const [id, [data, want]] of Object.entries(cases)) {{
          const bar = {{ ...stub(), dataset: {{ cite: JSON.stringify(data) }}, querySelector: () => stub() }};
          globalThis.document = {{ querySelector: (s) => (s === '[data-cite]' ? bar : null), createElement: stub, body: stub() }};
          globalThis.window = globalThis;
          globalThis.addEventListener = () => {{}};
          globalThis.portalPasta = {{ has: () => false }};
          globalThis.localStorage = {{ getItem: () => null }};
          (0, eval)(src);
          got[id] = Object.fromEntries(Object.keys(want).map((a) => [a, a.startsWith('+') ? window.portalCite.cite(a.slice(1), true) : window.portalCite.cite(a)]));
        }}
        console.log(JSON.stringify(got));
        """)
        for aid, (_data, want) in cases.items():
            self.assertEqual(out[aid], want, aid)

    @unittest.skipUnless(NODE, "node is not installed")
    def test_browser_palette(self):
        out = node(f"""
        import {{ readFileSync }} from 'node:fs';
        {self.browser_prelude(outside=True)}
        (0, eval)(readFileSync({json.dumps(str(PORTAL / 'assets/palette.js'))}, 'utf8'));
        await window.portalPalette.load();
        const R = (q) => window.portalPalette.results(q).map((r) => r.kind + ' ' + r.href);
        console.log(JSON.stringify({{ a: R('463 ct'), b: R('art. 1937.º do Código Civil'), c: R(''), d: R('trabalho'), e: R('legado'), f: R('pasta'), g: R('9999 cc'), h: R('art. 9 NRAU') }}));
        """)
        self.assertEqual(out["a"], ["CT /lei/ct/463.html"])
        self.assertEqual(out["b"][0], "CC /lei/cc/1937.html")
        self.assertIn("Página /lei/pesquisa.html", out["c"])
        self.assertIn("Código /lei/ct/index.html", out["c"])
        self.assertIn("Código /lei/ct/index.html", out["d"])
        self.assertEqual(out["e"][-1], "Texto /lei/pesquisa.html?q=legado")
        self.assertIn("Página /lei/pasta.html", out["f"])
        self.assertEqual(out["g"], ["Texto /lei/pesquisa.html?q=9999&c=cc"])
        # The palette reads queries with the top bar's parser: an act outside the codes goes to Diplomas.
        self.assertEqual(out["h"], ["Diplomas /lei/diplomas.html?q=Lei+n.%C2%BA+6%2F2006"])

    def browser_prelude(self, outside: bool = False) -> str:
        """Just enough of a page for app.js (the shared query parser) and palette.js under node.
        The fixture has no DRE catalog; with `outside`, data/outside.json is built from a few
        real catalog rows, as tools.outside_acts reads them."""
        if outside:
            rows = [
                {"tipo": "lei", "numero": "6/2006", "designacao": "Novo Regime do Arrendamento Urbano - NRAU"},
                {"tipo": "decreto-lei", "numero": "262/86", "designacao": "Código das Sociedades Comerciais - CSC"},
                {"tipo": "decreto-lei", "numero": "131/95", "designacao": "Código do Registo Civil - CRC"},
                {"tipo": "decreto-lei", "numero": "403/86", "designacao": "Código do Registo Comercial - CRC"},
                {"tipo": "decreto-lei", "numero": "47344", "designacao": "Código Civil - CC"},
            ]
            fake = type("C", (), {"catalog": {str(i): r for i, r in enumerate(rows)}, "slugs": self.c.slugs, "by_slug": self.c.by_slug})()
            (self.out / "data" / "outside.json").write_text(json.dumps({"acts": tools.outside_acts(fake)}, ensure_ascii=False), encoding="utf-8")
        return f"""
        const data = {json.dumps(str(self.out / 'data'))};
        const none = () => [];
        globalThis.document = {{ querySelector: (s) => (s.startsWith('meta') ? {{ content: '/lei/' }} : null), querySelectorAll: none, addEventListener() {{}}, createElement: () => ({{}}) }};
        globalThis.window = globalThis;
        globalThis.location = {{ search: '', href: 'https://example.org/lei/' }};
        globalThis.navigator ??= {{ platform: '', userAgent: 'node' }};  // Node has no navigator before 21; palette.js reads it
        globalThis.addEventListener = () => {{}};
        globalThis.fetch = async (url) => {{
          const path = data + '/' + url.split('/data/')[1];
          try {{ const text = readFileSync(path, 'utf8'); return {{ ok: true, json: async () => JSON.parse(text) }}; }}
          catch (_) {{ return {{ ok: false, json: async () => ({{}}) }}; }}
        }};
        (0, eval)(readFileSync({json.dumps(str(PORTAL / 'assets/app.js'))}, 'utf8'));
        """

    @unittest.skipUnless(NODE, "node is not installed")
    def test_top_bar_query(self):
        # A lawyer's tests: an act outside the codes never lands on a code article with the same
        # number; words that match no heading go to the full-text search.
        queries = ["art. 9 NRAU", "artigo 5.º do Código das Sociedades Comerciais", "Lei n.º 6/2006", "DL 160/2006",
                   "resolução arrendamento senhorio", "art. 1937 CC", "463 do código do trabalho", "artigo 285.º da Lei n.º 7/2009",
                   "arrendamento cc", "cc", "Código do Registo Civil"]
        out = node(f"""
        import {{ readFileSync }} from 'node:fs';
        {self.browser_prelude(outside=True)}
        const Q = window.portalQuery;
        await Q.load();
        const qs = {json.dumps(queries, ensure_ascii=False)};
        console.log(JSON.stringify(qs.map((q) => {{ const p = Q.parse(q); const hits = Q.articles(p); return [...Q.extras(p, hits).filter((x) => x.kind === 'outside'), ...hits.map((r) => ({{ kind: 'article', href: Q.articleHref(r) }})), ...Q.extras(p, hits).filter((x) => x.kind !== 'outside')].map((x) => x.kind + ' ' + decodeURIComponent(x.href)); }})));
        """)
        got = dict(zip(queries, out))
        self.assertEqual(got["art. 9 NRAU"], ["outside /lei/diplomas.html?q=Lei+n.º+6/2006"])
        self.assertEqual(got["artigo 5.º do Código das Sociedades Comerciais"], ["outside /lei/diplomas.html?q=Decreto-Lei+n.º+262/86"])
        self.assertEqual(got["Lei n.º 6/2006"], ["outside /lei/diplomas.html?q=Lei+n.º+6/2006"])
        self.assertEqual(got["DL 160/2006"], ["outside /lei/diplomas.html?q=DL+160/2006"])
        self.assertEqual(got["resolução arrendamento senhorio"], ["text /lei/pesquisa.html?q=resolução+arrendamento+senhorio"])
        self.assertEqual(got["art. 1937 CC"], ["article /lei/cc/1937.html"])
        self.assertEqual(got["463 do código do trabalho"], ["article /lei/ct/463.html"])
        # The code's own instrument named by number is the code.
        self.assertEqual(got["artigo 285.º da Lei n.º 7/2009"], ["article /lei/ct/285.html"])
        self.assertEqual(got["arrendamento cc"][-1], "text /lei/pesquisa.html?q=arrendamento&c=cc")
        self.assertEqual(got["cc"], ["code /lei/cc/index.html"])
        self.assertEqual(got["Código do Registo Civil"], ["outside /lei/diplomas.html?q=CRC"])

    @unittest.skipUnless(NODE, "node is not installed")
    def test_folder_as_text(self):
        out = node(f"""
        import {{ readFileSync }} from 'node:fs';
        const store = {{}};
        globalThis.localStorage = {{ getItem: (k) => store[k] ?? null, setItem: (k, v) => {{ store[k] = String(v); }} }};
        globalThis.document = {{ querySelector: (s) => (s.startsWith('meta') ? {{ content: '' }} : null) }};
        globalThis.window = globalThis;
        globalThis.location = {{ href: 'https://example.org/lei/pasta.html' }};
        globalThis.dispatchEvent = () => {{}};
        globalThis.CustomEvent = class {{}};
        (0, eval)(readFileSync({json.dumps(str(PORTAL / 'assets/dossier.js'))}, 'utf8'));
        const P = window.portalPasta;
        P.add({{ id: 'a', cite: 'artigo 463.º, n.º 1, alínea e), do Código do Trabalho', epi: 'Conceito', text: 'e) O exercício de cargo', href: 'ct/463.html#n-1-al-e', asOf: '2026-12-10' }});
        P.add({{ id: 'b', cite: 'artigo 1937.º do Código Civil', text: 'Texto', href: 'cc/1937.html', asOf: '2025-01-02' }});
        const again = P.add({{ id: 'a', cite: 'x' }});
        P.update('a', {{ note: 'ver também o 464.º' }});
        P.move('b', -1);
        const before = P.read().map((i) => i.id);
        // What another page of the same origin may have written: a script link, another site, no citation.
        const kept = JSON.parse(store['portugalean.pasta.v1']);
        store['portugalean.pasta.v1'] = JSON.stringify([...kept, {{ id: 'x', cite: 'c', href: 'javascript:alert(1)' }}, {{ id: 'y', cite: 'c', href: 'https://evil.example/cc/1.html' }}, {{ id: 'z', href: 'cc/1.html' }}, null, 'str']);
        const evil = P.add({{ id: 'w', cite: 'c', href: 'javascript:alert(1)//.html' }});
        console.log(JSON.stringify({{ again, evil, before, ids: P.read().map((i) => i.id), text: P.asText(P.read(), '10 de dezembro de 2026') }}));
        """)
        self.assertFalse(out["again"])
        self.assertFalse(out["evil"])
        self.assertEqual(out["before"], ["b", "a"])
        self.assertEqual(out["ids"], ["b", "a"])
        self.assertEqual(out["text"].split("\n\n")[2].strip(), "2. Artigo 463.º, n.º 1, alínea e), do Código do Trabalho\n(Conceito)\n«e) O exercício de cargo»\nNota: ver também o 464.º\nhttps://example.org/lei/ct/463.html#n-1-al-e")
        self.assertIn("https://example.org/lei/cc/1937.html (texto de 2 de janeiro de 2025)", out["text"])
        self.assertIn("versão de 10 de dezembro de 2026", out["text"])


@unittest.skipUnless((REAL_ROOT / "build" / "ptlaw.sqlite").exists(), "needs `make import references`")
class ToolsOnTheCorpus(unittest.TestCase):
    """Citations that only the full corpus has."""

    @classmethod
    def setUpClass(cls):
        cls.c = portal.Corpus(REAL_ROOT / "build" / "ptlaw.sqlite", AS_OF)

    def test_citations(self):
        cases = {
            "pt/lei/41/2013#b1/art-72-A": "artigo 72.º-A do Código de Processo Civil",
            "pt/decreto-aprovacao-constituicao/1976-34520775#b0/art-13": "artigo 13.º da Constituição da República Portuguesa",
            "pt/decreto-aprovacao-constituicao/1976-34520775#b0/art-13/n-2": "artigo 13.º, n.º 2, da Constituição da República Portuguesa",
            "pt/dec-lei/47344/1966#b1/art-1083/n-2/al-a": "artigo 1083.º, n.º 2, alínea a), do Código Civil",
            # The approving decree and an annex number their articles from 1 too.
            "pt/dec-lei/47344/1966#b0/art-1": "artigo 1.º do Decreto-Lei n.º 47344, de 25 de novembro de 1966",
            "pt/dec-lei/102/2008#b2/art-1": "artigo 1.º do anexo V do Decreto-Lei n.º 102/2008, de 20 de junho",
            "pt/dec-lei/48/1995#b1/art-131": "artigo 131.º do Código Penal",
            "pt/lei/82-e/2014#b1/art-8": "artigo 8.º do Código do IRS",
            # An item inside an alínea, cited as the codes cite it ("n.º 3) da alínea b)").
            "pt/lei/2/2014#b1/art-4/n-3/al-c/item-1": "artigo 4.º, n.º 3, alínea c), n.º 1), do Código do IRC",
        }
        for pid, want in cases.items():
            self.assertEqual(tools.citation(self.c, pid), want, pid)
        self.assertEqual(
            tools.citation(self.c, "pt/dec-lei/47344/1966#b1/art-1083/n-2/al-a", True),
            "artigo 1083.º, n.º 2, alínea a), do Código Civil, na redação dada ao artigo pela Lei n.º 13/2019, de 12 de fevereiro",
        )
        self.assertEqual(
            tools.citation(self.c, "pt/dec-lei/47344/1966#b1/art-1083", True),
            "artigo 1083.º do Código Civil, na redação dada pela Lei n.º 13/2019, de 12 de fevereiro",
        )

    def test_acts_outside_the_codes(self):
        acts = {row[0]: row for row in tools.outside_acts(self.c)}
        self.assertEqual(acts["NRAU"][1], "Lei n.º 6/2006")
        self.assertEqual(acts["CSC"][1], "Decreto-Lei n.º 262/86")
        self.assertIn("Código das Sociedades Comerciais", acts["CSC"])
        # Acronyms the codes answer to are not acts outside them.
        for code in ("CC", "CPC", "CRP", "CT", "CIRC"):
            self.assertNotIn(code, acts)
        # The committed acronyms point at acts that are in DRE's catalog.
        numbers = {(r["tipo"], r["numero"]) for r in self.c.catalog.values()}
        for _acr, tipo, numero, _names in tools.OUTSIDE_EXTRA:
            self.assertIn((tipo, numero), numbers)


if __name__ == "__main__":
    unittest.main()
