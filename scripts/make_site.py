#!/usr/bin/env python3
"""Write the project's web pages into build/site: index.html, quadro.html and the candidates.

Every number and every finding on the pages is read from reports/<as-of>/report.json (the
nine codes, reviewed), reports/<as-of>-all/report.json.gz (every consolidated diploma,
not reviewed) and the verdicts under datasets/reviews/contributed/. The line of each
theorem is looked up in the committed Lean files. Nothing is typed here but the copy, in
Portuguese and English.

With --readme it writes no page: it rewrites the progress bar at the top of README.md from
the same data.

usage: python3 scripts/make_site.py [--as-of YYYY-MM-DD] [--out DIR] [--readme]
"""

from __future__ import annotations

import argparse
import gzip
import html
import json
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/microchipgnu/portugalean"
SITE = "https://microchipgnu.github.io/portugalean/"
REVIEW = REPO + "/issues/new?template=contest-finding.yml"
GUIDE = REPO + "/blob/main/CONTRIBUTING.md"
AGENT_PROMPT = f"Read {GUIDE} and follow it."
RULES = ["nonexistent_target", "repealed_target", "suspended_target", "repealed_act"]
# README.md keeps what is between these two lines; `make readme` writes it.
PROGRESS_MARKS = ("<!-- progress: written by `make readme`, not by hand -->", "<!-- /progress -->")


def e(text: object) -> str:
    return html.escape(str(text), quote=True)


def both(pt: str, en: str) -> str:
    """The same sentence in the two languages; the page shows one."""
    return f'<span class="pt">{pt}</span><span class="en">{en}</span>'


def number(value: int) -> str:
    return both(f"{value:,}".replace(",", "."), f"{value:,}")


def where(path: str) -> str:
    """"Diploma > Anexo > ... > Artigo 463.º > n.º 3" -> "Artigo 463.º, n.º 3"."""
    return ", ".join(path[max(path.find("Artigo"), 0):].split(" > "))


def theorem_lines() -> dict[str, tuple[str, int]]:
    """Fully qualified theorem name -> (file, line), from the committed Lean data."""
    found = {}
    for path in sorted((ROOT / "verification/PtLaw/Data").glob("*.lean")):
        for index, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            match = re.match(r"theorem (\w+)", line)
            if match:
                found[f"PtLaw.Data.{path.stem}.{match.group(1)}"] = (path.relative_to(ROOT).as_posix(), index)
    return found


class Reading(NamedTuple):
    tier: str
    verdict: str
    by: str
    note: str
    checked_against: list[str]


def verdicts(nine: dict, as_of: str) -> dict[str, list[Reading]]:
    """Keep the reasons and sources with the reviewer who supplied them."""
    found: dict[str, list[Reading]] = {}
    for defect in nine["defects"]:
        review = defect["review"]
        if review:
            ai = review["reviewer"].startswith("AI agent")
            by = "Claude, for the project" if ai else review["reviewer"]
            reading = Reading("ai" if ai else "person", review["verdict"], by, review["note"], review["checked_against"])
            found.setdefault(defect["id"], []).append(reading)
    for path in sorted((ROOT / "datasets/reviews/contributed" / as_of).glob("F-*.json")):
        review = json.loads(path.read_text(encoding="utf-8"))
        reviewer = review["reviewer"]
        tier = {"ai_agent": "ai", "lawyer": "lawyer", "person": "person"}[reviewer["kind"]]
        by = f"{reviewer['model']}, run by @{reviewer['github']}" if tier == "ai" else reviewer.get("name") or f"@{reviewer['github']}"
        reading = Reading(tier, review["verdict"], by, review["note"], review["checked_against"])
        found.setdefault(review["finding"], []).append(reading)
    return found


_SCOPE = re.compile(
    r"\b(?:com excep?ção|excep?to|sem prejuízo|na parte em que|na parte relativa|"
    r"no que se refere|para os produtos do sector)\b", re.IGNORECASE,
)


def repeal_scope(published: dict | None, act: str) -> list[list[str]]:
    """Show qualifications for a reader to check, without deciding whom they cover."""
    # DL 178/99, art. 9.º, g) and h) both mention artigo 3.º. Only h) names
    # DL 3/74 and limits the repeal to "produtos do sector vitivinícola".
    found = []
    for entry in (published or {}).get("target", []):
        # Entries built without the cross-check's clauses (as in a test) have none to show.
        for line in entry.get("repeal_clauses", ()):
            if not _SCOPE.search(line):
                continue
            # The next act may just be an amendment. Keep the first named act.
            named = re.search(r"(?<![\w-])(?:Decreto-Lei|Decreto Regulamentar|Lei) n\.º [\w/-]+", line, re.IGNORECASE)
            if named and named.group().casefold() == act.casefold():
                found.append([entry["url"], line])
    return found


def board_data(full: dict, read: dict, proofs: dict[str, tuple[str, bool]]) -> dict:
    """What quadro.html shows, with instruments listed once. `proofs` gives, for the findings
    of the nine codes, the line of their checked theorem and their verification status."""
    coverage = {inst["id"]: inst for inst in full["coverage"]["instruments"]}
    position: dict[str, int] = {}
    instruments: list[list] = []

    def instrument(inst_id: str) -> int:
        if inst_id not in position:
            inst = coverage[inst_id]
            position[inst_id] = len(instruments)
            instruments.append([inst["act"], inst["name"], inst["url"], 0 if inst["articles_in_force"] else 1])
        return position[inst_id]

    candidates = []
    for defect in full["defects"]:
        source, target = defect["source"]["provision"].split("#")[0], defect["expected_target"]["instrument"]
        readings = read.get(defect["id"], [])
        candidates.append({
            "i": defect["id"], "k": RULES.index(defect["rule"]), "w": where(defect["source"]["path"]),
            "s": instrument(source), "t": instrument(target) if target != source else -1,
            "q": defect["quote"], "c": defect["context"], "f": defect["resolution"]["confidence"],
            "l": 1 if (defect["formal"] or {}).get("kernel_checked") else 0,
            "v": 1 if defect["classification"] == "verified_structural_defect" else 0,
            "r": [list(r[:3]) for r in readings],
            # The act as published in which the cross-check found the citing words, if it found them.
            "p": (((defect["as_published"] or {}).get("citing_words_found_in")) or {}).get("url") or "",
        })  # fmt: skip
        # Keep the existing review triples. Only send the longer notes when there
        # are different verdicts to compare, in the same order as the triples.
        if len({r.verdict for r in readings}) > 1:
            candidates[-1]["comparison"] = [[r.note, r.checked_against] for r in readings]
        if note := defect.get("repeal_note"):
            # The note is available offline. The wording comes only from the published act.
            entries = (defect.get("as_published") or {}).get("target", [])
            candidates[-1]["repeal"] = {
                **note, "act": (note["act"] or "").split(" - ")[0],
                "redirects": [clause for entry in entries if entry["url"] == note["url"] for clause in entry.get("possible_redirects", [])],
            }
        if defect["rule"] in ("repealed_target", "repealed_act"):
            scope = repeal_scope(defect["as_published"], coverage[target]["act"])
            if scope:
                candidates[-1]["scope"] = scope
        if defect["id"] in proofs:
            # The nine codes can have newer proofs than the full-corpus run.
            link, verified = proofs[defect["id"]]
            candidates[-1].update(h=link, l=1, v=int(verified))
    return {"snapshot": full["snapshot"], "instruments": instruments, "candidates": candidates}


