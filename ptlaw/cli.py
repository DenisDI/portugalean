"""Command line: ``python -m ptlaw <command>``. Run with ``--help`` for the list."""

from __future__ import annotations

import argparse
import sys

from ptlaw import paths
from ptlaw.corpus import BY_SLUG, CORPUS

DEFAULT_AS_OF = "2026-12-10"


def _entries(slugs: list[str] | None):
    if not slugs:
        return list(CORPUS)
    unknown = [slug for slug in slugs if slug not in BY_SLUG]
    if unknown:
        sys.exit(f"Unknown corpus slug(s): {', '.join(unknown)}. Known: {', '.join(BY_SLUG)}")
    return [BY_SLUG[slug] for slug in slugs]


def cmd_fetch(args) -> None:
    from ptlaw.ingestion.dre import DreClient
    from ptlaw.ingestion.fetch import consolidated_sitemap, fetch_all, fetch_snapshot

    client = DreClient(min_interval=args.interval)
    if args.all:
        if args.refresh_sitemap:
            # A later snapshot: DRE may have consolidated diplomas that the cached list does not have.
            consolidated_sitemap(client, paths.RAW_DIR, refresh=True, as_of=args.as_of)
        print(fetch_all(client, paths.RAW_DIR, args.as_of, limit=args.limit, log=lambda line: print(line, flush=True)))
        return
    print(f"fetch: consolidated texts as in force on {args.as_of}")
    for entry in _entries(args.only):
        fetch_snapshot(client, paths.RAW_DIR, entry, args.as_of, force=args.force)
    print(f"fetch: {client.requests_made} request(s) to DRE")


def cmd_catalog(args) -> None:
    from ptlaw.ingestion.dre import DreClient
    from ptlaw.ingestion.fetch import fetch_catalog

    client = DreClient(min_interval=args.interval)
    print(fetch_catalog(client, paths.RAW_DIR, limit=args.limit))


def cmd_normalize(args) -> None:
    from ptlaw.ingestion.normalize import normalize_corpus

    if args.all:
        from ptlaw.ingestion.fetch import cached_entries

        normalize_corpus(cached_entries(paths.RAW_DIR, args.as_of), args.as_of, keep_going=True)
        return
    normalize_corpus(_entries(args.only), args.as_of)


def cmd_references(args) -> None:
    from ptlaw.analysis.pipeline import extract_and_resolve

    extract_and_resolve()


def cmd_analyze(args) -> None:
    from ptlaw.analysis.findings import analyze

    analyze()


def cmd_lean(args) -> None:
    from ptlaw.verification.leangen import generate, generate_diff

    if args.diff:
        generate_diff(*args.diff, args.out)
    else:
        generate()


def cmd_refs(args) -> None:
    from ptlaw.analysis import graph
    from ptlaw.db import connect

    conn = connect(paths.DB_PATH)
    if conn.execute("SELECT 1 FROM provision WHERE id = ?", (args.provision,)).fetchone() is None:
        sys.exit(f"No provision {args.provision!r}. Ids look like pt/lei/7/2009#b1/art-285/n-14")
    rows = graph.incoming(conn, args.provision) if args.incoming else graph.outgoing(conn, args.provision)
    for row in rows:
        other = row["source_id"] if args.incoming else (row["target_id"] or row["target_instrument_text"] or "?")
        quote = " ".join(row["quote"].split())
        print(f"{row['status']:22} {other}\n{'':22} \"{quote}\"" + (f"  [{row['note']}]" if row["note"] else ""))
    print(f"{len(rows)} reference(s) {'into' if args.incoming else 'from'} {args.provision}")


def cmd_diff(args) -> None:
    import json
    from pathlib import Path

    from ptlaw.analysis.diff import diff, text

    result = diff(Path(args.old), Path(args.new))
    if args.json:
        Path(args.json).write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(text(result))
    if args.fail_on_regression and result["references"]["regressions"]:
        raise SystemExit(3)


def cmd_left_behind(args) -> None:
    from pathlib import Path

    from ptlaw.analysis import amendments

    result = amendments.check_act(
        Path(args.db or paths.DB_PATH), act=args.act, codes=args.code, before=args.before, after=args.after, interval=args.interval,
    )
    print(amendments.text(result))
    print(f"wrote {amendments.write(result, Path(args.out))} ({result['_dre_requests']} DRE request(s))")


def cmd_crosscheck(args) -> None:
    from ptlaw.analysis.crosscheck import crosscheck

    crosscheck(interval=args.interval)


def cmd_report(args) -> None:
    from ptlaw.reports.build import build_reports

    build_reports()


def cmd_export(args) -> None:
    from pathlib import Path

    from ptlaw.ingestion.export import export_snapshot

    export_snapshot(args.as_of, out_dir=Path(args.dir) if args.dir else None)


def cmd_import(args) -> None:
    from pathlib import Path

    from ptlaw.ingestion.export import download_snapshot, import_snapshot

    in_dir = Path(args.dir) if args.dir else None
    if args.url:
        in_dir = download_snapshot(args.url, in_dir or paths.DATA_DIR / "snapshots" / args.as_of, as_of=args.as_of)
    import_snapshot(args.as_of, in_dir=in_dir)


