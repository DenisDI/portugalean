#!/usr/bin/env python3
"""Build the Lean project and audit it.

1. Source guard: no `sorry`, `axiom`, `native_decide` or other escape hatch anywhere
   under verification/ (comments excluded).
2. `lake build`: the kernel checks every theorem.
3. Axiom audit: every theorem may depend only on the three axioms that `decide`
   and `omega` use. Anything else fails.

Exit code 0 only if all three pass.

With `--diff DIR`, the same three checks on the two-day files that `python -m ptlaw lean
--diff OLD NEW --out DIR` wrote: each file is checked on its own against PtLaw.Basic, and
lists the axioms of its theorems at its end.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
FORBIDDEN = re.compile(r"\b(sorry|admit|axiom|native_decide|unsafe|implemented_by|extern|opaque|partial|ofReduceBool|csimp)\b")


def strip_comments(source: str) -> str:
    out, depth, i = [], 0, 0
    while i < len(source):
        if source.startswith("/-", i):
            depth, i = depth + 1, i + 2
        elif depth and source.startswith("-/", i):
            depth, i = depth - 1, i + 2
        elif depth:
            i += 1
        elif source.startswith("--", i):
            i = source.find("\n", i) if "\n" in source[i:] else len(source)
        else:
            out.append(source[i])
            i += 1
    return "".join(out)


def guard(files: list[Path]) -> list[str]:
    failures = []
    for path in files:
        for match in FORBIDDEN.finditer(strip_comments(path.read_text(encoding="utf-8"))):
            failures.append(f"{path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}: forbidden `{match.group(1)}`")
    print(f"source guard: {len(files)} file(s), {len(failures)} violation(s)")
    return failures


def audit(stdout: str, failures: list[str], used: set[str]) -> int:
    """Count the `#print axioms` answers in Lean's output; record any axiom outside ALLOWED."""
    theorems = 0
    for line in re.sub(r"\n\s+", " ", stdout).splitlines():
        match = re.match(r"'(.+)' depends on axioms: \[(.*)\]", line)
        if match:
            theorems += 1
            axioms = {name.strip() for name in match.group(2).split(",")}
            used |= axioms
            if axioms - ALLOWED:
                failures.append(f"{match.group(1)}: axioms {sorted(axioms - ALLOWED)}")
        elif "does not depend on any axioms" in line:
            theorems += 1
        elif line.strip():
            failures.append(f"unexpected audit output: {line[:200]}")
    return theorems


def check_diff(directory: Path) -> int:
    files = sorted(directory.glob("*.lean"))
    failures = guard(files)
    manifest = directory / "manifest.json"
    if not manifest.exists():
        print(f"FAIL {manifest}: missing; write it with python -m ptlaw lean --diff OLD NEW --out {directory}")
        return 1
    # Every instrument the generator compared has its file, and there is no other file.
    named = sorted(entry["file"] for entry in json.loads(manifest.read_text(encoding="utf-8"))["instruments"].values())
    if named != [path.name for path in files]:
        failures.append(f"the files {[path.name for path in files]} are not the ones the manifest names: {named}")
    build = subprocess.run(["lake", "build", "PtLaw.Basic"], cwd=ROOT, capture_output=True, encoding="utf-8")
    print(f"lake build PtLaw.Basic: exit {build.returncode}")
    if build.returncode != 0:
        print(build.stdout[-4000:], build.stderr[-4000:])
        return 1
    theorems, expected, used = 0, 0, set()
    for path in files:
        started = time.monotonic()
        result = subprocess.run(["lake", "env", "lean", str(path.resolve())], cwd=ROOT, capture_output=True, encoding="utf-8")
        print(f"lean {path.name}: exit {result.returncode} in {time.monotonic() - started:.1f} s")
        if result.returncode != 0:
            failures.append(f"{path.name}: the kernel rejected it")
            print(result.stdout[-4000:], result.stderr[-4000:])
            continue
        theorems += audit(result.stdout, failures, used)
        expected += sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("#print axioms"))
    if theorems != expected:
        failures.append(f"audit covered {theorems} theorems, expected {expected}")
    print(f"axiom audit: {theorems} theorem(s); axioms used: {sorted(used)}")
    for failure in failures:
        print("FAIL", failure)
    build_dir = Path(os.environ.get("PTLAW_BUILD_DIR", ROOT / "build"))
    build_dir.mkdir(parents=True, exist_ok=True)
    record = {"ok": not failures, "files": [path.name for path in files], "theorems_audited": theorems, "axioms": sorted(used), "failures": failures}
    (build_dir / "lean_diff_check.json").write_text(json.dumps(record, indent=1) + "\n")
    return 1 if failures else 0


def main() -> int:
    if sys.argv[1:2] == ["--diff"]:
        if len(sys.argv) != 3:
            sys.exit("usage: check_lean.py [--diff DIR]")
        return check_diff(Path(sys.argv[2]))
    failures = guard(sorted((ROOT / "verification").rglob("*.lean")))

    build = subprocess.run(["lake", "build"], cwd=ROOT, capture_output=True, encoding="utf-8")
    print(f"lake build: exit {build.returncode}")
    if build.returncode != 0:
        print(build.stdout[-4000:], build.stderr[-4000:])
        return 1

    result = subprocess.run(["lake", "env", "lean", "verification/PtLaw/Audit.lean"], cwd=ROOT, capture_output=True, encoding="utf-8")
    if result.returncode != 0:
        print(result.stdout[-4000:], result.stderr[-4000:])
        return 1
    used: set[str] = set()
    theorems = audit(result.stdout, failures, used)
    expected = sum(1 for line in (ROOT / "verification/PtLaw/Audit.lean").read_text(encoding="utf-8").splitlines() if line.startswith("#print axioms"))
    if theorems != expected:
        failures.append(f"audit covered {theorems} theorems, expected {expected}")
    print(f"axiom audit: {theorems} theorem(s); axioms used: {sorted(used)}")

    for failure in failures:
        print("FAIL", failure)
    manifest = ROOT / "verification" / "manifest.json"
    record = {
        "ok": not failures, "theorems_audited": theorems, "axioms": sorted(used), "failures": failures,
        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest() if manifest.exists() else None,
        "lean": subprocess.run(["lake", "env", "lean", "--version"], cwd=ROOT, capture_output=True, encoding="utf-8").stdout.strip(),
    }
    build_dir = Path(os.environ.get("PTLAW_BUILD_DIR", ROOT / "build"))
    build_dir.mkdir(parents=True, exist_ok=True)
    (build_dir / "lean_check.json").write_text(json.dumps(record, indent=1) + "\n")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