def page(title: str, body: str, script: str, here: str) -> str:
    home = "" if here == "index" else "index.html"
    return f"""<!DOCTYPE html>
<html lang="pt" data-lang="pt">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="Static analysis of the cross-references in Portuguese legislation, with the structural facts checked by the Lean 4 kernel.">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="Quando um artigo remete para outro, esse outro existe e está em vigor? Os candidatos, a frase, o diploma e a prova.">
<meta property="og:image" content="{SITE}banner.jpg">
<meta name="twitter:card" content="summary_large_image">
<style>{CSS}</style>
</head>
<body>
<p class="notice">{both('Não é uma versão oficial da lei nem aconselhamento jurídico. O texto com valor legal é o do <a href="https://diariodarepublica.pt">Diário da República</a>.',
                        'Not an official version of the law and not legal advice. The authoritative text is the <a href="https://diariodarepublica.pt">Diário da República</a>.')}</p>
<nav>
  <a class="brand" href="{home}#top">portugalean</a>
  <a href="lei/">{both('Ler a lei', 'Read the law')}</a>
  <a href="quadro.html">{both('Quadro', 'Board')}</a>
  <a href="{home}#metodo">{both('Método', 'Method')}</a>
  <a href="{home}#participar">{both('Participar', 'Take part')}</a>
  <span class="spacer"></span>
  <button id="lang" aria-label="Language">{both('EN', 'PT')}</button>
  <a class="button small" href="{REPO}">GitHub</a>
</nav>
<main id="top">
{body}
</main>
<footer class="page">
  <p>{both('Fonte: Diário da República Eletrónico, legislação consolidada. Código sob licença MIT; o texto legislativo não é abrangido por ela.',
            'Source: Diário da República Eletrónico, consolidated legislation. Code under the MIT licence; the legislative text is not covered by it.')}</p>
  <p><a href="{REPO}">GitHub</a> · <a href="{GUIDE}">{both('Como contribuir', 'How to contribute')}</a> · <a href="candidates.json">candidates.json</a></p>
</footer>
<script>{LANG_JS}{script}</script>
</body>
</html>
"""


