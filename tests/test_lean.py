"""The Lean generator: keys, and (when `lake` is installed) the kernel itself."""

import json
import re
import shutil
import sqlite3
import subprocess
import unittest
from contextlib import closing
from pathlib import Path

from ptlaw import paths
from ptlaw.analysis.findings import analyze
from ptlaw.analysis.pipeline import extract_and_resolve
from ptlaw.verification.leangen import BOUND, decode, encode, generate, generate_diff, namespace, provision_key
from tests.support import Workspace, quiet


def code(key: tuple[int, ...]) -> int:
    """The same radix code as `PtLaw.Key.code` in Basic.lean."""
    total = 0
    for part in key:
        total = total * BOUND + part
    return total


class Keys(unittest.TestCase):
    def test_encode(self):
        self.assertEqual(encode(1, "1691", "1", "e"), (1, 1691, 0, 1, 5, 0, 0))
        self.assertEqual(encode(1, "10-A", "6"), (1, 10, 1, 6, 0, 0, 0))
        self.assertEqual(encode(1, "68-A", "1", "b", "iii", "subalinea"), (1, 68, 1, 1, 2, 3, 0))
        self.assertEqual(encode(1, "9", None, "a", "27", "item")[5], 1027)
        # Decreto-Lei n.º 377/80, "Artigo único", n.º 2
        self.assertEqual(encode(0, "unico", "2"), (0, 0, 0, 2, 0, 0, 0))
        self.assertEqual(decode(encode(0, "unico", "2")), "b0/art-unico/n-2")
        with self.assertRaises(ValueError):
            encode(1, "único")

    def test_ids_round_trip_and_keys_are_unique(self):
        with Workspace() as ws:
            conn = ws.db()
            ids = [row[0] for row in conn.execute("SELECT id FROM provision WHERE provenance = 'derived:text' OR kind = 'artigo'")]
            conn.close()
        keys = {}
        for provision_id in ids:
            key = provision_key(provision_id)
            self.assertIsNotNone(key, provision_id)
            self.assertEqual(decode(key), provision_id.split("#", 1)[1])
            keys.setdefault((provision_id.split("#")[0], code(key)), []).append(provision_id)
        self.assertEqual([group for group in keys.values() if len(group) > 1], [])
        self.assertGreater(len(ids), 100)

    def test_module_names(self):
        self.assertEqual(namespace("cc", "pt/dec-lei/47344/1966"), "Cc")  # the committed data keeps its names
        self.assertEqual(namespace("decreto-lei/2018-115645918", "pt/dec-lei/32/2018"), "Dec_lei_32_2018")
        self.assertEqual(namespace("lei/2008-34455475", "pt/lei/12-a/2008"), "Lei_12_a_2008")
        self.assertEqual(namespace("decreto-legislativo-regional/2020-1", "pt/declegreg/1-a/2020/m"), "Declegreg_1_a_2020_m")

    def test_containers_have_no_key(self):
        self.assertIsNone(provision_key("pt/lei/7/2009#frag-123"))

    def test_article_suffixes_with_z_round_trip(self):
        for article in ("30-Z", "11-AZ", "4-ZA", "99-ZZ"):
            self.assertEqual(decode(encode(0, article, "1", "z")), f"b0/art-{article}/n-1/al-z")

    def test_explicit_zero_cannot_stand_for_an_absent_level(self):
        # DL 15/1984, art. 2.º, has a decimal (0.0196) parsed as n.º 0.
        for local in ("art-2/n-0", "art-2/n-0/al-c", "art-0"):
            with self.subTest(local=local), self.assertRaises(ValueError):
                provision_key("pt/dec-lei/15/1984#b0/" + local)

    def test_four_letter_alineas_keep_their_level_and_spelling(self):
        # Portaria 8/2014, art. 13.º n.º 3, has a citation to alínea viii).
        for label in ("viii", "llll", "zzzz"):
            local = "b1/art-13/n-3/al-" + label
            key = provision_key("pt/port/8/2014#" + local)
            self.assertEqual(decode(key), local)
        self.assertNotEqual(encode(1, "13", "3", "viii"), encode(1, "13", "3", sub="viii"))
        with self.assertRaises(ValueError):
            encode(1, "13", "3", "zzzzz")

    def test_code_orders_units_under_their_article(self):
        article, numero, alinea, following = encode(1, "5"), encode(1, "5", "1"), encode(1, "5", "1", "a"), encode(1, "5-A")
        self.assertLess(code(article), code(numero))
        self.assertLess(code(numero), code(alinea))
        self.assertLess(code(alinea), code(following))


