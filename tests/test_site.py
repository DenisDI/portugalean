"""The contributed readings and the web pages built from the committed reports."""

import gzip
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from functools import cache
from pathlib import Path

from ptlaw import paths, schema

sys.path.insert(0, str(paths.ROOT / "scripts"))
import make_site  # noqa: E402

CONTRIBUTED = paths.DATASETS_DIR / "reviews" / "contributed"


@cache
def candidates(snapshot: str) -> set[str]:
    """Ids a reading may be about: the candidates of the whole corpus, or of the nine codes."""
    nine = json.loads((paths.REPORTS_DIR / snapshot / "report.json").read_text(encoding="utf-8"))
    known = {defect["id"] for defect in nine["defects"]}
    everything = paths.REPORTS_DIR / f"{snapshot}-all" / "report.json.gz"
    if everything.exists():
        report = json.loads(gzip.decompress(everything.read_bytes()))
        known.update(defect["id"] for defect in report["defects"])
    return known


def problems(name: str, review: dict, known: set[str]) -> list[str]:
    """Why a contributed reading cannot be accepted; empty when it can."""
    found = schema.errors(review, schema.load("contributed_review"))
    if found:
        return found
    reviewer = review["reviewer"]
    if name != f"{review['finding']}.{reviewer['github']}.json":
        found.append(f"the file must be called {review['finding']}.{reviewer['github']}.json")
    if review["finding"] not in known:
        found.append(f"{review['finding']} is not a candidate of snapshot {review['snapshot']}")
    if reviewer["kind"] == "ai_agent" and not reviewer.get("model", "").strip():
        found.append("an AI agent must name its model")
    if not review["checked_against"]:
        found.append("no act was read: checked_against is empty")
    if len(review["note"].strip()) < 40:
        found.append("the note does not say what was read")
    return found


class Contributed(unittest.TestCase):
    GOOD = {
        "finding": "F-9ed284142f", "snapshot": "2026-12-10", "verdict": "confirmed",
        "note": "Código do Trabalho art. 463.º n.º 3 cites 'alínea e) do número anterior'; n.º 2 has no alíneas, the alínea is in n.º 1.",
        "reviewer": {"github": "someone", "kind": "lawyer", "name": "Someone"},
        "date": "2026-12-11", "checked_against": ["https://diariodarepublica.pt/dr/detalhe/lei/7-2009-602073"],
    }  # fmt: skip

    def test_what_a_reading_must_carry(self):
        known = candidates("2026-12-10")
        self.assertEqual(problems("F-9ed284142f.someone.json", self.GOOD, known), [])
        self.assertTrue(problems("F-9ed284142f.other.json", self.GOOD, known))
        for change in (
            {"finding": "F-0000000000"},  # not a candidate
            {"checked_against": []},
            {"checked_against": ["https://example.org/lei"]},  # not the Diário da República
            {"note": "looks right"},
            {"verdict": "true"},
            {"reviewer": {"github": "someone", "kind": "ai_agent"}},  # an agent that does not say which model
        ):
            review = {**self.GOOD, **change}
            self.assertTrue(problems(f"{review['finding']}.someone.json", review, known), change)

    def test_every_contributed_reading_is_acceptable(self):
        for path in sorted(CONTRIBUTED.glob("*/*.json")):
            review = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(path.parent.name, review.get("snapshot"), path)
            self.assertEqual(problems(path.name, review, candidates(path.parent.name)), [], path)