def index(nine: dict, full: dict | None, read: dict) -> str:
    counts = nine["counts"]
    board_size = len((full or nine)["defects"])
    by_lawyers = sum(1 for reviews in read.values() if any(review.tier == "lawyer" for review in reviews))
    figures = [
        (counts["references"], "remissões nos nove códigos", "cross-references in the nine codes"),
        (counts["defect_candidates"], "candidatos nos nove códigos", "candidates in the nine codes"),
        (board_size, "candidatos em todo o Diário da República", "candidates across the Diário da República"),
        (by_lawyers, "lidos por um jurista", "read by a lawyer"),
    ]
    if not full:
        figures.pop(2)
    steps = [
        ("Ler", "Read", "O texto consolidado de cada diploma é descarregado do Diário da República Eletrónico e guardado tal como veio.",
         "The consolidated text of each act is downloaded from the Diário da República Eletrónico and kept as received."),
        ("Identificar", "Identify", "Cada artigo, número e alínea recebe um identificador estável. O texto nunca é alterado.",
         "Every artigo, número and alínea gets a stable identifier. The text is never changed."),
        ("Resolver", "Resolve", "Uma gramática encontra as remissões e diz para onde apontam. Na dúvida, a resposta é «ambíguo», não «erro».",
         "A grammar finds the cross-references and says where they point. When in doubt the answer is “ambiguous”, not “error”."),
        ("Provar e comparar", "Prove and compare", "O kernel do Lean confirma cada facto sobre os dados; depois cada caso é lido nos diplomas tal como foram publicados.",
         "The Lean kernel confirms each fact about the data; then each case is read in the acts as they were published."),
    ]
    people = Counter((r.tier, r.by) for reviews in read.values() for r in reviews)
    tier_names = {"ai": ("IA", "AI"), "lawyer": ("Jurista", "Lawyer"), "person": ("Pessoa", "Person")}
    reviewers = "".join(
        f"<tr><td>{e(by)}</td><td>{both(*tier_names[tier])}</td><td>{number(total)}</td></tr>"
        for (tier, by), total in sorted(people.items(), key=lambda item: (-item[1], item[0]))
    )
    snapshot = e(nine["snapshot"])
    pt_size, en_size = f"{board_size:,}".replace(",", "."), f"{board_size:,}"

    body = f"""
<section class="hero">
  <p class="kicker">{both(f'Instantâneo de {snapshot}', f'Snapshot of {snapshot}')}</p>
  <h1>{both('As remissões da lei portuguesa, verificadas em Lean.', 'The cross-references of Portuguese law, checked in Lean.')}</h1>
  <p class="lede">{both('Quando um artigo remete para outro, esse outro existe e está em vigor? Um programa lê os diplomas, segue cada remissão e o Lean confirma o resultado.',
                         'When one article points to another, does that other one exist, and is it in force? A program reads the acts and follows every reference, and Lean confirms the result.')}</p>
  <div class="doors">
    <a class="door" href="lei/"><span class="title">{both('Ler a lei →', 'Read the law →')}</span>
      <span class="what">{both(f'Os nove códigos, artigo a artigo. Cada remissão é uma ligação para o número ou a alínea que cita, e cada artigo mostra o que o cita. Texto do DRE a {snapshot}, sem atualização diária.',
                              f'The nine codes, article by article. Every cross-reference links to the número or alínea it cites, and every article shows what cites it. DRE\'s text as of {snapshot}, not updated daily.')}</span></a>
    <a class="door" href="quadro.html"><span class="title">{both('Rever candidatos →', 'Review candidates →')}</span>
      <span class="what">{both(f'{pt_size} remissões que apontam para uma norma revogada ou que não existe. São resultado de máquina: cada uma precisa de alguém que abra o diploma e diga se é verdade.',
                              f'{en_size} cross-references that point at a repealed or missing provision. They are machine output: each needs someone to open the act and say whether it is true.')}</span></a>
  </div>
</section>

<section id="resultados">
  <div class="tiles four">{''.join(f'<div class="tile{" missing" if not value else ""}"><b>{number(value)}</b><span>{both(pt, en)}</span></div>' for value, pt, en in figures)}</div>
  <p>{both('São factos sobre o texto, não conclusões jurídicas: a maior parte são remissões desatualizadas que um jurista lê sem tropeçar, e parte serão falsos alarmes. As que foram comparadas com os diplomas publicados foram-no por IA. Falta a leitura de quem sabe: se é jurista, escolha uma no quadro e diga se concorda.',
            'These are facts about the text, not legal conclusions: most are stale references a practitioner reads past, and some will be false alarms. Those compared with the published acts were compared by an AI. What is missing is a reading by someone who knows the law: if that is you, pick one on the board and say whether you agree.')}</p>
</section>

<section id="metodo">
  <h2>{both('Método', 'Method')}</h2>
  <ol class="steps">{''.join(f'<li><h3>{both(pt, en)}</h3><p>{both(pt_text, en_text)}</p></li>' for pt, en, pt_text, en_text in steps)}</ol>
  <p>{both(f'O Lean prova factos sobre os dados, não sobre o sentido da lei: é um verificador de remissões com um núcleo demonstrado, não uma formalização do Direito. O que os números deixam de fora está em <a href="{REPO}/blob/main/docs/limitations.md">limitações</a>.',
            f'Lean proves facts about the data, not about what the law means: this is a reference checker with a proved core, not a formalization of legal meaning. What the numbers leave out is in <a href="{REPO}/blob/main/docs/limitations.md">limitations</a>.')}</p>
</section>

<section id="participar">
  <h2>{both('Participar', 'Take part')}</h2>
  <div class="cards">
    <div class="card"><h3>{both('Juristas', 'Lawyers')}</h3><p>{both('Abra um candidato, leia o diploma e diga se está certo. Uma frase basta. O seu nome fica na revisão só se quiser.', 'Open a candidate, read the act and say whether it is right. One sentence is enough. Your name goes on the review only if you want it to.')}</p><a class="button small" href="quadro.html">{both('Escolher um candidato', 'Pick a candidate')}</a></div>
    <div class="card"><h3>{both('Programadores', 'Developers')}</h3><p>{both('Cada falso alarme do quadro é uma regra que falta ao programa. O código, os dados e as provas reconstroem-se com um comando.', 'Every false alarm on the board is a rule the program lacks. Code, data and proofs rebuild with one command.')}</p><a class="button small" href="{GUIDE}">{both('Ler o guia', 'Read the guide')}</a></div>
    <div class="card"><h3>{both('Agentes de IA', 'AI agents')}</h3><p>{both('Um agente pode ler os diplomas publicados e deixar o seu veredicto, assinado como IA. Dê-lhe esta linha:', 'An agent can read the published acts and leave its verdict, signed as an AI. Give it this line:')}</p><pre id="prompt">{e(AGENT_PROMPT)}</pre><button class="button small" id="copy">{both('Copiar', 'Copy')}</button></div>
  </div>
  <h3 class="sub">{both('Quem já leu', 'Who has read so far')}</h3>
  <p>{both('As leituras de IA e as de pessoas ficam sempre separadas. «Jurista» é o que cada pessoa declara; ninguém o verifica.', 'Readings by AI and by people are always kept apart. “Lawyer” is what each person declares; nobody checks it.')}</p>
  <div class="scroll"><table class="narrow">
    <thead><tr><th>{both('Quem', 'Who')}</th><th>{both('Tipo', 'Kind')}</th><th>{both('Leituras', 'Readings')}</th></tr></thead>
    <tbody>{reviewers}</tbody>
  </table></div>
</section>"""
    return page("portugalean: as remissões da lei portuguesa, verificadas em Lean", body, INDEX_JS, "index")


def reading_counts(candidates: list[dict]) -> tuple[int, int, int]:
    """Candidates nobody has read, read by an AI agent, and read by a person (a lawyer or not)."""
    unread = sum(1 for c in candidates if not c["r"])
    by_ai = sum(1 for c in candidates if any(r[0] == "ai" for r in c["r"]))
    by_people = sum(1 for c in candidates if any(r[0] != "ai" for r in c["r"]))
    return unread, by_ai, by_people


def progress_bar(done: int, total: int, width: int = 30) -> str:
    """A bar of text. It is full only when everything is done and empty only when nothing is,
    so that rounding never shows the reading as finished or as not begun."""
    filled = round(width * done / total) if total else 0
    if 0 < done < total:
        filled = min(max(filled, 1), width - 1)
    return "█" * filled + "░" * (width - filled)


def readme_progress(candidates: list[dict]) -> str:
    """The line at the top of README.md: how much of the board has been read, and by whom."""
    total = len(candidates)
    unread, by_ai, by_people = reading_counts(candidates)
    read = total - unread
    return (f"`{progress_bar(read, total)}` **{100 * read // total if total else 0}% read.** {read:,} of the {total:,} [candidate defects]({SITE}quadro.html) "
            f"have been read against the acts as published: {by_ai:,} by AI agents, {by_people:,} by people. [Read one](CONTRIBUTING.md).")


def write_progress(readme: Path, line: str) -> None:
    """Replace what is between the two marks of `readme`, and nothing else."""
    text = readme.read_text(encoding="utf-8")
    start, end = PROGRESS_MARKS
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        raise SystemExit(f"{readme}: expected the marks {start!r} and {end!r}, once each and in that order")
    readme.write_text(f"{text[: text.index(start)]}{start}\n{line}\n{text[text.index(end):]}", encoding="utf-8")