class Kernel(unittest.TestCase):
    """Run the resolver, generator and, when available, Lean on the same examples."""

    @classmethod
    def setUpClass(cls):
        cls.ws = Workspace().__enter__()
        cls.addClassCleanup(cls.ws.__exit__)
        with closing(cls.ws.db()) as db:
            # Portaria 193/2021, art. 1.º, in a new numbering body of the fixture.
            article = "pt/lei/7/2009#b2/art-1"
            db.execute("""
                INSERT INTO provision (id, instrument_id, article_id, kind, body, label, designation,
                                       text, ord, path, level, status, provenance, content_hash)
                VALUES (?, 'pt/lei/7/2009', ?, 'artigo', 2, 'Artigo 1.º', '1',
                        'Sem prejuízo do disposto no artigo anterior, são objeto de portaria autónoma.',
                        999, 'Artigo 1.º', 1, 'in_force', 'dre:fragment', 'fixture')
            """, (article, article))

            # Use real phrases in the temporary fixture. Padding keeps the
            # offsets of every other unit in the article intact.
            def put(local, words):
                row = db.execute("SELECT * FROM provision WHERE id LIKE ?", ("%#b1/" + local,)).fetchone()
                article = row["article_id"]
                text = db.execute("SELECT text FROM provision WHERE id=?", (article,)).fetchone()[0]
                start = row["text_start"] or 0
                end = row["text_end"] or len(text)
                if start + len(words) > end:
                    raise AssertionError(local)
                db.execute("UPDATE provision SET text=? WHERE id=?", (text[:start] + words.ljust(end - start) + text[end:], article))

            put("art-285/n-1", "1 - A autorização prevista no número anterior. Sem prejuízo do disposto na alínea anterior. ")
            put("art-285/n-14", "14 - O cartão eletrónico previsto no número seguinte. ")
            put("art-285/n-8/al-a", "a) Antes de decorrido o prazo mencionado na alínea anterior. ")
            put("art-285/n-11/al-a", "a) Os municípios abrangidos;\nTenham sido abrangidas pela alínea anterior. ")
            put("art-334", "O prazo referido no número anterior. ")
            put("art-248/n-1", "1 - O financiamento referido na alínea anterior. ")
            # DL 31/2006, art. 12.º-G: the second número starts on the same line.
            put("art-462/n-1", "1 - A informação. 2 - A documentação prevista no número anterior. ")
            # Lei 2/1999, art. 17.º: the next issue of a publication.
            put("art-1531/n-2", "2. No primeiro número subsequente à sua ratificação. ")
            # Portaria 1445-A/1995, art. 186.º: numbering missed by the splitter.
            put("art-2194", "- 1 - Os distintivos. 2 - As platinas referidas no número anterior. ")
            # Unmarked paragraphs and old-style § labels may supply an antecedent.
            put("art-498/n-1", "1 - A especificação.\nA aplicação do disposto no número anterior. ")
            put("art-730", "O curso referido no número seguinte.<br/>§ 1.º A aprovação no curso a que se refere o número anterior. ")
            db.commit()
        extract_and_resolve(log=quiet)
        cls.manifest = generate(log=quiet)

    def proof(self, local, quote):
        ref = self.ws.reference(local, quote)
        self.assertEqual(ref["status"], "target_missing")
        return self.manifest["findings"].get(ref["uid"], {}).get("source_key")

    def test_bounds_in_the_citing_article(self):
        self.assertEqual(self.proof("b2/art-1", "artigo anterior"), [2, 1, 0, 0, 0, 0, 0])
        self.assertEqual(self.proof("b1/art-285/n-1", "número anterior"), [1, 285, 0, 1, 0, 0, 0])
        self.assertEqual(self.proof("b1/art-285/n-14", "número seguinte"), [1, 285, 0, 14, 0, 0, 0])
        self.assertEqual(self.proof("b1/art-285/n-8/al-a", "alínea anterior"), [1, 285, 0, 8, 1, 0, 0])
        first = self.ws.reference("b1/art-285/n-1", "número anterior")["uid"]
        self.assertEqual(self.manifest["findings"][first]["theorem"], f"PtLaw.Data.Ct.no_previous_numero_{first}")
        self.assertNotIn(first, [r["uid"] for r in self.manifest["not_encoded"]])
        resolved = self.ws.reference("b1/art-285/n-2", "número anterior")
        self.assertEqual(resolved["status"], "resolved")
        self.assertNotIn(resolved["uid"], self.manifest["findings"])

    def test_the_entire_article_must_lack_the_level(self):
        self.assertEqual(self.proof("b1/art-334", "número anterior"), [1, 334, 0, 0, 0, 0, 0])
        self.assertEqual(self.proof("b1/art-248/n-1", "alínea anterior"), [1, 248, 0, 1, 0, 0, 0])
        # Other números in this article have alíneas.
        self.assertIsNone(self.proof("b1/art-285/n-1", "alínea anterior"))

    def test_possible_misreadings_stay_out_of_the_proofs(self):
        self.assertIsNone(self.proof("b1/art-285/n-11/al-a", "alínea anterior"))
        self.assertIsNone(self.proof("b1/art-462/n-1", "número anterior"))
        self.assertIsNone(self.proof("b1/art-1531/n-2", "número subsequente"))
        self.assertIsNone(self.proof("b1/art-2194", "número anterior"))
        self.assertIsNone(self.proof("b1/art-498/n-1", "número anterior"))
        self.assertIsNone(self.proof("b1/art-730", "número anterior"))
        self.assertIsNone(self.proof("b1/art-730", "número seguinte"))

    def test_a_missing_alinea_is_shown_under_another_numero(self):
        # Código do Trabalho, art. 463.º, n.º 3: "alínea e) do número anterior". N.º 2 has
        # no alíneas; n.º 1 has an alínea e).
        uid = self.ws.reference("b1/art-463/n-3", "alínea e) do número anterior")["uid"]
        entry = self.manifest["findings"][uid]
        self.assertEqual(entry["theorem"], f"PtLaw.Data.Ct.absent_{uid}")
        self.assertEqual(entry["elsewhere"], {"theorem": f"PtLaw.Data.Ct.elsewhere_{uid}", "key": [1, 463, 0, 1, 5, 0, 0]})
        # Código de Processo Civil, art. 1102.º, n.º 1, c), cites "alínea e) do n.º 2" of art. 1097.º; e) is in n.º 3.
        uid = self.ws.reference("b1/art-1102/n-1/al-c", "alínea e) do n.º 2")["uid"]
        self.assertEqual(self.manifest["findings"][uid]["elsewhere"]["key"], [1, 1097, 0, 3, 5, 0, 0])
        # A missing número has no alínea to show elsewhere.
        uid = self.ws.reference("b1/art-285/n-7", "n.º 6 do artigo seguinte")["uid"]
        self.assertEqual(self.manifest["findings"][uid]["theorem"], f"PtLaw.Data.Ct.absent_{uid}")
        self.assertNotIn("elsewhere", self.manifest["findings"][uid])

    def test_the_sibling_is_shown_in_the_evidence(self):
        analyze(log=quiet)
        with closing(self.ws.db()) as db:
            rows = {row["id"]: row for row in db.execute("SELECT * FROM finding WHERE kind = 'reference'")}
        evidence = json.loads(rows["F-9ed284142f"]["evidence"])
        self.assertEqual(evidence["formal"]["elsewhere"], "PtLaw.Data.Ct.elsewhere_9ed284142f")
        self.assertEqual(evidence["formal"]["theorem"], "PtLaw.Data.Ct.absent_9ed284142f")
        # CT art. 285.º, n.º 7: "n.º 6 do artigo seguinte", a número and not an alínea.
        self.assertNotIn("elsewhere", json.loads(rows["F-3d234d3edb"]["evidence"])["formal"])

    def build(self) -> subprocess.CompletedProcess:
        return subprocess.run(["lake", "build"], cwd=self.ws.root, capture_output=True, encoding="utf-8")

    @unittest.skipUnless(shutil.which("lake"), "Lean (lake) is not installed")
    def test_relative_bounds_include_gaps_and_keep_scopes_separate(self):
        # A repealed n.º 3 still rules out "no next número" at n.º 1.
        # Art. 1.º-A is a separate article, even with no subdivisions.
        cases = """import PtLaw.Basic
open PtLaw
def first : Key := ⟨1, 1, 0, 1, 1, 0, 0⟩
def last : Key := ⟨1, 1, 0, 3, 0, 0, 0⟩
def suffixed : Key := ⟨1, 1, 1, 0, 0, 0, 0⟩
def nodes : T :=
  .node (.node .leaf ⟨first, .live, 0⟩ .leaf) ⟨last, .revoked, 0⟩
    (.node .leaf ⟨suffixed, .live, 0⟩ .leaf)
example : nodes.NoPreviousArticle first := by unfold T.NoPreviousArticle; decide +kernel
example : nodes.NoPreviousAlinea first := by unfold T.NoPreviousAlinea; decide +kernel
example : nodes.NoNextNumero last := by unfold T.NoNextNumero; decide +kernel
example : ¬ nodes.NoNextNumero first := by unfold T.NoNextNumero; decide +kernel
example : ¬ nodes.NoAlineas last := by unfold T.NoAlineas; decide +kernel
example : nodes.NoNumeros suffixed := by unfold T.NoNumeros; decide +kernel
example : ¬ nodes.NoPreviousArticle suffixed := by unfold T.NoPreviousArticle; decide +kernel
example : ¬ nodes.NoNumeros { suffixed with body := 2 } := by unfold T.NoNumeros; decide +kernel
-- Alínea a) is in n.º 1: it is "elsewhere" for n.º 3, not for n.º 1, and not in art. 1.º-A.
example : nodes.AlineaElsewhere { first with num := 3 } := by unfold T.AlineaElsewhere; decide +kernel
example : ¬ nodes.AlineaElsewhere first := by unfold T.AlineaElsewhere; decide +kernel
example : ¬ nodes.AlineaElsewhere { first with sfx := 1 } := by unfold T.AlineaElsewhere; decide +kernel
example : ¬ nodes.AlineaElsewhere { first with num := 3, al := 2 } := by unfold T.AlineaElsewhere; decide +kernel
-- Only alíneas count, on both sides: not a número, a subalínea, or a repeated designation.
example : ¬ nodes.AlineaElsewhere { last with num := 2 } := by unfold T.AlineaElsewhere; decide +kernel
example : ¬ nodes.AlineaElsewhere { first with num := 3, sub := 1 } := by unfold T.AlineaElsewhere; decide +kernel
def others : T :=
  .node (.node .leaf ⟨⟨1, 1, 0, 1, 2, 1, 0⟩, .live, 0⟩ .leaf) ⟨⟨1, 1, 0, 1, 3, 0, 1⟩, .live, 0⟩ .leaf
example : ¬ others.AlineaElsewhere ⟨1, 1, 0, 3, 2, 0, 0⟩ := by unfold T.AlineaElsewhere; decide +kernel
example : ¬ others.AlineaElsewhere ⟨1, 1, 0, 3, 3, 0, 0⟩ := by unfold T.AlineaElsewhere; decide +kernel
"""
        subprocess.run(["lake", "build", "PtLaw.Basic"], cwd=self.ws.root, check=True, capture_output=True)
        result = subprocess.run(["lake", "env", "lean", "--stdin"], cwd=self.ws.root, input=cases, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipUnless(shutil.which("lake"), "Lean (lake) is not installed")
    def test_generated_theorems_are_accepted_and_false_ones_rejected(self):
        source = (paths.LEAN_DIR / "Data" / "Cc.lean").read_text(encoding="utf-8")
        self.assertIn("theorem repealed_179b0e8a3d", source)
        self.assertNotIn("sorry", source)
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])

        # A real source in n.º 2 cannot support a first-número proof.
        bad = """import PtLaw.Data.Ct
open PtLaw PtLaw.Data.Ct
example : tree.NoPreviousNumero ⟨1, 285, 0, 2, 0, 0, 0⟩ :=
  T.no_previous_numero_of_first (sources_exist _ (by decide +kernel)) rfl
"""
        result = subprocess.run(["lake", "env", "lean", "--stdin"], cwd=self.ws.root, input=bad, capture_output=True, encoding="utf-8")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(".num = 1", result.stdout + result.stderr)

        # The alínea e) of n.º 1 is "elsewhere" for a citation of n.º 2, not of n.º 1 itself.
        claim = """import PtLaw.Data.Ct
open PtLaw PtLaw.Data.Ct
example : tree.AlineaElsewhere ⟨1, 463, 0, {cited}, 5, 0, 0⟩ :=
  T.alinea_elsewhere_of_statusOf? tree_wf (w := ⟨1, 463, 0, 1, 5, 0, 0⟩) (s := .live) (by decide +kernel) (by decide)
"""
        for cited, accepted in ((2, True), (1, False)):
            result = subprocess.run(["lake", "env", "lean", "--stdin"], cwd=self.ws.root, input=claim.format(cited=cited), capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode == 0, accepted, result.stdout + result.stderr)
        self.assertRegex(result.stdout + result.stderr, r"(?s)Tactic `decide` proved.*\.num ≠.*is false")

        # Move the alínea e) of n.º 1 to f) in the data (the tree and the reference that
        # cites it), and leave the theorems as generated: the tree stays well formed, and
        # only the theorem that n.º 2's missing e) has a sibling fails.
        ct = (paths.LEAN_DIR / "Data" / "Ct.lean").read_text(encoding="utf-8")
        self.assertIn("theorem elsewhere_9ed284142f", ct)
        data, rest = ct.split("def expected", 1)
        tampered = data.replace("⟨1, 463, 0, 1, 5, 0, 0⟩", "⟨1, 463, 0, 1, 6, 0, 0⟩") + "def expected" + rest
        self.assertEqual(data.count("⟨1, 463, 0, 1, 5, 0, 0⟩"), 2)
        (paths.LEAN_DIR / "Data" / "Ct.lean").write_text(tampered, encoding="utf-8")
        result = self.build()
        lines = tampered.splitlines()
        at = next(i for i, line in enumerate(lines, start=1) if line.startswith("theorem elsewhere_9ed284142f"))
        errors = set(map(int, re.findall(r"error: \S*Ct\.lean:(\d+):", result.stdout + result.stderr)))
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(errors and errors <= {at, at + 1}, (at, errors, result.stdout[-2000:]))
        (paths.LEAN_DIR / "Data" / "Ct.lean").write_text(ct, encoding="utf-8")

        # Claim that the citation of the repealed n.º 3 of artigo 2192.º is fine.
        tampered, count = re.subn(r"\(0x179b0e8a3d, some \.revoked\),?\n", "", source)
        self.assertEqual(count, 1)
        (paths.LEAN_DIR / "Data" / "Cc.lean").write_text(tampered, encoding="utf-8")
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stdout + result.stderr, r"(?s)exceptions tree refs = expected\s+is false")

        # Claim that the repealed número is in force.
        tampered = source.replace("⟨⟨1, 2192, 0, 3, 0, 0, 0⟩, .revoked", "⟨⟨1, 2192, 0, 3, 0, 0, 0⟩, .live", 1)
        self.assertNotEqual(tampered, source)
        (paths.LEAN_DIR / "Data" / "Cc.lean").write_text(tampered, encoding="utf-8")
        self.assertNotEqual(self.build().returncode, 0)


