"""Reports: ``reports/<as-of>/report.json``, ``report.md`` and ``findings.jsonl.gz``.

Everything is read from the database, the Lean manifest, the Lean check result and
the review file; nothing is computed here that is not stored there, so a number in
the report can always be traced to a row.
"""

from __future__ import annotations

import gzip
import io
import json
import re
from collections import Counter
from pathlib import Path

from ptlaw import paths, schema
from ptlaw.analysis import graph
from ptlaw.analysis import model as M
from ptlaw.analysis.crosscheck import repeal_note
from ptlaw.analysis.findings import load_lean
from ptlaw.db import connect

SCHEMA_ID = "ptlaw-report/1"

# Printed in the report because the report is where a finding is read, often without the README.
CONTEST_URL = "https://github.com/microchipgnu/portugalean/issues/new?template=contest-finding.yml"

LIMITATIONS = [
    "The text analysed is DRE's consolidated text, an editorial product of INCM that has no legal value (Decreto-Lei n.º 83/2016, art. 2.º). An error in the consolidation shows up here as an error in the law. Each defect below was therefore compared with the acts as published.",
    "Nine instruments out of the consolidated diplomas DRE lists. A reference to anything else is reported as external or as missing source data, never as broken.",
    "Números, alíneas and subalíneas are cut out of each article's text by a parser, because DRE stores articles whole. Articles where the cut looked unreliable are excluded from missing-target findings.",
    "References are found by a hand-written grammar. Citations inside quoted amending text, open sets ('e seguintes', 'artigos anteriores') and forms the grammar does not know are reported as unsupported, not resolved. A citation the grammar does not see at all is not counted anywhere.",
    "A reference that resolves is not thereby correct: a citation that points at an existing but wrong provision is invisible to structural analysis.",
    "'Repealed target' is a statement about text. Repealing acts often keep a repealed rule applicable to earlier facts; where the cross-check found such a clause, the finding stays a potential defect.",
    "The snapshot contains wordings already published but not yet in force on the snapshot date; they are listed under data anomalies.",
    "Whether an article is repealed comes from DRE's state field and, where the two disagree, from DRE's amendment notes: an article whose latest note is a repeal already in effect is treated as repealed, and one whose repeal takes effect after the snapshot date as in force. Both cases are listed under data anomalies.",
    "The cross-check and its verdicts were made by an AI agent reading official texts. No lawyer has reviewed them.",
    "Lean proves properties of the encoded dataset (existence, absence, status, uniqueness of identifiers). It does not prove that the dataset matches the Diário da República, nor that the reference parser read the sentence correctly.",
]


def _context(article_text: str, start: int, end: int) -> str:
    """The sentence around a citation, with the citation between ⟦ ⟧."""
    lo = max(article_text.rfind("\n", 0, start) + 1, start - 220)
    hi = article_text.find("\n", end)
    hi = min(len(article_text) if hi < 0 else hi, end + 160)
    text = article_text[lo:start] + "⟦" + article_text[start:end] + "⟧" + article_text[end:hi]
    return ("…" if lo > 0 and article_text[lo - 1] != "\n" else "") + re.sub(r"\s+", " ", text).strip()


def _as_published(record: dict | None, article_id: str | None = None, note: dict | None = None) -> dict | None:
    """The part of the cross-check that a reader needs to redo it."""
    if record is None:
        return None
    hit = next((entry for entry in record["citing_text"] if entry["found"]), None)
    target = []
    for entry in record.get("target_text", []):
        # Older cross-checks have no redirects. A cached one must still belong to
        # this article and to the repeal notice in the current snapshot.
        redirects = None
        if (note and record.get("target_article") == article_id and entry["url"] == note["url"]
                and entry.get("amending_article") == note["article"]):
            redirects = entry.get("possible_redirects")
        if entry["printed_as_repealed"] or entry["repeal_clauses"] or entry["savings_clauses"] or redirects:
            target.append({
                "act": entry["act"], "url": entry["url"], "pdf": entry["pdf"], "printed_as_repealed": entry["printed_as_repealed"],
                "repeal_clauses": entry["repeal_clauses"], "transitional_clauses": entry["savings_clauses"],
            })
            if redirects:
                target[-1]["possible_redirects"] = redirects
    return {
        "citing_words_found_in": {"act": hit["act"], "url": hit["url"], "pdf": hit["pdf"]} if hit else None,
        "later_acts_print_the_citing_numero_as": [
            {"act": entry["act"], "url": entry["url"], "printed": entry["citing_numero_as_printed"]}
            for entry in record["citing_text"] if not entry["found"] and entry["citing_numero_as_printed"]
        ],
        "target": target,
    }  # fmt: skip