def board(full: dict, data: dict) -> str:
    candidates = data["candidates"]
    unread, by_ai, by_people = reading_counts(candidates)
    disagreements = sum("comparison" in c for c in candidates)
    body = f"""
<section class="hero small">
  <p class="kicker">{both(f'Instantâneo de {e(full["snapshot"])}', f'Snapshot of {e(full["snapshot"])}')}</p>
  <h1>{both('Quadro de candidatos', 'Candidate board')}</h1>
  <p class="lede">{both('O programa encontrou estas remissões para normas em falta ou revogadas nos diplomas consolidados do Diário da República. Pode haver falsos alarmes, por exemplo quando falta uma retificação no texto consolidado.',
                         'The program flagged these references to missing or repealed provisions in the consolidated acts of the Diário da República. Some flags are false alarms, for example when the consolidated text omits a correction.')}</p>
  <div class="progress">
    <div><b>{number(len(candidates))}</b> {both('candidatos', 'candidates')}</div>
    <div><b>{number(unread)}</b> {both('por ler', 'unread')}</div>
    <div><b>{number(by_ai)}</b> {both('lidos por IA', 'read by AI')}</div>
    <div class="{'' if by_people else 'missing'}"><b>{number(by_people)}</b> {both('lidos por pessoas', 'read by people')}</div>
    <button type="button" id="compare"{'' if disagreements else ' hidden'}><b>{number(disagreements)}</b> {both('com leituras divergentes', 'with different verdicts')}</button>
  </div>
  <p>{both(f'Compare a frase no texto consolidado com os diplomas publicados. Verifique se a norma citada existe e está em vigor. <a href="{GUIDE}">O guia</a> explica como registar a sua leitura.',
            f'Compare the sentence in the consolidated text with the acts as published. Check whether the cited provision exists and is in force. <a href="{GUIDE}">The guide</a> explains how to record your reading.')}</p>
</section>
<section>
  <div class="controls">
    <input id="search" type="search" placeholder="Decreto-Lei n.º 165/2006, F-…">
    <select id="kind"><option value="">Tipo / Kind</option><option value="0">Norma que não existe / Missing</option><option value="1">Norma revogada / Repealed</option><option value="3">Diploma revogado / Repealed act</option></select>
    <select id="scope"><option value="">Onde / Where</option><option value="same">No mesmo diploma / Same act</option><option value="other">Noutro diploma / Another act</option></select>
    <select id="state" aria-label="Leituras / Readings"><option value="open">Por ler / Unread</option><option value="">Todos / All</option><option value="different">Divergências / Different verdicts</option><option value="ai">Lidos por IA / Read by AI</option><option value="people">Lidos por pessoas / Read by people</option></select>
    <div id="act-filter">
      <details id="cited">
        <summary><span><span id="act-title">{both('Diploma citado', 'Cited act')}</span><span id="chosen" lang="pt-PT"></span></span></summary>
        <label class="visually-hidden" for="act-search">{both('Pesquisar por nome ou número do diploma', 'Search by act name or number')}</label>
        <input id="act-search" type="search" name="act-search" autocomplete="off" placeholder="Código Civil, 67/98…">
        <div id="acts" role="radiogroup" aria-labelledby="act-title">
          <label><input id="all-acts" type="radio" name="act" value="" checked> {both('Todos os diplomas', 'All acts')}</label>
          <div id="retained"></div>
          <div id="options"></div>
          <p id="no-acts" role="status" hidden>{both('Não há diplomas que correspondam aos filtros.', 'No acts match these filters.')}</p>
        </div>
      </details>
      <button id="clear-act" type="button" hidden><span aria-hidden="true">×</span><span class="visually-hidden">{both('Limpar diploma citado', 'Clear cited act')}</span></button>
    </div>
    <label><input id="dead" type="checkbox"> {both('Esconder remissões para diplomas sem nenhum artigo em vigor', 'Hide references into acts with no article in force')}</label>
  </div>
  <p id="count" class="count" role="status"></p>
  <div id="list" class="findings"></div>
  <p class="actions"><button class="button ghost" id="more">{both('Mostrar mais', 'Show more')}</button></p>
</section>"""
    script = f"const REVIEW = {json.dumps(REVIEW)};" + BOARD_JS
    return page("portugalean: quadro de candidatos", body, script, "quadro").replace("<script>", '<script src="candidates.js"></script>\n<script>', 1)


