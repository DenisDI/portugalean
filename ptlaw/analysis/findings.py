"""Turn resolved references and data anomalies into classified findings.

Classification is deliberately conservative:

* a reference whose target was not found, or is repealed, is a **potential defect**;
* it becomes a **verified structural defect** only when three things hold: the
  resolution did not depend on context (confidence ``high``), Lean proved the fact
  against the encoded dataset, and a recorded cross-check against the act as
  published in the Diário da República confirmed the wording;
* a cross-check that contradicts the finding marks it **rejected after review**; it
  stays in the output so that the rejection is visible;
* everything the resolver could not decide keeps the category that says why.

"Structural defect" means the text points at something that is not there. Whether
that matters legally is a question for a lawyer, and no category here answers it.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections import Counter

from ptlaw import paths, schema
from ptlaw.analysis import model as M
from ptlaw.db import connect

DATA_RULES = {
    # code -> (classification, what it means)
    "status_text_conflict": (M.MISSING_SOURCE_DATA, "conflicting status metadata"),
    "status_note_conflict": (M.MISSING_SOURCE_DATA, "conflicting status metadata"),
    "repeal_pending": (M.MISSING_SOURCE_DATA, "conflicting temporal metadata"),
    "not_yet_in_force": (M.MISSING_SOURCE_DATA, "conflicting temporal metadata"),
    "entry_into_force_before_version": (M.MISSING_SOURCE_DATA, "conflicting temporal metadata"),
    "identifier_format": (M.MISSING_SOURCE_DATA, "inconsistent identifier"),
    "duplicate_unit": (M.MISSING_SOURCE_DATA, "inconsistent identifier"),
    "duplicate_article": (M.MISSING_SOURCE_DATA, "inconsistent identifier"),
    "unreadable_article_label": (M.MISSING_SOURCE_DATA, "inconsistent identifier"),
    "malformed_eli": (M.MISSING_SOURCE_DATA, "inconsistent identifier"),
    "structure_anomaly": (M.MISSING_SOURCE_DATA, "irregular numbering in the source text"),
    "level_mismatch": (M.MISSING_SOURCE_DATA, "inconsistent structure metadata"),
    "unparsed_amendment_note": (M.PARSER_ERROR_CLASS, "amendment note not understood"),
    "unknown_status": (M.MISSING_SOURCE_DATA, "conflicting status metadata"),
}


def load_reviews(as_of: str) -> dict:
    path = paths.DATASETS_DIR / "reviews" / f"{as_of}.json"
    if not path.exists():
        return {}
    content = json.loads(path.read_text(encoding="utf-8"))
    schema.check(content, "review", where=path.name)
    for uid, entry in content["reviews"].items():
        schema.check(entry, "review_entry", where=f"{path.name} {uid}")
    return content["reviews"]


def load_lean() -> tuple[dict, bool]:
    """(theorems by reference uid, whether the Lean build that proves them passed)."""
    manifest_path = paths.LEAN_DIR.parent / "manifest.json"
    check_path = paths.BUILD_DIR / "lean_check.json"
    if not manifest_path.exists():
        return {}, False
    raw = manifest_path.read_bytes()
    built = False
    if check_path.exists():
        check = json.loads(check_path.read_text(encoding="utf-8"))
        built = bool(check.get("ok")) and check.get("manifest_sha256") == hashlib.sha256(raw).hexdigest()
    return json.loads(raw).get("findings", {}), built


def _rank(ref: sqlite3.Row, classification: str, rule: str) -> int:
    """Smaller is more serious. Only for defect candidates."""
    score = {M.VERIFIED_DEFECT: 0, M.POTENTIAL_DEFECT: 100, M.REJECTED: 900}[classification]
    score += {M.TARGET_MISSING: 0, M.RESOLVED_REVOKED: 30, M.RESOLVED_SUSPENDED: 60}[ref["status"]]
    if rule == M.REPEALED_ACT:  # last: read once for the act, not once for each reference
        score += 60
    score += {"high": 0, "medium": 10, "low": 20}[ref["confidence"]]
    if ref["siblings"] > 1:  # one item of a list or range: the weakest signal
        score += 5
    return score


def _temporal(ref: sqlite3.Row) -> dict:
    """Which of the two texts is older: the citation or the target's current state."""
    written, changed = ref["source_version"], ref["target_version"]
    out = {"citing_article_version": written, "target_article_version": changed}
    if written and changed:
        out["order"] = (
            "target changed after the citing article was last amended" if changed > written
            else "citing article amended on or after the date of the target's current version"
        )  # fmt: skip
    return out