def _non_negative_int(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be non-negative")
    return number


def cmd_next(args) -> None:
    from ptlaw import draw

    candidates = draw.board(args.as_of)
    skip = draw.read_ids(args.as_of)
    if not args.offline:
        skip |= draw.open_pr_findings(args.as_of)
    for candidate in draw.draw(candidates, skip, args.n):
        print(f"{candidate['id']}\t{candidate['rule']}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="ptlaw", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name, func, help_text, *, as_of=False, only=False, net=False):
        p = sub.add_parser(name, help=help_text)
        p.set_defaults(func=func)
        if as_of:
            p.add_argument("--as-of", default=DEFAULT_AS_OF, help="snapshot date, ISO (default %(default)s)")
        if only:
            p.add_argument("--only", nargs="+", metavar="SLUG", help="restrict to these corpus slugs")
        if net:
            p.add_argument("--interval", type=float, default=1.0, help="seconds between requests (default 1.0)")
        return p

    p = add("fetch", cmd_fetch, "download consolidated texts from DRE into data/raw", as_of=True, only=True, net=True)
    p.add_argument("--force", action="store_true", help="re-download even if cached or unchanged")
    p.add_argument("--all", action="store_true", help="every consolidated diploma DRE lists, not only the corpus (hours; resumable)")
    p.add_argument("--limit", type=int, help="with --all: stop after this many diplomas")
    p.add_argument("--refresh-sitemap", action="store_true", help="with --all: download DRE's list of consolidated diplomas again first")
    p = add("catalog", cmd_catalog, "fetch the header of every consolidated diploma DRE lists", net=True)
    p.add_argument("--limit", type=int, help="stop after this many new headers")
    p = add("normalize", cmd_normalize, "raw snapshots -> provisions in build/ptlaw.sqlite", as_of=True, only=True)
    p.add_argument("--all", action="store_true", help="every diploma in the raw cache, not only the corpus")
    p = add("export", cmd_export, "write the normalized dataset to datasets/snapshots/<as-of>", as_of=True)
    p.add_argument("--dir", metavar="DIR", help="write the snapshot here instead of datasets/snapshots/<as-of>")
    p = add("import", cmd_import, "load datasets/snapshots/<as-of> into build/ptlaw.sqlite (no network)", as_of=True)
    p.add_argument("--dir", metavar="DIR", help="read (or cache, with --url) the snapshot here instead of datasets/snapshots/<as-of>")
    p.add_argument("--url", metavar="BASE_URL", help="download MANIFEST.json and table files from this base URL before importing")
    add("references", cmd_references, "extract and resolve references")
    add("analyze", cmd_analyze, "classify references into findings")
    p = add("lean", cmd_lean, "generate the Lean data and theorems")
    p.add_argument("--diff", nargs=2, metavar=("OLD", "NEW"), help="instead, the two-day check of `ptlaw diff OLD NEW`, for the instruments that changed")
    p.add_argument("--out", metavar="DIR", default=str(paths.BUILD_DIR / "lean-diff"), help="where --diff writes its Lean files (default %(default)s)")
    add("crosscheck", cmd_crosscheck, "fetch the acts as published and compare them with each defect candidate", net=True)
    add("report", cmd_report, "write reports/ (JSON and Markdown)")
    p = add("diff", cmd_diff, "what changed between two databases built from the snapshots of two days")
    p.add_argument("old", help="the earlier ptlaw.sqlite")
    p.add_argument("new", help="the later ptlaw.sqlite")
    p.add_argument("--json", metavar="FILE", help="also write the complete list here")
    p.add_argument("--fail-on-regression", action="store_true", help="exit 3 after reporting previously resolved citations whose targets disappeared, were repealed or suspended")
    p = add("left-behind", cmd_left_behind, "what an amending act changed in a code, and the citations it left behind", net=True)
    p.add_argument("--act", help="the amending act as the amendment notes name it, e.g. 'Lei n.º 29/2026'")
    p.add_argument("--code", nargs="+", metavar="SLUG", help="restrict to these codes; with --before and --after and no --act, the one code to compare")
    p.add_argument("--before", help="earlier day, ISO (default: the day before the act's publication)")
    p.add_argument("--after", help="later day, ISO (default: the act's publication day)")
    p.add_argument("--db", metavar="FILE", help="database to search for citations (default build/ptlaw.sqlite)")
    p.add_argument("--out", metavar="DIR", default=str(paths.DATASETS_DIR / "amendments"), help="where to write the JSON (default %(default)s)")
    p = add("next", cmd_next, "the next unread candidates by the project's draw, skipping those read in your checkout or in open pull requests", as_of=True)
    p.add_argument("--n", type=_non_negative_int, default=50, help="how many (default %(default)s, the most one pull request may carry)")
    p.add_argument("--offline", action="store_true", help="do not ask GitHub for the readings in open pull requests")
    p = add("refs", cmd_refs, "list the references made by a provision, or (--incoming) pointing at it")
    p.add_argument("provision", help="provision id, e.g. pt/lei/7/2009#b1/art-3")
    p.add_argument("--incoming", action="store_true", help="references that point at the provision")

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