def collect(*, db_path: Path | None = None) -> tuple[dict, list[dict]]:
    conn = connect(db_path or paths.DB_PATH)
    as_of = conn.execute("SELECT max(as_of) FROM instrument").fetchone()[0]
    manifest_path = paths.MANIFESTS_DIR / f"{as_of}.json"
    manifest = json.loads(manifest_path.read_text("utf-8")) if manifest_path.exists() else {}
    lean_manifest_path = paths.LEAN_DIR.parent / "manifest.json"
    lean_manifest = json.loads(lean_manifest_path.read_text("utf-8")) if lean_manifest_path.exists() else {}
    check_path = paths.BUILD_DIR / "lean_check.json"
    check = json.loads(check_path.read_text("utf-8")) if check_path.exists() else {}
    _, lean_built = load_lean()
    review_path = paths.DATASETS_DIR / "reviews" / f"{as_of}.json"
    review_file = json.loads(review_path.read_text("utf-8")) if review_path.exists() else {}
    cross_path = paths.BUILD_DIR / "crosscheck.json"
    if not cross_path.exists():
        # No cross-check was run here: use the evidence committed with the verdicts.
        cross_path = paths.DATASETS_DIR / "crosscheck" / f"{as_of}.json"
    cross = json.loads(cross_path.read_text("utf-8")) if cross_path.exists() else {}

    status = Counter(dict(conn.execute("SELECT status, count(*) FROM reference GROUP BY status").fetchall()))
    classes = Counter(dict(conn.execute("SELECT classification, count(*) FROM finding WHERE kind = 'reference' GROUP BY classification").fetchall()))
    data = Counter(dict(conn.execute("SELECT rule, count(*) FROM finding WHERE kind = 'data' GROUP BY rule").fetchall()))
    total_refs = sum(status.values())

    instruments = []
    for row in conn.execute("SELECT * FROM instrument ORDER BY slug"):
        prov = dict(conn.execute("SELECT kind, count(*) FROM provision WHERE instrument_id = ? GROUP BY kind", (row["id"],)).fetchall())
        refs = Counter(dict(conn.execute(
            "SELECT r.status, count(*) FROM reference r JOIN provision p ON p.id = r.source_id WHERE p.instrument_id = ? GROUP BY r.status",
            (row["id"],),
        ).fetchall()))  # fmt: skip
        lean = (lean_manifest.get("instruments") or {}).get(row["slug"], {})
        instruments.append({
            "slug": row["slug"], "id": row["id"], "name": row["name"], "url": row["source_url"], "as_published_url": row["original_url"],
            # How the act is cited: DRE's designation alone ("Estabelece o regime jurídico de...") does not say which act it is.
            "act": f"{row['tipo_diploma']} n.º {row['numero']}" if row["numero"] else f"{row['tipo_diploma']} de {row['ano']}",
            "last_consolidated": row["last_consolidated"], "content_hash": row["content_hash"], "raw_sha256": row["raw_sha256"],
            "provisions": sum(prov.values()), "articles": prov.get("artigo", 0),
            "articles_in_force": conn.execute("SELECT count(*) FROM provision WHERE instrument_id = ? AND kind = 'artigo' AND status = 'in_force'", (row["id"],)).fetchone()[0],
            "references": sum(refs.values()), "resolved": refs[M.RESOLVED],
            "lean": {"namespace": lean.get("namespace"), "provisions_encoded": lean.get("provisions"), "references_checked": lean.get("references"), "theorems": len(lean.get("theorems", []))},
        })  # fmt: skip

    defects = []
    rows = conn.execute(
        "SELECT f.*, r.start, r.end, r.source_article_id, r.target_id, a.text AS article_text, a.label AS article_label"
        " FROM finding f JOIN reference r ON r.id = f.reference_id JOIN provision a ON a.id = r.source_article_id"
        " WHERE f.rank IS NOT NULL ORDER BY f.rank"
    ).fetchall()
    for row in rows:
        evidence = json.loads(row["evidence"])
        uid = evidence["reference_uid"]
        target = conn.execute(
            "SELECT p.article_id, p.path, p.status, p.body = i.principal_body AS principal"
            " FROM provision p JOIN instrument i ON i.id = p.instrument_id WHERE p.id = ?", (row["target_id"],),
        ).fetchone() if row["target_id"] else None
        article_id = target["article_id"] if target else None
        note = repeal_note(conn, article_id) if article_id and evidence["resolution"]["status"] == M.RESOLVED_REVOKED else None
        published = _as_published(cross.get(uid), article_id, note if target and target["principal"] else None)
        defects.append({
            "rank": row["rank"], "id": row["id"], "classification": row["classification"], "rule": row["rule"],
            "source": evidence["source"], "quote": evidence["quote"], "context": _context(row["article_text"], row["start"], row["end"]),
            "expected_target": evidence["expected_target"],
            "resolution": evidence["resolution"] | ({"nearest_existing_provision": {"path": target["path"], "status": target["status"]}} if target else {}),
            "temporal": evidence.get("temporal"), "explanation": row["explanation"],
            "formal": evidence.get("formal"), "review": json.loads(row["review"]) if row["review"] else None,
            "as_published": published,
        })  # fmt: skip
        if note:
            defects[-1]["repeal_note"] = note

    amended_after = conn.execute(
        "SELECT count(*) FROM reference r JOIN provision a ON a.id = r.source_article_id JOIN provision t ON t.id = r.target_id"
        " JOIN provision ta ON ta.id = t.article_id WHERE r.status = 'resolved' AND ta.id != a.id AND ta.version_date > a.version_date"
    ).fetchone()[0]
    # In force on the snapshot date with a repeal date: the repeal is published and takes
    # effect later. Citing such a provision is right today and stops being right then.
    pending = [dict(row) for row in conn.execute(
        "SELECT ti.id AS instrument, ti.name AS name, ta.repealed_on AS takes_effect, count(*) AS \"references\","
        " count(DISTINCT r.source_article_id) AS citing_articles,"
        " count(DISTINCT CASE WHEN a.instrument_id != ti.id THEN a.instrument_id END) AS other_citing_instruments"
        " FROM reference r JOIN provision t ON t.id = r.target_id JOIN provision ta ON ta.id = coalesce(t.article_id, t.id)"
        " JOIN instrument ti ON ti.id = ta.instrument_id JOIN provision a ON a.id = r.source_article_id"
        " WHERE r.status = 'resolved' AND ta.status = 'in_force' AND ta.repealed_on IS NOT NULL"
        " GROUP BY ti.id, ta.repealed_on ORDER BY ta.repealed_on, ti.id"
    )]  # fmt: skip
    # One line per act that was repealed as a whole and is still cited: the unit of review.
    repealed_acts = [dict(row) for row in conn.execute(
        "SELECT r.target_instrument AS instrument, ti.name AS name, ti.source_url AS url, count(*) AS \"references\","
        " count(DISTINCT r.source_article_id) AS citing_articles, count(DISTINCT a.instrument_id) AS citing_instruments"
        " FROM finding f JOIN reference r ON r.id = f.reference_id JOIN provision a ON a.id = r.source_article_id"
        " JOIN instrument ti ON ti.id = r.target_instrument WHERE f.rule = ? GROUP BY r.target_instrument ORDER BY count(*) DESC, r.target_instrument",
        (M.REPEALED_ACT,),
    )]  # fmt: skip
    # DRE's state 3 (see ptlaw/ingestion/normalize.py). The text is there and is cited; what
    # the court struck down is in the judgment, so these are listed, not judged.
    unconstitutional = [dict(row) for row in conn.execute(
        "SELECT ta.id AS provision, ta.label AS label, ti.name AS instrument, ti.source_url AS url,"
        " (SELECT m.amending_title FROM amendment m WHERE m.provision_id = ta.id AND m.action = 'inconstitucional' ORDER BY m.seq LIMIT 1) AS judgment,"
        " (SELECT m.amending_url FROM amendment m WHERE m.provision_id = ta.id AND m.action = 'inconstitucional' ORDER BY m.seq LIMIT 1) AS judgment_url,"
        " (SELECT count(*) FROM reference r JOIN provision t ON t.id = r.target_id WHERE coalesce(t.article_id, t.id) = ta.id AND r.status = 'resolved' AND r.source_article_id != ta.id) AS \"references\","
        " (SELECT count(DISTINCT r.source_article_id) FROM reference r JOIN provision t ON t.id = r.target_id WHERE coalesce(t.article_id, t.id) = ta.id AND r.status = 'resolved' AND r.source_article_id != ta.id) AS citing_articles"
        " FROM provision ta JOIN instrument ti ON ti.id = ta.instrument_id WHERE ta.kind = 'artigo' AND ta.dre_estado = ? ORDER BY ta.instrument_id, ta.ord",
        (M.DRE_STATE_UNCONSTITUTIONAL,),
    )]  # fmt: skip
    theorems_on_candidates = sum(1 for d in defects if d["formal"] and d["formal"]["kernel_checked"])
    provisions = conn.execute("SELECT count(*) FROM provision").fetchone()[0]
    encoded = sum((entry.get("provisions") or 0) for entry in (lean_manifest.get("instruments") or {}).values())

    report = {
        "schema": SCHEMA_ID,
        "snapshot": as_of,
        "source": manifest.get("source"),
        "counts": {
            "instruments": len(instruments),
            "provisions": provisions,
            "articles": sum(i["articles"] for i in instruments),
            "references": total_refs,
            "resolved": status[M.RESOLVED],
            "resolved_to_a_repealed_or_suspended_provision": status[M.RESOLVED_REVOKED] + status[M.RESOLVED_SUSPENDED],
            "target_missing": status[M.TARGET_MISSING],
            "ambiguous": status[M.AMBIGUOUS],
            # Everything that names a target the corpus cannot answer for.
            "unresolved": status[M.NOT_INGESTED] + status[M.EXTERNAL_NAMED] + status[M.EU] + status[M.UNVERIFIABLE] + status[M.UNSUPPORTED] + status[M.PARSER_ERROR],
            "historical": status[M.HISTORICAL],
            "by_status": dict(sorted(status.items(), key=lambda item: -item[1])),
            "findings_by_classification": dict(sorted(classes.items(), key=lambda item: -item[1])),
            "data_anomalies": dict(sorted(data.items(), key=lambda item: -item[1])),
            "defect_candidates": len(defects),
            "defect_candidates_by_rule": dict(Counter(d["rule"] for d in defects).most_common()),
            "verified_structural_defects": classes[M.VERIFIED_DEFECT],
            "mechanically_verified_findings": theorems_on_candidates,
            "resolved_references_whose_target_article_changed_after_the_citing_article": amended_after,
            "resolved_references_to_a_provision_whose_repeal_is_published": sum(entry["references"] for entry in pending),
        },
        "coverage": {
            "consolidated_diplomas_listed_by_dre": manifest.get("catalog_listed"),
            "catalog_headers_fetched": manifest.get("catalog_entries"),
            "instruments_ingested": len(instruments),
            "instruments": instruments,
        },
        "lean": {
            "toolchain": lean_manifest.get("toolchain"), "version": check.get("lean"), "build_and_audit_passed": lean_built,
            "theorems_audited": check.get("theorems_audited"), "axioms": check.get("axioms"),
            "provisions_encoded": encoded, "provisions_not_encoded": lean_manifest.get("provisions_not_encoded"),
            "provisions_not_encodable": lean_manifest.get("provisions_not_encodable"),
            "references_not_encodable": lean_manifest.get("not_encoded", []),
            "manifest_sha256": check.get("manifest_sha256"),
        },
        "review": {
            "file": str(review_path.relative_to(paths.ROOT)) if review_path.exists() else None,
            "findings_reviewed": len(review_file.get("reviews", {})),
            "verdicts": dict(Counter(entry["verdict"] for entry in review_file.get("reviews", {}).values())),
            "reviewers": sorted({entry["reviewer"] for entry in review_file.get("reviews", {}).values()}),
            "resolved_sample": {k: v for k, v in (review_file.get("resolved_sample") or {}).items() if k != "uids"},
            "resolved_sample_whole_corpus": {k: v for k, v in (review_file.get("resolved_sample_whole_corpus") or {}).items() if k != "uids"},
        },
        "graph": graph.cycle_summary(conn),
        "pending_repeals": pending,
        "repealed_acts_still_cited": repealed_acts,
        "declared_unconstitutional": unconstitutional,
        "defects": defects,
        "limitations": LIMITATIONS,
    }

    findings = []
    for row in conn.execute("SELECT * FROM finding ORDER BY (rank IS NULL), rank, classification, id"):
        findings.append({
            "id": row["id"], "kind": row["kind"], "classification": row["classification"], "rule": row["rule"], "rank": row["rank"],
            "provision": row["provision_id"], "explanation": row["explanation"], "evidence": json.loads(row["evidence"]),
            "lean_theorem": row["lean_theorem"], "review": json.loads(row["review"]) if row["review"] else None,
        })  # fmt: skip
    conn.close()
    return report, findings