CSS = """
:root{--bg:#faf8f3;--panel:#fff;--ink:#1b1b18;--soft:#5d5b52;--line:#e2ddd0;--green:#0b6b3a;--green-bg:#e4f1e8;--red:#b3261e;--amber:#8a5a00;--amber-bg:#fbefd2;--mark:#ffe9a8}
@media (prefers-color-scheme:dark){:root{--bg:#14140f;--panel:#1d1d17;--ink:#eceadf;--soft:#a5a294;--line:#34332a;--green:#5fc98a;--green-bg:#17301f;--red:#ff8a80;--amber:#f0c25a;--amber-bg:#33290f;--mark:#5a4a12}}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
html[data-lang=pt] .en,html[data-lang=en] .pt{display:none}
a{color:var(--green)}code,pre,.code{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.85em}
h1,h2{font-family:"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;font-weight:600;letter-spacing:-.01em}
.notice{margin:0;padding:.5rem 1rem;text-align:center;font-size:.85rem;color:var(--soft);border-bottom:1px solid var(--line)}
nav{position:sticky;top:0;z-index:2;display:flex;flex-wrap:wrap;gap:.25rem 1.1rem;align-items:center;padding:.6rem max(1rem,calc(50vw - 34rem));background:var(--bg);border-bottom:1px solid var(--line);font-size:.95rem}
nav a{text-decoration:none;color:var(--ink)}nav .brand{font-weight:700;letter-spacing:.02em}nav .spacer{flex:1}
#lang{background:none;border:1px solid var(--line);color:var(--ink);border-radius:999px;padding:.2rem .7rem;cursor:pointer;font:inherit;font-size:.8rem}
main{max-width:68rem;margin:0 auto;padding:0 1rem}section{padding:2.6rem 0;border-bottom:1px solid var(--line)}section[id]{scroll-margin-top:3.5rem}
.hero{padding-top:3.5rem}.kicker{margin:0;color:var(--soft);font-size:.85rem;text-transform:uppercase;letter-spacing:.08em}
h1{font-size:clamp(2rem,5vw,3.3rem);line-height:1.1;margin:.5rem 0 1rem;max-width:20ch}h2{font-size:1.8rem;margin:0 0 1rem}
.hero.small h1{font-size:clamp(1.8rem,4vw,2.6rem)}h3.sub{margin:2rem 0 .4rem}
.lede{font-size:1.15rem;max-width:66ch;color:var(--soft)}section>p{max-width:70ch}
.button{display:inline-block;background:var(--green);color:var(--bg);border:1px solid var(--green);border-radius:6px;padding:.6rem 1rem;text-decoration:none;font:inherit;font-weight:600;cursor:pointer}
.button.ghost{background:none;color:var(--green)}.button.small{padding:.3rem .7rem;font-size:.85rem}nav .button{color:var(--bg)}
.tiles{display:grid;grid-template-columns:repeat(2,1fr);gap:.75rem;margin:0 0 1rem}@media (min-width:44rem){.tiles{grid-template-columns:repeat(3,1fr)}}
.tile,.card,.finding{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:1rem}
.tile b{display:block;font-size:2.1rem;font-variant-numeric:tabular-nums;line-height:1.15}.tile>span{color:var(--soft);font-size:.9rem}
.progress{display:flex;flex-wrap:wrap;gap:.5rem 2rem;margin:0 0 1rem;padding:.8rem 1rem;border-left:4px solid var(--green);background:var(--panel)}.progress b{font-size:1.3rem}
#compare{border:0;padding:0;background:none;color:var(--green);text-decoration:underline;text-underline-offset:.2em;cursor:pointer;font:inherit}
#more[hidden]{display:none}
.missing{color:var(--red)}
.doors{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,20rem),1fr));gap:.9rem;margin:1.8rem 0 0}
.door{display:block;padding:1.1rem 1.2rem;background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--green);border-radius:8px;color:var(--ink);text-decoration:none}
.door:hover{border-color:var(--green)}.door .title{display:block;font-size:1.25rem;font-weight:700;color:var(--green);margin-bottom:.3rem}.door .what{display:block;color:var(--soft)}
@media (min-width:44rem){.tiles.four{grid-template-columns:repeat(4,1fr)}}
.controls{display:flex;flex-wrap:wrap;gap:.6rem;align-items:center;margin:0 0 .6rem}
.controls input[type=search],.controls select{font:inherit;font-size:.95rem;padding:.45rem .6rem;border:1px solid var(--line);border-radius:6px;background:var(--panel);color:var(--ink);max-width:100%}
.controls input[type=search]{flex:1 1 16rem}.controls label{font-size:.9rem;color:var(--soft)}.count{color:var(--soft);font-size:.9rem}
#act-filter{position:relative;width:100%;min-width:0}
.visually-hidden{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
#clear-act{position:absolute;top:1px;right:2rem;width:2.75rem;height:2.75rem;padding:0;cursor:pointer;
  background:transparent;border:0;color:var(--green);font-size:1.35rem}
#clear-act:focus-visible,#act-search:focus-visible{outline:2px solid var(--green);outline-offset:-3px}
#cited{--focus-gap:2px;--control-radius:6px;--control-border:1px;overflow:clip;color-scheme:light dark;
  border:var(--control-border) solid var(--line);border-radius:var(--control-radius);background:var(--panel)}
#act-search::placeholder,#no-acts{color:var(--soft)}
#cited summary{cursor:pointer;min-height:2.75rem;padding:.5rem .75rem;scroll-margin-top:8rem;display:flex;align-items:center;gap:.65rem;list-style:none}
#cited summary::-webkit-details-marker{display:none}
#cited summary::after{content:"";flex:none;margin:0 .25rem 0 auto;width:.45rem;height:.45rem;border:solid currentColor;border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}
#cited[open] summary{border-bottom:1px solid var(--line)}
#cited[open] summary::after{transform:rotate(225deg)}
#chosen{overflow-wrap:anywhere;font-weight:600}
@media (max-width:41.99rem){#chosen{display:block}}
@media (min-width:42rem){#chosen:not(:empty){margin-left:.65rem}}
#cited:has(#chosen:not(:empty)) summary>span{padding-right:2.75rem}
#cited:has(#chosen:not(:empty)) summary{background:var(--green-bg);color:var(--green)}
#cited #act-search{font-size:1rem;min-height:2.75rem;width:calc(100% - 1.5rem);margin:.75rem}
#options{position:relative}
#options:has(> label:nth-child(2)){max-height:min(20rem,45vh);overflow:auto;overscroll-behavior-y:contain}
#acts input{flex:none;margin:0;width:1rem;height:1rem;accent-color:var(--green);scroll-margin-block:1rem}
#acts label{display:flex;align-items:center;gap:.65rem;min-height:2.75rem;cursor:pointer;color:var(--ink);
  padding:.55rem .75rem;border-top:1px solid var(--line);overflow-wrap:anywhere}
#options label{align-items:flex-start}#options input{margin-top:.2rem}
#acts small{display:block;color:var(--soft);font-size:.85rem}
#acts b{flex:none;margin-left:auto;font-variant-numeric:tabular-nums;color:var(--green)}
#acts label:has(:checked){background:var(--green-bg)}#no-acts{margin:.75rem}
#cited summary:focus-visible,#acts label:has(:focus-visible){position:relative}
#cited summary:focus-visible,#acts label:has(:focus-visible) input{outline:none}
#cited summary:focus-visible::before,#acts label:has(:focus-visible)::before{
  content:"";position:absolute;inset:var(--focus-gap);pointer-events:none;border:2px solid var(--green);
  border-radius:calc(var(--control-radius) - var(--control-border) - var(--focus-gap));
}
@media (hover:hover) and (pointer:fine){
  #clear-act:hover{color:var(--ink)}
  #acts label:not(:has(:checked)):hover,#cited summary:hover{color:var(--green);background:var(--bg)}
  #cited:has(#chosen:not(:empty)) summary:hover{background:color-mix(in srgb,var(--green) 8%,var(--green-bg))}
}
/* Allow for the sticky menu above the scrollable list, including its wrapped mobile layout. */
html:has(#cited[open]){scroll-padding-top:8rem;scroll-behavior:auto}
.findings{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,30rem),1fr));gap:.9rem;margin:0 0 1.5rem}
.finding{display:flex;flex-direction:column;gap:.55rem;overflow-wrap:anywhere}.finding[hidden]{display:none}
.finding header{display:flex;flex-wrap:wrap;align-items:baseline;gap:.5rem}.finding h3{margin:0;font-size:1.05rem;flex:1}
.finding .code{color:var(--soft)}.what,.act{margin:0}.act{font-size:.9rem;color:var(--soft)}
.tag{font-size:.72rem;font-weight:700;text-transform:uppercase;letter-spacing:.05em;padding:.12rem .5rem;border-radius:4px;background:var(--line);color:var(--soft)}
.tag.ok{background:var(--green-bg);color:var(--green)}.tag.open{background:var(--amber-bg);color:var(--amber)}
blockquote{margin:0;padding:.6rem .8rem;border-left:3px solid var(--line);background:var(--bg);font-family:Georgia,serif;font-size:.95rem;overflow-wrap:anywhere}
mark{background:var(--mark);color:inherit;padding:0 .15em;border-radius:2px}
dl{display:grid;grid-template-columns:repeat(3,1fr);gap:.5rem;margin:0;font-size:.85rem}dt{color:var(--soft);font-size:.75rem;text-transform:uppercase;letter-spacing:.04em}dd{margin:0}
details{font-size:.88rem;color:var(--soft)}summary{cursor:pointer}details p{margin:.4rem 0 0}
.comparison summary{color:var(--green);font-weight:600}
.comparison .reading{border-left:3px solid var(--line);margin-top:.75rem;padding-left:.75rem;color:var(--ink)}
.reading .sources{display:flex;flex-wrap:wrap;gap:.2rem .8rem}
.finding footer{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem .8rem;margin-top:auto;padding-top:.5rem;border-top:1px solid var(--line);font-size:.85rem}
.finding footer .links{flex:1 1 14rem}.finding footer code{color:var(--soft)}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.93rem;background:var(--panel)}table.narrow{max-width:36rem}
th,td{padding:.5rem .7rem;border-bottom:1px solid var(--line);text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
th:first-child,td:first-child{text-align:left;white-space:normal}th{color:var(--soft);font-weight:600;font-size:.8rem}
.steps{list-style:none;counter-reset:step;display:grid;grid-template-columns:repeat(auto-fit,minmax(14rem,1fr));gap:1rem;padding:0;margin:0 0 1.2rem}
.steps li{counter-increment:step;border-top:3px solid var(--green);padding-top:.6rem}.steps li::before{content:counter(step);color:var(--soft);font-size:.8rem}
.steps h3{margin:.1rem 0 .3rem;font-size:1.05rem}.steps p{margin:0;color:var(--soft);font-size:.93rem}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(16rem,1fr));gap:.9rem}.card h3{margin:0 0 .4rem}.card p{margin:0 0 .8rem;color:var(--soft);font-size:.95rem}
pre{margin:0 0 .7rem;padding:.6rem;background:var(--bg);border:1px solid var(--line);border-radius:6px;white-space:pre-wrap;word-break:break-word}
footer.page{max-width:68rem;margin:0 auto;padding:1.5rem 1rem 3rem;color:var(--soft);font-size:.88rem}
"""

