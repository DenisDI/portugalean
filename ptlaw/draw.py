from __future__ import annotations

import gzip
import hashlib
import json
import os
import urllib.error
import urllib.request

from ptlaw import paths

REPO_API = "https://api.github.com/repos/microchipgnu/portugalean"


def rank(finding_id: str) -> str:
    return hashlib.sha256(f"reading-1|{finding_id.removeprefix('F-')}".encode()).hexdigest()


def _nine(as_of: str) -> list[dict]:
    return json.loads((paths.REPORTS_DIR / as_of / "report.json").read_text(encoding="utf-8"))["defects"]


def board(as_of: str) -> list[dict]:
    nine = _nine(as_of)
    everything = paths.REPORTS_DIR / f"{as_of}-all" / "report.json.gz"
    if not everything.exists():
        return nine
    with gzip.open(everything, "rt", encoding="utf-8") as handle:
        full = json.load(handle)["defects"]
    listed = {d["id"] for d in full}
    return full + [d for d in nine if d["id"] not in listed]


def read_ids(as_of: str) -> set[str]:
    contributed = paths.DATASETS_DIR / "reviews" / "contributed" / as_of
    return {path.name.split(".")[0] for path in contributed.glob("F-*.json")} | {d["id"] for d in _nine(as_of) if d["review"]}


def shares(counts: dict[str, int], n: int) -> dict[str, int]:
    total = sum(counts.values())
    exact = {rule: n * count / total for rule, count in counts.items()}
    result = {rule: int(value) for rule, value in exact.items()}
    by_remainder = sorted(exact, key=lambda rule: (result[rule] - exact[rule], rule))
    for rule in by_remainder[: n - sum(result.values())]:
        result[rule] += 1
    return result


def draw(candidates: list[dict], skip: set[str], n: int) -> list[dict]:
    if n < 0:
        raise ValueError("sample size must be non-negative")
    weights: dict[str, int] = {}
    unread: dict[str, list[dict]] = {}
    for candidate in candidates:
        rule = candidate["rule"]
        weights[rule] = weights.get(rule, 0) + 1
        group = unread.setdefault(rule, [])
        if candidate["id"] not in skip:
            group.append(candidate)

    # Freeze only kinds that cannot fill their share. Recompute the other
    # quotas together so that the same rounding remainder cannot win twice.
    quotas = dict.fromkeys(weights, 0)
    remaining = min(n, sum(map(len, unread.values())))
    while remaining:
        allocation = shares(weights, remaining)
        capped = [rule for rule, share in allocation.items() if share > len(unread[rule])]
        if not capped:
            quotas.update(allocation)
            break
        for rule in capped:
            quotas[rule] = len(unread[rule])
            remaining -= quotas[rule]
            del weights[rule]

    drawn = []
    for rule, quota in quotas.items():
        if quota:
            drawn += sorted(unread[rule], key=lambda c: rank(c["id"]))[:quota]
    return drawn


def findings_in(files: list[dict], as_of: str) -> set[str]:
    folder = f"datasets/reviews/contributed/{as_of}/"
    return {
        f["filename"].removeprefix(folder).split(".")[0]
        for f in files
        if f["filename"].startswith(folder + "F-") and f["status"] != "removed"
    }


def _get(url: str) -> list[dict]:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ptlaw-next"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    items, page = [], 1
    while True:
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{url}?per_page=100&page={page}", headers=headers), timeout=30) as response:
                batch = json.load(response)
        except urllib.error.HTTPError as error:
            raise SystemExit(f"GitHub answered {error.code} for {url}: set GITHUB_TOKEN, or pass --offline to skip open pull requests") from error
        items += batch
        if len(batch) < 100:
            return items
        page += 1


def open_pr_findings(as_of: str) -> set[str]:
    found: set[str] = set()
    for pull in _get(f"{REPO_API}/pulls"):
        found |= findings_in(_get(f"{REPO_API}/pulls/{pull['number']}/files"), as_of)
    return found