def _link(text: str, url: str | None) -> str:
    return f"[{text}]({url})" if url else text


def _short(act: str) -> str:
    return act.split(" - ")[0]


def _repealed_acts(acts: list[dict]) -> list[str]:
    if not acts:
        return []
    return [
        f"Acts repealed as a whole and still cited: {sum(a['references'] for a in acts):,} candidates point into {len(acts)} acts that have no article left in force. "
        "Whether the act that replaced each of them takes over the references is one question for the act. The most cited:",
        "",
        "| Act | References | Citing articles | Citing acts |",
        "|---|---:|---:|---:|",
        *[f"| {_link(a['name'], a['url'])} (`{a['instrument']}`) | {a['references']} | {a['citing_articles']} | {a['citing_instruments']} |" for a in acts[:25]],
        "",
    ]


def _unconstitutional(articles: list[dict]) -> list[str]:
    if not articles:
        return []
    cited = [a for a in articles if a["references"]]
    if not cited:
        return [f"Declared unconstitutional: DRE marks {len(articles)} articles as declared unconstitutional by the Tribunal Constitucional and keeps their text. No resolved reference from another article points at them.", ""]
    return [
        f"Declared unconstitutional: DRE marks {len(articles)} articles as declared unconstitutional by the Tribunal Constitucional and keeps their text. "
        f"{sum(a['references'] for a in cited):,} resolved references from other articles point at {len(cited)} of them. "
        "Such a declaration often strikes down one part or one reading of the article, so these are listed and not counted as defects:",
        "",
        "| Article | Judgment | References | Citing articles |",
        "|---|---|---:|---:|",
        *[f"| {a['label']}, {_link(a['instrument'], a['url'])} | {_link(_short(a['judgment'] or '?'), a['judgment_url'])} | {a['references']} | {a['citing_articles']} |" for a in cited],
        "",
    ]