LANG_JS = """
const root = document.documentElement;
const setLang = lang => { root.dataset.lang = lang; root.lang = lang; try { localStorage.setItem('lang', lang); } catch (error) {} };
let saved = null; try { saved = localStorage.getItem('lang'); } catch (error) {}
setLang(saved || ((navigator.language || 'pt').toLowerCase().startsWith('pt') ? 'pt' : 'en'));
document.getElementById('lang').onclick = () => setLang(root.dataset.lang === 'pt' ? 'en' : 'pt');
"""

INDEX_JS = """
document.getElementById('copy').onclick = () => {
  const text = document.getElementById('prompt').textContent;
  if (navigator.clipboard) navigator.clipboard.writeText(text);
};
"""

BOARD_JS = """
const DATA = window.CANDIDATES, ACTS = DATA.instruments, ALL = DATA.candidates;
const esc = text => String(text).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const both = (pt, en) => `<span class="pt">${pt}</span><span class="en">${en}</span>`;
const WHAT = [
  q => both(`Remete para «${q}», que não existe no texto.`, `Cites “${q}”, which does not exist in the text.`),
  q => both(`Remete para «${q}», que está revogado.`, `Cites “${q}”, which is repealed.`),
  q => both(`Remete para «${q}», que está suspenso.`, `Cites “${q}”, which is suspended.`),
  q => both(`Remete para «${q}», de um diploma sem nenhum artigo em vigor.`, `Cites “${q}”, of an act with no article left in force.`),
];
const TIER = {ai: ['IA', 'AI'], lawyer: ['Jurista', 'Lawyer'], person: ['Pessoa', 'Person']};
const VERDICT = {confirmed: ['confirmado', 'confirmed'], uncertain: ['incerto', 'uncertain'], rejected: ['rejeitado', 'rejected']};
const state = c => c.r.some(r => r[0] !== 'ai') ? 'people' : c.r.length ? 'ai' : 'open';
function matchesReading(c, wanted) {
  if (wanted === 'different') return Boolean(c.comparison);
  // The badge gives people priority. A candidate read by both counts in both filters.
  if (wanted === 'ai') return c.r.some(r => r[0] === 'ai');
  return wanted === '' || state(c) === wanted;
}
const STATE = {open: both('Por ler', 'Unread'), ai: both('Lido por IA', 'Read by AI'), people: both('Lido por pessoas', 'Read by people')};
const citedAct = c => c.t >= 0 ? c.t : c.s;
ALL.forEach(c => {
  const source = ACTS[c.s], target = ACTS[citedAct(c)];
  const repeal = c.repeal ? [c.repeal.act, c.repeal.cited_article, c.repeal.article, ...c.repeal.redirects.map(r => r.article)] : [];
  c.text = [c.i, c.w, source[0], source[1], target[0], target[1], c.q, ...repeal].join(' ').toLowerCase();
});
function repealEvidence(note) {
  if (!note) return '';
  const act = [note.act, note.article].filter(Boolean).map(esc).join(', ');
  const cited = note.cited_article ? esc(note.cited_article) + ' · ' : '';
  const date = note.effective_date ? ' · ' + both('com efeitos a', 'effective') + ' ' + esc(note.effective_date) : '';
  const clauses = note.redirects.map(r => `<details>
    <summary>${[r.annex, r.article].filter(Boolean).map(esc).join(', ')} · ${both('Remissões — verificar se há uma norma equivalente', 'References — check for an equivalent provision')}</summary>
    <blockquote lang="pt">${esc(r.text)}</blockquote>
  </details>`).join('');
  return `<p class="act">${cited}${both('Revogação segundo o DRE', 'DRE repeal note')} · <a href="${esc(note.url)}">${act || both('Diploma', 'Act')}</a>${date}</p>${clauses}`;
}
function comparison(c) {
  if (!c.comparison) return '';
  const entries = c.comparison.map(([note, urls], index) => {
    const [tier, verdict, by] = c.r[index];
    const sources = urls.map(url => {
      if (!/^https:\\/\\/(?:files\\.)?diariodarepublica\\.pt\\//.test(url)) return '';
      const label = url.includes('/dr/detalhe/') ? url.split('/dr/detalhe/')[1] : url.split('/').pop();
      return `<a href="${esc(url)}">${esc(label || url)}</a>`;
    }).join('');
    return `<div class="reading">
      <b>${both(...TIER[tier])} · ${both(...VERDICT[verdict])}</b> · ${esc(by)}
      <p>${esc(note)}</p>
      ${sources ? `<p class="sources">${both('Diplomas consultados', 'Acts checked')} ${sources}</p>` : ''}
    </div>`;
  }).join('');
  return `<details class="comparison"><summary>${both('Comparar leituras divergentes', 'Compare differing verdicts')}</summary>${entries}</details>`;
}
function card(c) {
  const source = ACTS[c.s], target = c.t >= 0 ? ACTS[c.t] : null, s = state(c);
  const context = esc(c.c).replace('⟦', '<mark>').replace('⟧', '</mark>');
  const cited = target ? `<p class="act">${both('Diploma citado', 'Act cited')}: <a href="${esc(target[2])}">${esc(target[0])}</a>, ${esc(target[1])}${target[3] ? ' · ' + both('sem artigos em vigor', 'no article in force') : ''}</p>` : '';
  const readings = c.r.map(r => `<div><dt>${both(...TIER[r[0]])}</dt><dd>${both(...VERDICT[r[1]])} · ${esc(r[2])}</dd></div>`).join('');
  const link = `${REVIEW}&finding=${encodeURIComponent(c.i)}&title=${encodeURIComponent(c.i + ': ')}`;
  return `<article class="finding">
  <header><span class="tag ${c.v ? 'ok' : s === 'open' ? 'open' : ''}">${c.v ? both('Verificado', 'Verified') : STATE[s]}</span><h3>${esc(c.w)}</h3></header>
  <p class="act"><a href="${esc(source[2])}">${esc(source[0])}</a>, ${esc(source[1])}</p>
  <p class="what">${WHAT[c.k](esc(c.q))}</p>
  <blockquote lang="pt">${context}</blockquote>
  ${cited}
  ${repealEvidence(c.repeal)}
  ${c.scope ? `<details><summary>${both('Verificar o alcance da revogação', 'Check the scope of the repeal')}</summary>
    <p>${both('A ressalva pode dizer respeito a outra disposição. Verifique o artigo e o número citados.', 'The qualification may concern a different provision. Check the cited article and paragraph.')}</p>
    ${c.scope.map(([url, line]) => `<blockquote lang="pt">${esc(line)}${line.length === 400 ? '…' : ''}</blockquote><p><a href="${esc(url)}">${both('Diploma revogatório', 'Repealing act')}</a></p>`).join('')}
  </details>` : ''}
  <dl>
    <div><dt>${both('Confiança do programa', 'Program confidence')}</dt><dd>${c.f === 'high' ? both('alta', 'high') : both('média', 'medium')}</dd></div>
    <div><dt>Lean</dt><dd>${c.l ? both('provado sobre os dados', 'proved on the data') : both('sem teorema', 'no theorem')}</dd></div>
    ${readings}
  </dl>
  ${comparison(c)}
  <footer><span class="links"><a href="${esc(source[2])}">${both('Texto consolidado', 'Consolidated text')}</a>${c.p ? ` · <a href="${esc(c.p)}">${both('Diploma publicado', 'Act as published')}</a>` : ''}${c.h ? ` · <a href="${esc(c.h)}">${both('Teorema em Lean', 'Lean theorem')}</a>` : ''}</span>
    <a class="button small" href="${link}">${both('Rever', 'Review')}</a><code>${esc(c.i)}</code></footer>
</article>`;
}
const get = id => document.getElementById(id);
// Keep the preposition "no" distinct from the abbreviations "n.º", "nº" and "n.o".
function fold(text) {
  return text.toLowerCase().replace(/\\bn(?:\\.?[º°]\\.?|\\.o?\\.?(?=\\s|\\d|$))/gu, ' ')
    .normalize('NFD').replace(/\\p{M}/gu, '');
}
const modern = text => text.replace(/cc(?=ao|oes)/g, 'c');
// Index both spellings so typing "protecç" still finds "protecção" before the word is complete.
const actNames = ACTS.map(([act, name]) => {
  const title = fold(act + ' ' + name);
  const variant = modern(title);
  return title === variant ? title : title + ' ' + variant;
});
const actNumbers = ACTS.map(([act]) => fold(act).trim().split(/\\s+/).pop());
const byAct = new Intl.Collator('pt', {numeric: true});
let selectedAct = null, baseMatches = [];
function actOption(id, n, retained = false) {
  const [act, name] = ACTS[id];
  const detail = retained ? both('Seleção atual', 'Current selection') : esc(name);
  return `<label><input type="radio" name="act" value="${id}"${selectedAct === id ? ' checked' : ''}>
    <span><span lang="pt-PT">${esc(act)}</span><small>${detail}</small></span><b>${n}</b></label>`;
}
function showActs(resetScroll = false) {
  // Count before applying the selection so a reviewer can switch acts, even at zero matches.
  const counts = new Map();
  for (const c of baseMatches) {
    const id = citedAct(c);
    counts.set(id, (counts.get(id) || 0) + 1);
  }
  const words = modern(fold(get('act-search').value)).split(/\\s+/).filter(Boolean);
  // For "6/2015", prefer the full number, then "6/2015/A", then substrings like "26/2015".
  function rank(id) {
    const number = actNumbers[id];
    if (words.includes(number)) return 2;
    return words.some(word => word.includes('/') && number.startsWith(word + '/')) ? 1 : 0;
  }
  const options = [...counts].filter(([id]) => words.every(word => actNames[id].includes(word)))
    .sort(([a, x], [b, y]) => rank(b) - rank(a) || y - x || byAct.compare(ACTS[a][0], ACTS[b][0]));
  // A new search narrows the choices, but does not change the active filter.
  const retain = selectedAct !== null && !options.some(([id]) => id === selectedAct);
  get('retained').innerHTML = retain ? actOption(selectedAct, counts.get(selectedAct) || 0, true) : '';
  get('options').innerHTML = options.map(([id, n]) => actOption(id, n)).join('');
  // Reveal the selection in the list without scrolling the surrounding page.
  if (resetScroll) {
    const current = !words.length && get('options').querySelector(':checked');
    get('options').scrollTop = current ? current.closest('label').offsetTop : 0;
  }
  get('no-acts').hidden = options.length > 0;
}
function updateFilters() {
  const words = get('search').value.toLowerCase().split(/\\s+/).filter(Boolean);
  const kind = get('kind').value, scope = get('scope').value, wanted = get('state').value, hideDead = get('dead').checked;
  baseMatches = ALL.filter(c =>
    (kind === '' || String(c.k) === kind) &&
    (scope === '' || (scope === 'other') === (c.t >= 0)) &&
    matchesReading(c, wanted) &&
    !(hideDead && c.t >= 0 && ACTS[c.t][3]) &&
    words.every(word => c.text.includes(word)));
  if (get('cited').open) showActs();
  render(true);
}
get('cited').onkeydown = event => {
  if (event.key === 'Escape' && get('cited').open && !event.isComposing) {
    get('cited').open = false;
    get('cited').querySelector('summary').focus();
  }
};
get('cited').ontoggle = () => {
  if (get('cited').open) return showActs(true);
  get('act-search').value = '';
  get('options').innerHTML = get('retained').innerHTML = '';
  get('no-acts').hidden = true;
};
get('act-search').oninput = () => showActs(true);
get('clear-act').onclick = () => {
  selectedAct = null;
  get('act-search').value = '';
  get('all-acts').checked = true;
  if (get('cited').open) showActs(true);
  render(true);
  get('cited').querySelector('summary').focus();
};
get('acts').onchange = event => {
  selectedAct = event.target.value === '' ? null : Number(event.target.value);
  // Leave the newly focused radio in place for arrow-key navigation.
  get('retained').innerHTML = '';
  render(true);
  // A long act number can wrap in the summary after the browser has moved focus.
  if (event.target.matches(':focus-visible')) {
    const label = event.target.closest('label');
    const target = label.offsetHeight <= label.parentElement.clientHeight ? label : event.target;
    target.scrollIntoView({block: 'nearest'});
  }
};
let shown = 0, matches = [];
function render(reset) {
  if (reset) {
    matches = selectedAct === null ? baseMatches : baseMatches.filter(c => citedAct(c) === selectedAct);
    get('clear-act').hidden = selectedAct === null;
    get('chosen').textContent = selectedAct === null ? '' : `${ACTS[selectedAct][0]} (${matches.length})`;
    shown = 0; get('list').innerHTML = '';
  }
  const next = matches.slice(shown, shown + 30);
  get('list').insertAdjacentHTML('beforeend', next.map(card).join(''));
  shown += next.length;
  get('count').innerHTML = both(`${shown} de ${matches.length} candidatos`, `${shown} of ${matches.length} candidates`);
  get('more').hidden = shown >= matches.length;
}
['search', 'kind', 'scope', 'state', 'dead'].forEach(id => get(id).addEventListener('input', updateFilters));
get('more').onclick = () => render(false);
get('compare').onclick = () => {
  get('state').value = 'different';
  updateFilters();
  get('state').focus();
};
// Prefer unread work until the last candidate is read. Direct links always show their candidate.
if (!ALL.some(c => !c.r.length)) get('state').value = '';
if (location.hash.startsWith('#F-')) { get('search').value = location.hash.slice(1); get('state').value = ''; }
updateFilters();
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--as-of", default="2026-12-10")
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "site")
    parser.add_argument("--readme", action="store_true", help="rewrite the progress bar at the top of README.md and write no page")
    args = parser.parse_args()
    nine = json.loads((ROOT / "reports" / args.as_of / "report.json").read_text(encoding="utf-8"))
    everything = ROOT / "reports" / f"{args.as_of}-all" / "report.json.gz"
    full = json.loads(gzip.decompress(everything.read_bytes())) if everything.exists() else None
    if full:
        # A parser fix can uncover a candidate in the nine codes before the next
        # full run. Keep it on the board, with its own proof and review status.
        listed = {d["id"] for d in full["defects"]}
        full["defects"].extend(d for d in nine["defects"] if d["id"] not in listed)
    read = verdicts(nine, args.as_of)
    lines = theorem_lines()
    proofs = {}
    for defect in nine["defects"]:
        theorem = (defect["formal"] or {}).get("theorem")
        if theorem in lines and defect["formal"]["kernel_checked"]:
            file, line = lines[theorem]
            proofs[defect["id"]] = (f"{REPO}/blob/main/{file}#L{line}", defect["classification"] == "verified_structural_defect")
    data = board_data(full or nine, read, proofs)
    if args.readme:
        line = readme_progress(data["candidates"])
        write_progress(ROOT / "README.md", line)
        print(f"README.md: {line}")
        return
    args.out.mkdir(parents=True, exist_ok=True)
    compact = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    (args.out / "candidates.json").write_text(compact, encoding="utf-8")
    # The same data as a script, so that the board also opens from a file, where fetch() is refused.
    (args.out / "candidates.js").write_text(f"window.CANDIDATES={compact};", encoding="utf-8")
    (args.out / "index.html").write_text(index(nine, full, read), encoding="utf-8")
    (args.out / "quadro.html").write_text(board(full or nine, data), encoding="utf-8")
    shutil.copyfile(ROOT / "docs" / "banner.jpg", args.out / "banner.jpg")  # the picture link previews show
    print(f"site: {args.out} (index.html, quadro.html, {len(data['candidates'])} candidates, {len(compact) // 1024} KiB of data)")


if __name__ == "__main__":
    main()