class TwoDays(unittest.TestCase):
    """`python -m ptlaw lean --diff`: the regressions of `ptlaw diff`, recomputed by the kernel."""

    def setUp(self):
        self.ws = Workspace().__enter__()
        self.addCleanup(self.ws.__exit__)
        extract_and_resolve(log=quiet)
        self.old = self.ws.root / "old.sqlite"
        shutil.copy(paths.DB_PATH, self.old)
        self.out = self.ws.root / "lean-diff"

    def later(self, *statements) -> Path:
        new = self.ws.root / "new.sqlite"
        shutil.copy(self.old, new)
        with closing(sqlite3.connect(new)) as conn:
            for sql, *params in statements:
                conn.execute(sql, params)
            conn.execute("UPDATE instrument SET as_of = '2026-12-11'")
            conn.commit()
        return new

    def ids(self, target: str) -> list[int]:
        with closing(sqlite3.connect(self.old)) as conn:
            return [row[0] for row in conn.execute("SELECT id FROM reference WHERE status = 'resolved' AND target_id = ? ORDER BY id", (target,))]

    def kernel(self, name: str, source: str | None = None) -> subprocess.CompletedProcess:
        path = self.out / name
        if source is not None:
            path.write_text(source, encoding="utf-8")
        subprocess.run(["lake", "build", "PtLaw.Basic"], cwd=self.ws.root, check=True, capture_output=True)
        return subprocess.run(["lake", "env", "lean", str(path)], cwd=self.ws.root, capture_output=True, encoding="utf-8")

    def test_only_the_instruments_that_changed(self):
        manifest = generate_diff(self.old, self.old, self.out, log=quiet)
        self.assertEqual((manifest["instruments"], list(self.out.glob("*.lean"))), ({}, []))
        self.assertEqual(len(manifest["unchanged"]), 3)
        # A reworded article with the same statuses cannot regress a citation.
        new = self.later(("UPDATE provision SET text = text || ' ' WHERE id = 'pt/lei/7/2009#b1/art-285'",))
        self.assertEqual(generate_diff(self.old, new, self.out, log=quiet)["instruments"], {})

    @unittest.skipUnless(shutil.which("lake"), "Lean (lake) is not installed")
    def test_a_repeal_is_reported_and_a_list_without_it_fails(self):
        # Código do Trabalho, art. 285.º, n.º 1, repealed on the second day.
        target = "pt/lei/7/2009#b1/art-285/n-1"
        expected = self.ids(target)
        self.assertGreater(len(expected), 1)
        new = self.later(("UPDATE provision SET status = 'revoked' WHERE id = ?", target),
                         ("UPDATE reference SET status = 'resolved_revoked' WHERE target_id = ?", target))
        manifest = generate_diff(self.old, new, self.out, log=quiet)
        self.assertEqual(list(manifest["instruments"]), ["pt/lei/7/2009"])
        self.assertEqual(manifest["instruments"]["pt/lei/7/2009"]["reported"], expected)
        source = (self.out / "Ct.lean").read_text(encoding="utf-8")
        result = self.kernel("Ct.lean")
        self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])
        audited = re.findall(r"'PtLaw\.Diff\.Ct\.(\w+)' (?:does not depend on any axioms|depends on axioms: \[propext, Classical\.choice, Quot\.sound\])", result.stdout)
        self.assertEqual(audited, ["old_wf", "new_wf", "regressions_eq", "nothing_missed", "nothing_extra"], result.stdout)

        # The mutant: the reported list leaves out one regression.
        reported = "def reported : List Nat := [\n  " + ", ".join(map(str, expected)) + "\n]"
        self.assertIn(reported, source)
        mutant = source.replace(reported, "def reported : List Nat := [\n  " + ", ".join(map(str, expected[1:])) + "\n]")
        result = self.kernel("Mutant.lean", mutant)
        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stdout + result.stderr, r"(?s)regressions old new refs = reported\s+is false")
        # And one that adds a citation whose target did not change.
        other = next(ref_id for ref_id in self.ids("pt/lei/7/2009#b1/art-285/n-2"))
        mutant = source.replace(reported, "def reported : List Nat := [\n  " + ", ".join(map(str, expected + [other])) + "\n]")
        self.assertNotEqual(self.kernel("Mutant.lean", mutant).returncode, 0)

    @unittest.skipUnless(shutil.which("lake"), "Lean (lake) is not installed")
    def test_a_provision_gone_is_a_regression(self):
        # Código Civil, art. 2195.º, b): "n.º 2 do artigo 2192.º"; the número is gone on the new day.
        target = "pt/dec-lei/47344/1966#b1/art-2192/n-2"
        expected = self.ids(target)
        new = self.later(("DELETE FROM provision WHERE id = ?", target),
                         ("UPDATE reference SET status = 'target_missing', target_id = NULL WHERE target_id = ?", target))
        manifest = generate_diff(self.old, new, self.out, log=quiet)
        self.assertEqual(manifest["instruments"]["pt/dec-lei/47344/1966"]["reported"], expected)
        result = self.kernel("Cc.lean")
        self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])

    @unittest.skipUnless(shutil.which("lake"), "Lean (lake) is not installed")
    def test_citations_inside_a_repealed_article_are_left_to_the_resolver(self):
        # Código do Trabalho, art. 285.º, repealed as a whole and resolved again: its own
        # "número anterior" becomes historical, which the diff does not alarm on.
        article = "pt/lei/7/2009#b1/art-285"
        with closing(sqlite3.connect(self.old)) as conn:
            outside = [row[0] for row in conn.execute("SELECT id FROM reference WHERE status = 'resolved' AND (target_id = ? OR target_id LIKE ?) AND source_article_id != ? ORDER BY id", (article, article + "/%", article))]
        with closing(self.ws.db()) as conn:
            conn.execute("UPDATE provision SET status = 'revoked' WHERE id = ? OR id LIKE ?", (article, article + "/%"))
            conn.commit()
        extract_and_resolve(log=quiet)
        with closing(self.ws.db()) as conn:
            inside = conn.execute("SELECT count(*) FROM reference WHERE source_article_id = ? AND target_id LIKE ? AND status = 'historical'", (article, article + "%")).fetchone()[0]
        self.assertGreater(inside, 0)
        manifest = generate_diff(self.old, paths.DB_PATH, self.out, log=quiet)
        self.assertEqual(manifest["instruments"]["pt/lei/7/2009"]["reported"], outside)
        self.assertGreaterEqual(manifest["refs_unpaired"], inside)
        result = self.kernel("Ct.lean")
        self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])

    @unittest.skipUnless(shutil.which("lake"), "Lean (lake) is not installed")
    def test_a_citation_paired_by_words_when_its_uid_changed(self):
        # Text moved before the citations, so their uids changed: the diff pairs them as the
        # only match both ways, and so does the generator.
        target = "pt/lei/7/2009#b1/art-285/n-1"
        expected = self.ids(target)
        new = self.later(("UPDATE provision SET status = 'revoked' WHERE id = ?", target),
                         ("UPDATE reference SET status = 'resolved_revoked', uid = 'z' || substr(uid, 2), start = start + 1, end = end + 1 WHERE target_id = ?", target))
        manifest = generate_diff(self.old, new, self.out, log=quiet)
        self.assertEqual(manifest["instruments"]["pt/lei/7/2009"]["reported"], expected)
        result = self.kernel("Ct.lean")
        self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])

    @unittest.skipUnless(shutil.which("lake"), "Lean (lake) is not installed")
    def test_a_reading_the_resolver_declines_is_not_a_regression(self):
        # The número is gone and the resolver cannot split the article any more: the citation is
        # unverifiable, the diff does not alarm, and the kernel agrees.
        target = "pt/dec-lei/47344/1966#b1/art-2192/n-2"
        new = self.later(("DELETE FROM provision WHERE id = ?", target),
                         ("UPDATE reference SET status = 'unverifiable_structure', target_id = NULL WHERE target_id = ?", target))
        manifest = generate_diff(self.old, new, self.out, log=quiet)
        self.assertEqual(manifest["instruments"]["pt/dec-lei/47344/1966"]["reported"], [])
        self.assertGreaterEqual(manifest["refs_unpaired"], len(self.ids(target)))
        result = self.kernel("Cc.lean")
        self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])

    @unittest.skipUnless(shutil.which("lake"), "Lean (lake) is not installed")
    def test_a_regression_the_diff_does_not_report_fails_the_build(self):
        # The provision is repealed, but the citations into it were not resolved again, so
        # `ptlaw diff` sees no candidate. The kernel sees the repeal in the tree.
        target = "pt/lei/7/2009#b1/art-285/n-1"
        new = self.later(("UPDATE provision SET status = 'revoked' WHERE id = ?", target))
        manifest = generate_diff(self.old, new, self.out, log=quiet)
        self.assertEqual(manifest["instruments"]["pt/lei/7/2009"]["reported"], [])
        result = self.kernel("Ct.lean")
        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stdout + result.stderr, r"(?s)regressions old new refs = reported\s+is false")


if __name__ == "__main__":
    unittest.main()