class Progress(unittest.TestCase):
    def test_the_bar_is_full_or_empty_only_when_the_reading_is(self):
        self.assertEqual(make_site.progress_bar(0, 2627), "░" * 30)
        self.assertEqual(make_site.progress_bar(2627, 2627), "█" * 30)
        self.assertEqual(make_site.progress_bar(1, 2627), "█" + "░" * 29)
        self.assertEqual(make_site.progress_bar(2626, 2627), "█" * 29 + "░")
        self.assertEqual(make_site.progress_bar(736, 2627), "█" * 8 + "░" * 22)

    def test_the_line_counts_who_read(self):
        candidates = [{"r": []}, {"r": [["ai", "confirmed", "a model"]]}, {"r": [["ai", "rejected", "a model"], ["lawyer", "rejected", "Someone"]]}, {"r": []}]
        line = make_site.readme_progress(candidates)
        self.assertIn("**50% read.** 2 of the 4 ", line)
        self.assertIn("2 by AI agents, 1 by people.", line)

    def test_only_what_is_between_the_marks_is_rewritten(self):
        start, end = make_site.PROGRESS_MARKS
        with tempfile.TemporaryDirectory() as tmp:
            readme = Path(tmp) / "README.md"
            readme.write_text(f"# title\n\n{start}\nold\n{end}\n\nThe rest.\n", encoding="utf-8")
            make_site.write_progress(readme, "new")
            self.assertEqual(readme.read_text(encoding="utf-8"), f"# title\n\n{start}\nnew\n{end}\n\nThe rest.\n")
            readme.write_text("# title\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                make_site.write_progress(readme, "new")

    def test_the_readme_has_the_marks(self):
        readme = (paths.ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual([readme.count(mark) for mark in make_site.PROGRESS_MARKS], [1, 1])


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Board(unittest.TestCase):
    def run_board(self, checks: str, fragment: str = "", setup: str = ""):
        # Exercise the shipped handlers with a small board independent of the current snapshot.
        script = r"""
        const assert = require('node:assert/strict');
        const REVIEW = '', fields = {};
        const summary = {focus() { document.activeElement = this; }};
        const document = {
          getElementById: id => fields[id] ??= {
            value: id === 'state' ? 'open' : '', open: id === 'cited',
            focus() { document.activeElement = this; },
            addEventListener(type, fn) { this['on' + type] = fn; },
            insertAdjacentHTML(where, html) { this.innerHTML += html; },
            querySelector: selector => selector === 'summary' ? summary : null,
          }
        };
        const instruments = [['Lei n.º 7/2009', 'Código do Trabalho', '', 0],
                             ['Lei n.º 67/98', 'Lei da Protecção de Dados Pessoais', '', 1]];
        const candidate = (i, s, t) => ({i, s, t, k: 0, c: '', q: '', w: '', r: []});
        const candidates = [candidate('F-local', 0, -1), candidate('F-other', 1, 0),
          ...Array.from({length: 31}, (_, i) => candidate('F-row-' + i, 0, 1))];
        candidates[1].r = [['ai', 'confirmed', '']];
        candidates[1].k = 1;
        const window = {CANDIDATES: {instruments, candidates}};
        const input = (id, value) => { get(id).value = value; get(id).oninput(); };
        const optionIds = () => [...get('options').innerHTML.matchAll(/value="([0-9]+)"/g)].map(m => m[1]);
        const choose = value => {
          assert.ok(!value || optionIds().includes(value), 'unavailable act ' + value);
          get('acts').onchange({target: {value, matches: () => false}});
        };
        const cards = () => [...get('list').innerHTML.matchAll(/<code>([^<]+)<\/code>/g)].map(m => m[1]);
        """
        script += setup + f"const location = {{hash: {json.dumps(fragment)}}};\n" + make_site.BOARD_JS + checks
        result = subprocess.run(["node", "-"], input=script, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_internal_and_external_references_share_the_same_target(self):
        self.run_board("""
        choose('0');
        assert.deepEqual(cards(), ['F-local']);
        input('state', '');
        assert.deepEqual(cards(), ['F-local', 'F-other']);
        input('scope', 'other');
        assert.deepEqual(cards(), ['F-other']);
        input('search', 'F-row-');
        assert.deepEqual(cards(), []);
        assert.equal(get('chosen').textContent, 'Lei n.º 7/2009 (0)');
        assert.ok(get('retained').innerHTML.includes('value="0" checked'));
        input('search', '');
        assert.deepEqual(cards(), ['F-other']);
        """)

    def test_counts_follow_other_filters_but_not_the_selected_act(self):
        self.run_board("""
        const totals = () => [...get('options').innerHTML.matchAll(/<b>([0-9]+)</g)].map(m => Number(m[1]));
        choose('0');
        input('state', '');
        assert.deepEqual(totals(), [31, 2]);
        input('kind', '0');
        assert.deepEqual(totals(), [31, 1]);
        get('dead').checked = true;
        get('dead').oninput();
        assert.deepEqual(totals(), [1]);
        assert.deepEqual(cards(), ['F-local']);
        """)

    def test_act_search_narrows_choices_and_selection_resets_pagination(self):
        self.run_board(r"""
        get('more').onclick();
        assert.equal(cards().length, 32);
        input('act-search', 'codigo TRABALHO');
        assert.match(get('options').innerHTML, /7\/2009/);
        assert.doesNotMatch(get('options').innerHTML, /67\/98/);
        assert.equal(cards().length, 32);
        input('act-search', '67/98');
        assert.match(get('options').innerHTML, /67\/98/);
        choose('1');
        assert.equal(cards().length, 30);
        assert.equal(get('more').hidden, false);
        get('more').onclick();
        assert.equal(cards().at(-1), 'F-row-30');
        assert.equal(get('more').hidden, true);
        choose('');
        assert.equal(cards()[0], 'F-local');
        """)

    def test_search_accepts_portuguese_variants_without_rewriting_the_title(self):
        self.run_board("""
        for (const term of ['Lei nº 67/98', 'Lei n.º 67/98', 'Proteção de dados', 'proteccao de dados']) {
          input('act-search', term);
          assert.ok(get('options').innerHTML.includes('Lei da Protecção de Dados Pessoais'), term);
        }
        choose('1');
        input('act-search', 'trabalho');
        assert.ok(get('retained').innerHTML.includes('value="1" checked'));
        assert.ok(get('retained').innerHTML.includes('Seleção atual'));
        assert.ok(!get('options').innerHTML.includes('67/98'));
        assert.equal(cards()[0], 'F-row-0');
        choose('0');
        assert.equal(get('retained').innerHTML, '');
        assert.deepEqual(cards(), ['F-local']);
        """)

    def test_act_search_keeps_partial_words_and_the_preposition_no(self):
        self.run_board("""
        for (const term of ['Protec', 'Protecç', 'Protecçã', 'Protecção', 'Lei n.', 'Lei n.º', 'Lei n.º 6']) {
          input('act-search', term);
          assert.ok(optionIds().includes('1'), term);
        }
        input('act-search', 'Lei no 2009');
        assert.deepEqual(optionIds(), []);
        input('act-search', 'Lei n.o 7/2009');
        assert.deepEqual(optionIds(), ['0']);
        """)

    def test_base_number_precedes_substrings_but_not_the_full_number(self):
        self.run_board("""
        input('act-search', '6/2015');
        assert.deepEqual(optionIds(), ['2', '0', '1']);
        input('act-search', '6/2015/A');
        assert.deepEqual(optionIds(), ['0']);
        """, setup="""
        instruments[0][0] = 'Decreto Legislativo Regional n.º 6/2015/A';
        instruments[1][0] = 'Lei n.º 26/2015';
        instruments.push(['Lei n.º 6/2015', '', '', 0]);
        candidates.push(candidate('F-exact', 0, 2));
        """)

    def test_only_act_search_resets_the_open_list_and_close_discards_options(self):
        self.run_board("""
        get('options').scrollTop = 100;
        input('state', '');
        assert.equal(get('options').scrollTop, 100);
        input('act-search', '7/2009');
        assert.equal(get('options').scrollTop, 0);
        choose('0');
        input('act-search', '67/98');
        get('cited').open = false;
        get('cited').ontoggle();
        assert.equal(get('options').innerHTML, '');
        assert.equal(get('retained').innerHTML, '');
        assert.equal(get('no-acts').hidden, true);
        get('cited').open = true;
        get('cited').ontoggle();
        assert.deepEqual(optionIds(), ['1', '0']);
        assert.deepEqual(cards(), ['F-local', 'F-other']);
        """)

    def test_exact_act_number_precedes_more_frequent_partial_matches(self):
        self.run_board("""
        input('act-search', '7/2009');
        assert.deepEqual(optionIds(), ['0', '1']);
        input('act-search', '2009 7/2009');
        assert.deepEqual(optionIds(), ['0', '1']);
        """, setup="instruments[1][0] = 'Decreto-Lei n.º 317/2009';")

    def test_clear_act_keeps_the_other_filters(self):
        self.run_board("""
        input('act-search', '7/2009');
        choose('0');
        input('scope', 'other');
        assert.deepEqual(cards(), []);
        assert.equal(get('clear-act').hidden, false);
        get('clear-act').onclick();
        assert.equal(get('clear-act').hidden, true);
        assert.equal(get('act-search').value, '');
        assert.equal(get('all-acts').checked, true);
        assert.equal(document.activeElement, summary);
        assert.equal(cards()[0], 'F-row-0');
        """)

    def test_equal_counts_use_natural_act_order(self):
        self.run_board("""
        candidates.splice(3);
        candidates.reverse();
        input('state', 'open');
        assert.deepEqual(optionIds(), ['0', '1']);
        """)

    def test_escape_preserves_selection(self):
        self.run_board("""
        choose('0');
        get('cited').onkeydown({key: 'Escape'});
        assert.equal(get('cited').open, false);
        assert.equal(document.activeElement, summary);
        assert.deepEqual(cards(), ['F-local']);
        """)

    def test_keyboard_selection_reveals_the_row_or_just_the_radio_if_too_tall(self):
        self.run_board("""
        let revealed;
        const row = {offsetHeight: 171, parentElement: {clientHeight: 256}, scrollIntoView() { revealed = this; }};
        const target = {value: '0', matches: () => true, closest: () => row, scrollIntoView() { revealed = this; }};
        get('acts').onchange({target});
        assert.equal(revealed, row);
        row.offsetHeight = 420;
        get('acts').onchange({target});
        assert.equal(revealed, target);
        """)

    def test_direct_link_includes_a_reviewed_candidate(self):
        self.run_board("assert.deepEqual(cards(), ['F-other']);", "#F-other")

    def test_a_fully_read_board_opens_on_all_and_still_allows_unread(self):
        self.run_board("""
        assert.equal(get('state').value, '');
        assert.equal(cards().length, 30);
        get('more').onclick();
        assert.equal(cards().length, candidates.length);
        assert.equal(get('more').hidden, true);
        input('state', 'open');
        assert.deepEqual(cards(), []);
        assert.equal(get('more').hidden, true);
        """, setup="for (const c of candidates) c.r = [['ai', 'confirmed', 'a model']];")

    def test_mixed_readings_appear_in_both_reviewer_filters(self):
        self.run_board("""
        input('state', 'ai');
        assert.deepEqual(cards(), ['F-other', 'F-row-0']);
        input('state', 'people');
        assert.deepEqual(cards(), ['F-local', 'F-other']);
        """, setup="""
        candidates[0].r = [['person', 'confirmed', 'A']];
        candidates[1].r.push(['lawyer', 'confirmed', 'B']);
        candidates[2].r = [['ai', 'uncertain', 'C']];
        """)

    def test_different_verdicts_pair_each_reviewer_with_their_note_and_acts(self):
        self.run_board("""
        assert.equal(get('state').value, 'open');
        choose('0');
        assert.deepEqual(cards(), ['F-local']);
        get('compare').onclick();
        assert.equal(document.activeElement, get('state'));
        assert.equal(get('state').value, 'different');
        assert.deepEqual(cards(), ['F-other']);
        assert.equal(get('chosen').textContent, 'Lei n.º 7/2009 (1)');
        const parts = get('list').innerHTML.split('<div class="reading">');
        assert.equal(parts.length, 3);
        assert.ok(parts[1].includes('confirmed') && parts[1].includes('A &amp; B'));
        assert.ok(parts[1].includes('&lt;note&gt;') && parts[1].includes('href="' + act + '"'));
        assert.ok(parts[2].includes('uncertain') && parts[2].includes('Lawyer'));
        assert.ok(parts[2].includes('Second note') && parts[2].includes('href="' + pdf + '"'));
        assert.ok(!get('list').innerHTML.includes('example.org'));
        input('search', 'F-local');
        assert.deepEqual(cards(), []);
        """, setup="""
        const act = 'https://diariodarepublica.pt/dr/detalhe/lei/7-2009-602073';
        const pdf = 'https://files.diariodarepublica.pt/1s/1985/04/08300/09750981.pdf';
        candidates[1].r = [['ai', 'confirmed', 'A & B'], ['lawyer', 'uncertain', 'Someone']];
        candidates[1].comparison = [['<note>', [act]], ['Second note', [pdf, 'https://example.org/']]];
        """)


class Site(unittest.TestCase):
    def test_only_different_verdicts_add_evidence_without_changing_the_finding(self):
        full = json.loads((paths.REPORTS_DIR / "2026-12-10" / "report.json").read_text(encoding="utf-8"))
        defect = next(d for d in full["defects"] if d["review"])
        full["defects"] = [defect]
        finding = defect["id"]
        first = make_site.verdicts(full, full["snapshot"])[finding][0]
        second = first._replace(by="Someone", tier="person", note="Another reason")
        readings = [first, second]
        data = make_site.board_data(full, {finding: readings}, {})
        agreed, = data["candidates"]
        self.assertNotIn("comparison", agreed)
        self.assertIn('id="compare" hidden', make_site.board(full, data))

        other = "uncertain" if first.verdict == "confirmed" else "confirmed"
        readings.append(first._replace(by="Another reader", verdict=other, note="An exception",
                                       checked_against=first.checked_against[:1]))
        data = make_site.board_data(full, {finding: readings}, {})
        self.assertNotIn('id="compare" hidden', make_site.board(full, data))
        different, = data["candidates"]
        self.assertEqual(different.pop("comparison"), [[r.note, r.checked_against] for r in readings])
        self.assertEqual(different.pop("r"), [[r.tier, r.verdict, r.by] for r in readings])
        agreed.pop("r")
        self.assertEqual(different, agreed)

    def test_repeal_note_and_redirect_on_the_board_are_optional(self):
        full = json.loads((paths.REPORTS_DIR / "2026-12-10" / "report.json").read_text(encoding="utf-8"))
        defect = next(d for d in full["defects"] if d["rule"] == "repealed_target")
        full["defects"] = [defect]
        defect.pop("repeal_note", None)
        defect["as_published"] = None
        old, = make_site.board_data(full, {}, {})["candidates"]
        self.assertNotIn("repeal", old)
        url = "https://diariodarepublica.pt/dr/detalhe/decreto-legislativo-regional/15-2021-166099800"
        defect["repeal_note"] = {"url": url, "cited_article": "Artigo 28.º", "article": "Artigo 3.º", "act": None, "effective_date": None}
        offline, = make_site.board_data(full, {}, {})["candidates"]
        self.assertEqual(offline["repeal"]["redirects"], [])
        clause = {"article": "Artigo 61.º", "annex": "ANEXO", "text": "Quaisquer remissões para o regime jurídico do SERAM…"}
        defect["as_published"] = {"target": [{"url": "https://other.invalid", "possible_redirects": [clause]}, {"url": url, "possible_redirects": [clause]}]}
        current, = make_site.board_data(full, {}, {})["candidates"]
        note = current.pop("repeal")
        self.assertEqual(note["redirects"], [clause])
        self.assertEqual((note["cited_article"], note["article"]), ("Artigo 28.º", "Artigo 3.º"))
        self.assertEqual(current, old)

    def test_repeal_scope_uses_the_cited_act_and_keeps_the_published_words(self):
        # DL 178/99, art. 9.º: adjacent entries both name artigo 3.º.
        other = "g) Os artigos 2.º e 3.º do Decreto-Lei n.º 214/76, de 24 de Março;"
        line = ("h) O n.º 1 do artigo 3.º do Decreto-Lei n.º 3/74, de 8 de Janeiro, com a nova redacção "
                "dada pelo artigo 1.º do Decreto-Lei n.º 58/84, de 21 de Fevereiro, para os produtos do sector vitivinícola;")
        url = "https://diariodarepublica.pt/dr/detalhe/decreto-lei/178-1999-321573"
        evidence = {"target": [{"url": url, "repeal_clauses": [other, line]}]}
        self.assertEqual(make_site.repeal_scope(evidence, "Decreto-Lei n.º 3/74"), [[url, line]])
        self.assertEqual(make_site.repeal_scope(evidence, "Decreto-Lei n.º 214/76"), [])
        self.assertEqual(make_site.repeal_scope(evidence, "Lei n.º 3/74"), [])
        self.assertEqual(make_site.repeal_scope(evidence, "Decreto-Lei n.º 58/84"), [])
        self.assertEqual(make_site.repeal_scope(None, "Decreto-Lei n.º 3/74"), [])

    def test_repeal_exception_is_evidence_even_when_it_names_another_paragraph(self):
        line = "É revogado o Decreto-Lei n.º 33/2020, de 1 de julho, com exceção do n.º 5 do artigo 2.º"
        url = "https://diariodarepublica.pt/dr/detalhe/decreto-lei/70-c-2021-169269297"
        evidence = {"target": [{"url": url, "repeal_clauses": [line]}]}
        self.assertEqual(make_site.repeal_scope(evidence, "Decreto-Lei n.º 33/2020"), [[url, line]])

    def test_pages_are_built_from_the_committed_reports(self):
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, str(paths.ROOT / "scripts" / "make_site.py"), "--out", out], check=True, capture_output=True)
            data = json.loads((Path(out) / "candidates.json").read_text(encoding="utf-8"))
            index = (Path(out) / "index.html").read_text(encoding="utf-8")
            board = (Path(out) / "quadro.html").read_text(encoding="utf-8")
        ids = [candidate["i"] for candidate in data["candidates"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), candidates(data["snapshot"]))
        nine = json.loads((paths.REPORTS_DIR / data["snapshot"] / "report.json").read_text(encoding="utf-8"))
        # The home page carries no finding of its own: the board has every one, and the findings
        # of the nine codes link their theorem in the committed Lean files.
        self.assertEqual(index.count('<article class="finding"'), 0)
        board_ids = {candidate["i"]: candidate for candidate in data["candidates"]}
        self.assertLessEqual({defect["id"] for defect in nine["defects"]}, set(board_ids))
        proved = {defect["id"] for defect in nine["defects"] if (defect["formal"] or {}).get("kernel_checked")}
        self.assertTrue(proved)
        for finding in proved:
            self.assertRegex(board_ids[finding].get("h", ""), r"/blob/main/verification/PtLaw/Data/\w+\.lean#L\d+$", finding)
            self.assertEqual(board_ids[finding]["l"], 1, finding)
        for defect in nine["defects"]:
            self.assertEqual(board_ids[defect["id"]]["v"], int(defect["classification"] == "verified_structural_defect"), defect["id"])
        # Only candidates with a project verdict or a contributed reading appear as read.
        read = {candidate["i"] for candidate in data["candidates"] if candidate["r"]}
        contributed = {path.name.split(".")[0] for path in (CONTRIBUTED / data["snapshot"]).glob("F-*.json")}
        self.assertEqual(read, {defect["id"] for defect in nine["defects"] if defect["review"]} | contributed)
        # "${...}" is the board's own JavaScript; a bare "{name[" would be Python that was never formatted.
        self.assertIsNone(re.search(r"(?<!\$)\{[a-z_]+\[", index + board), "an unformatted placeholder was written to a page")
        self.assertIn("candidates.js", board)
        # The portal is reached from the first screen and from the menu of both pages.
        self.assertEqual(index.count('href="lei/"'), 2)
        self.assertEqual(board.count('href="lei/"'), 1)


if __name__ == "__main__":
    unittest.main()