def markdown(report: dict) -> str:
    c, cov, lean, review = report["counts"], report["coverage"], report["lean"], report["review"]
    out = [
        f"# Static analysis of Portuguese legislation: snapshot {report['snapshot']}",
        "",
        f"Source: {report['source']}. Text as in force on {report['snapshot']}, plus wordings already published for a later date.",
        "",
        "> The findings are statements about the text of the law: a provision cites something that is not there, or that is repealed.",
        "> They are not legal conclusions. The cross-check was made by an AI agent reading the acts as published; no lawyer has reviewed it.",
        "",
        "## Numbers",
        "",
        "| | |",
        "|---|---:|",
        f"| Instruments ingested | {c['instruments']} of {cov['consolidated_diplomas_listed_by_dre'] or '?'} consolidated diplomas listed by DRE |",
        f"| Provisions (articles, números, alíneas, subalíneas, containers) | {c['provisions']:,} |",
        f"| Articles | {c['articles']:,} |",
        f"| References extracted | {c['references']:,} |",
        f"| Resolved to a provision in force | {c['resolved']:,} |",
        f"| Resolved to a repealed provision | {c['resolved_to_a_repealed_or_suspended_provision']} |",
        f"| Target does not exist | {c['target_missing']} |",
        f"| Ambiguous | {c['ambiguous']:,} |",
        f"| Unresolved (other instruments, EU law, unsupported patterns) | {c['unresolved']:,} |",
        f"| Historical (the citing article is itself repealed, the clause amends or repeals what it cites, or it cites a wording in time) | {c['historical']:,} |",
        f"| Defect candidates | {c['defect_candidates']} |",
        *[f"| of which: {rule.replace('_', ' ')} | {count} |" for rule, count in c["defect_candidates_by_rule"].items()],
        f"| Verified structural defects | {c['verified_structural_defects']} |",
        f"| Candidates with a kernel-checked Lean theorem | {c['mechanically_verified_findings']} |",
        "",
        "Findings by classification:",
        "",
        "| Classification | Count |",
        "|---|---:|",
        *[f"| {name.replace('_', ' ')} | {count:,} |" for name, count in c["findings_by_classification"].items()],
        "",
        "## Coverage",
        "",
        "| Instrument | Articles | Provisions | References | Resolved | Encoded in Lean |",
        "|---|---:|---:|---:|---:|---:|",
        *[
            f"| {_link(i['name'], i['url'])} | {i['articles']:,} | {i['provisions']:,} | {i['references']:,} | {i['resolved']:,} | {i['lean']['provisions_encoded'] or 0:,} |"
            for i in cov["instruments"]
        ],
        "",
        f"Catalog headers fetched: {cov['catalog_headers_fetched']} of {cov['consolidated_diplomas_listed_by_dre'] or '?'}. A citation of an instrument outside the nine is never reported as broken.",
        "",
        "## Formal verification",
        "",
        f"- Lean toolchain `{lean['toolchain']}`; build and axiom audit {'passed' if lean['build_and_audit_passed'] else '**NOT passed**'}.",
        f"- {lean['theorems_audited']} theorems audited; axioms used: {', '.join(f'`{a}`' for a in lean['axioms'] or [])}.",
        f"- {lean['provisions_encoded']:,} provisions encoded ({lean['provisions_not_encoded']:,} are not: structural containers such as chapters and annexes, and {lean['provisions_not_encodable'] or 0} provisions whose designation the key cannot hold); for each instrument Lean proves that identifiers are unique, that every unit has its parent, and that every encoded reference outside a recomputed list of exceptions points at a provision in force.",
        f"- References that could not be encoded: {len(lean['references_not_encodable'])}.",
        "",
        "## Review",
        "",
        f"- {review['findings_reviewed']} defect candidates compared with the acts as published: " + ", ".join(f"{n} {v}" for v, n in review["verdicts"].items()) + ".",
        *[f"- Reviewer: {name}." for name in review["reviewers"]],
        f"- Sample of resolved references read against source and target: {review['resolved_sample'].get('checked', 0)} checked, {review['resolved_sample'].get('correct', 0)} correct, {review['resolved_sample'].get('incorrect', 0)} incorrect.",
        *([f"- The same reading on every consolidated diploma: {wider.get('checked', 0)} checked, {wider.get('correct', 0)} correct, {wider.get('incorrect', 0)} incorrect."] if (wider := review.get("resolved_sample_whole_corpus")) else []),
        f"- To contest a finding, open an issue with its `F-` id: {CONTEST_URL}",
        "",
        "## Defect candidates, ranked",
        "",
    ]  # fmt: skip
    for d in report["defects"]:
        source, formal, rev, pub = d["source"], d["formal"] or {}, d["review"], d["as_published"]
        out += [
            f"### {d['rank']}. {', '.join(source['path'][max(source['path'].find('Artigo'), 0):].split(' > '))} ({source['instrument'].split(' - ')[-1]})",
            "",
            f"- **Finding** `{d['id']}`: {d['classification'].replace('_', ' ')} ({d['rule'].replace('_', ' ')})",
            f"- **Source**: {_link(source['instrument'], source['url'])}, {source['path']} (`{source['provision']}`), article wording of {source['article_version']}",
            f"- **Text**: {d['context']}",
            f"- **Resolution**: {d['resolution']['status']}, method {d['resolution']['method']}, confidence {d['resolution']['confidence']}. {d['explanation']}",
        ]
        if d["temporal"] and d["temporal"].get("order"):
            out.append(f"- **Dates**: citing article {d['temporal']['citing_article_version']}, target article {d['temporal']['target_article_version']}: {d['temporal']['order']}.")
        if note := d.get("repeal_note"):
            repeal = _link(_short(note["act"] or "Repealing act"), note["url"])
            if note["article"]:
                repeal += f", {note['article']}"
            if note["effective_date"]:
                repeal += f", effective {note['effective_date']}"
            out.append(f"- **DRE repeal note for {note['cited_article'] or 'the cited article'}**: {repeal}.")
        if pub:
            hit = pub["citing_words_found_in"]
            out.append("- **As published**: " + (f"citing words found in {_link(_short(hit['act']), hit['url'])}" if hit else "citing words not found in the acts fetched")
                       + "".join(f"; {_link(_short(e['act']), e['url'])} prints the número as `{e['printed'][0][:60]}`" for e in pub["later_acts_print_the_citing_numero_as"][:3]) + ".")  # fmt: skip
            for index, entry in enumerate(pub["target"]):
                if index >= 3 and not entry.get("possible_redirects"):
                    continue
                parts = [f"prints `{entry['printed_as_repealed'][0]}`"] if entry["printed_as_repealed"] else []
                parts += [f"repeal clause: \"{entry['repeal_clauses'][0][:260]}\""] if entry["repeal_clauses"] else []
                parts += [f"transitional clause: \"{entry['transitional_clauses'][0][:260]}\""] if entry["transitional_clauses"] else []
                for clause in entry.get("possible_redirects", []):
                    location = ", ".join(filter(None, (clause.get("annex"), clause["article"])))
                    parts.append(f'possible redirect ({location}), check for an equivalent provision: "{clause["text"]}"')
                out.append(f"  - Target in {_link(_short(entry['act'] or 'Repealing act'), entry['url'])}: " + "; ".join(parts))
        out.append(f"- **Formal evidence**: " + (f"`{formal['theorem']}` ({'kernel-checked' if formal.get('kernel_checked') else 'build not verified'})" if formal.get("theorem") else "none (not encodable)"))
        if formal.get("elsewhere"):
            out.append(f"  - The article has an alínea with this letter under another número; this says nothing about what the text meant: `{formal['elsewhere']}` ({'kernel-checked' if formal.get('kernel_checked') else 'build not verified'})")
        if rev:
            out.append(f"- **Review** ({rev['verdict']}, {rev['date']}): {rev['note']}")
        out.append("")
    g = report["graph"]
    out += [
        "## Other results",
        "",
        "Data anomalies in the source (not defects of the law):",
        "",
        "| Rule | Count |",
        "|---|---:|",
        *[f"| {name.replace('_', ' ')} | {count} |" for name, count in c["data_anomalies"].items()],
        "",
        f"Circular references: {g['mutual_pairs']} pairs of articles cite each other and the largest strongly connected component of the article graph has {g['largest_component_size']} articles. Mutual citation is ordinary drafting; these are measurements, not defects.",
        "",
        f"References affected by amendments: {c['resolved_references_whose_target_article_changed_after_the_citing_article']:,} resolved references point at an article whose current wording is newer than the citing article's. Most are harmless; they are the place to look for citations that still resolve but no longer mean what they did.",
        "",
        f"Repeals already published: {c['resolved_references_to_a_provision_whose_repeal_is_published']:,} resolved references point at a provision that is in force on {report['snapshot']} and whose repeal takes effect later. They are right today and will cite a repealed provision from that day on.",
        "",
        *(["| Instrument | Repeal takes effect | References | Citing articles | Other instruments citing |", "|---|---|---:|---:|---:|"] if report["pending_repeals"] else []),
        *[f"| {entry['name']} (`{entry['instrument']}`) | {entry['takes_effect']} | {entry['references']} | {entry['citing_articles']} | {entry['other_citing_instruments']} |" for entry in report["pending_repeals"]],
        *([""] if report["pending_repeals"] else []),
        *_repealed_acts(report["repealed_acts_still_cited"]),
        *_unconstitutional(report["declared_unconstitutional"]),
        "## Limitations",
        "",
        *[f"- {line}" for line in report["limitations"]],
        "",
        "Every finding, with its evidence, is in `findings.jsonl.gz` next to this file. To reproduce, see the README.",
        "",
    ]  # fmt: skip
    return "\n".join(out)


def build_reports(*, log=print) -> Path:
    report, findings = collect()
    schema.check(report, "report")
    for row in findings:
        schema.check(row, "finding", where=row["id"])
    out = paths.REPORTS_DIR / report["snapshot"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(markdown(report), encoding="utf-8")
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0, filename="") as handle:
        handle.write("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in findings).encode("utf-8"))
    (out / "findings.jsonl.gz").write_bytes(buffer.getvalue())
    log(f"report: {out}/report.md, report.json, findings.jsonl.gz ({len(findings)} findings, {len(report['defects'])} ranked)")
    return out