def analyze(*, log=print) -> dict:
    conn = connect(paths.DB_PATH)
    as_of = conn.execute("SELECT max(as_of) FROM instrument").fetchone()[0]
    reviews = load_reviews(as_of)
    theorems, lean_built = load_lean()
    instruments = {row["id"]: dict(row) for row in conn.execute("SELECT * FROM instrument")}
    alive = {row[0] for row in conn.execute("SELECT DISTINCT instrument_id FROM provision WHERE kind = 'artigo' AND status = 'in_force'")}

    refs = conn.execute(
        """
        SELECT r.*, s.label AS source_label, s.path AS source_path, s.instrument_id AS source_instrument,
               a.version_date AS source_version, a.status AS source_status, a.label AS source_article_label,
               t.status AS target_status, t.path AS target_path, ta.version_date AS target_version,
               ta.label AS target_article_label, ta.id AS target_article_id,
               (SELECT count(*) FROM reference x WHERE x.source_id = r.source_id AND x.start = r.start AND x.end = r.end) AS siblings
        FROM reference r
        JOIN provision s ON s.id = r.source_id
        JOIN provision a ON a.id = r.source_article_id
        LEFT JOIN provision t ON t.id = r.target_id
        LEFT JOIN provision ta ON ta.id = t.article_id
        ORDER BY r.id
        """
    ).fetchall()

    rows, counts = [], Counter()
    for ref in refs:
        status = ref["status"]
        if status == M.RESOLVED:
            counts["resolved"] += 1
            continue
        review = reviews.get(ref["uid"])
        theorem = theorems.get(ref["uid"], {}).get("theorem")
        source_inst = instruments[ref["source_instrument"]]
        evidence = {
            "reference_uid": ref["uid"],
            "source": {
                "provision": ref["source_id"], "instrument": source_inst["name"], "path": ref["source_path"],
                "url": source_inst["source_url"], "article_version": ref["source_version"],
            },
            "quote": ref["quote"],
            "offsets": [ref["start"], ref["end"]],
            "expected_target": {
                "instrument": ref["target_instrument"], "instrument_as_written": ref["target_instrument_text"],
                "body": ref["target_body"], "artigo": ref["target_article"], "numero": ref["target_numero"],
                "alinea": ref["target_alinea"], "sub": ref["target_sub"],
            },
            "resolution": {"status": status, "method": ref["method"], "confidence": ref["confidence"], "target": ref["target_id"], "note": ref["note"]},
            "snapshot": as_of,
        }  # fmt: skip
        if ref["target_instrument"] in instruments:
            evidence["expected_target"]["url"] = instruments[ref["target_instrument"]]["source_url"]

        if status in M.DEFECT_RULES:
            rule = M.DEFECT_RULES[status]
            if status == M.RESOLVED_REVOKED and ref["target_instrument"] != ref["source_instrument"] and ref["target_instrument"] not in alive:
                rule = M.REPEALED_ACT
            evidence["temporal"] = _temporal(ref)
            evidence["formal"] = {"theorem": theorem, "kernel_checked": bool(theorem) and lean_built}
            if elsewhere := theorems.get(ref["uid"], {}).get("elsewhere"):
                # A missing alínea whose letter the article has under another número. Shown, never
                # used to classify: it does not say which provision the text meant.
                evidence["formal"]["elsewhere"] = elsewhere["theorem"]
            confirmed = bool(review) and review.get("verdict") == "confirmed"
            if review and review.get("verdict") == "rejected":
                classification = M.REJECTED
            elif confirmed and theorem and lean_built and ref["confidence"] == "high" and _named(ref):
                classification = M.VERIFIED_DEFECT
            else:
                classification = M.POTENTIAL_DEFECT
            rank = _rank(ref, classification, rule)
            explanation = _explain(ref, rule, instruments)
        else:
            classification, rule, rank = M.STATUS_TO_CLASS[status], status, None
            explanation = ref["note"] or status
        counts[classification] += 1
        rows.append((
            f"F-{ref['uid']}", "reference", ref["id"], ref["source_id"], classification, rule, rank, explanation,
            json.dumps(evidence, ensure_ascii=False, sort_keys=True), theorem if status in M.DEFECT_RULES else None,
            json.dumps(review, ensure_ascii=False, sort_keys=True) if review else None,
        ))  # fmt: skip

    # One finding per anomaly: a número that an article repeats five times is recorded five
    # times with the same words (Decreto-Lei n.º 1-A/2026, artigo 2.º).
    for issue in conn.execute("SELECT DISTINCT instrument_id, provision_id, code, detail FROM extraction_issue ORDER BY instrument_id, provision_id, code, detail"):
        classification, meaning = DATA_RULES.get(issue["code"], (M.MISSING_SOURCE_DATA, "source data anomaly"))
        basis = f"{issue['instrument_id']}|{issue['provision_id']}|{issue['code']}|{issue['detail']}"
        evidence = {"instrument": issue["instrument_id"], "provision": issue["provision_id"], "detail": issue["detail"], "snapshot": as_of,
                    "url": instruments[issue["instrument_id"]]["source_url"]}  # fmt: skip
        rows.append((
            "D-" + hashlib.sha256(basis.encode()).hexdigest()[:10], "data", None, issue["provision_id"], classification,
            issue["code"], None, f"{meaning}: {issue['detail']}", json.dumps(evidence, ensure_ascii=False, sort_keys=True), None, None,
        ))  # fmt: skip
        counts[f"data:{issue['code']}"] += 1

    # Ranks: dense, 1 = first to look at.
    ranked = sorted((row for row in rows if row[6] is not None), key=lambda row: (row[6], row[0]))
    position = {row[0]: index + 1 for index, row in enumerate(ranked)}
    rows = [(*row[:6], position.get(row[0]), *row[7:]) for row in rows]

    with conn:
        conn.execute("DELETE FROM finding")
        conn.executemany("INSERT INTO finding VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    conn.close()
    log(f"analyze: {len(refs)} references, {len(rows)} findings (Lean build {'verified' if lean_built else 'NOT verified'}; {len(reviews)} review(s) on file)")
    for name, count in sorted(counts.items(), key=lambda item: -item[1]):
        log(f"  {name:36} {count}")
    return dict(counts)


def _named(ref: sqlite3.Row) -> bool:
    """Whether the citation writes the target out, or is the only thing it cites.

    "alíneas a) a d)" names a) and d); b) and c) are only implied by the range. A
    repealed provision in the middle of a range is the weakest signal there is, so it
    stays a potential defect whatever the review says.
    """
    if ref["siblings"] == 1:
        return True
    deepest = next((ref[key] for key in ("target_sub", "target_alinea", "target_numero", "target_article") if ref[key] not in (None, "")), None)
    return deepest is not None and re.search(rf"(?<!\w){re.escape(str(deepest))}(?!\w)", ref["quote"]) is not None


def _explain(ref: sqlite3.Row, rule: str, instruments: dict) -> str:
    where = f"{ref['source_article_label']}" + (f", {ref['source_label']}" if ref["source_label"] != ref["source_article_label"] else "")
    quote = " ".join(ref["quote"].split())
    if rule == "nonexistent_target":
        return f'{where} cites "{quote}", but {ref["note"]}.'
    state = "suspended" if rule == "suspended_target" else "repealed"
    target = ref["target_path"].split(" > ")[-1] if ref["target_path"] else ref["target_id"]
    extra = f" ({ref['note']})" if ref["note"] else ""
    if rule == M.REPEALED_ACT:
        return f'{where} cites "{quote}"; the act it points at ({instruments[ref["target_instrument"]]["name"]}) has no article left in force{extra}.'
    return f'{where} cites "{quote}"; the provision it points at ({target}) is {state}{extra}.'
