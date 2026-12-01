"""Quote checks in code: deterministic, free, milliseconds. No LLM here.

The R6 answer ends with an evidence block (prompt: groundwork/llm/answer.py GUARDED_SYSTEM_PROMPT):

    The rollback owner is Priya Shah [dsid_aaa...].
    EVIDENCE:
    [dsid_aaa...] "Rollback owner for perf-canary: Priya Shah, platform team."

split_answer() separates the body (what users and the judge read) from the quotes. check_quotes() accepts a quote only
if, after normalising case, spacing and punctuation on both sides (comparison and unit symbols < > = % $ + are kept),
it appears inside the document it names, as whole tokens. Exact match, not fuzzy: "exact quote" is the product's
promise. Normalising is needed because the model reflows lines and swaps curly/straight quotes, which changes no words.
A quote under 5 words must be a whole line of the document (a list item or table row).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

DOC_ID = r"dsid_[0-9a-f]{32}"
MIN_QUOTE_WORDS = 5  # a shorter fragment ("Priya Shah", "yes") matches almost anywhere and proves nothing...
MIN_LINE_WORDS = 2  # ...unless it is a whole line of the document (a list item or table row), at least 2 words
LIST_MARKER = re.compile(r"^\s*(?:[-*+•]|\d+[.)])\s+")

# The line that starts the evidence block: "EVIDENCE:", also "**Evidence:**" or "## Evidence" (models add markdown).
EVIDENCE_LINE = re.compile(r"^\s*(?:#{1,6}\s*)?\**\s*evidence\s*\**\s*:?\s*\**\s*$", re.IGNORECASE | re.MULTILINE)
# One evidence line: optional list marker, [dsid_...] (brackets optional), optional separator, then a quoted text.
QUOTE_LINE = re.compile(rf"^\s*(?:[-*]|\d+[.)])?\s*\[?({DOC_ID})\]?\s*[:|\-–—]?\s*[\"“](.+)[\"”]\s*$")
CITATION = re.compile(rf"\s*\[(?:\s*,?\s*{DOC_ID})+\s*\]")
REFUSAL = re.compile(r"cannot be answered from the available documents", re.IGNORECASE)
REFUSAL_TEXT = ("This question cannot be answered from the available documents: the retrieved documents do not "
                "contain verifiable evidence for an answer.")

# Line prefixes kept apart from the sentences: list markers and headings.
PREFIX = re.compile(r"^(\s*(?:[-*+]|\d+[.)]|#{1,6})\s+)")
# A sentence ends at . ! ? (plus any citations right after it), before whitespace and a capital, digit or markdown.
SENTENCE_END = re.compile(rf"([.!?](?:\s*\[(?:\s*,?\s*{DOC_ID})+\s*\])*)\s+(?=[A-Z0-9*\"'(“])")


@dataclass
class Quote:
    doc_id: str
    text: str
    found: bool = False
    reason: str = ""  # why it failed: "too short", "not in document", "document not retrieved"


@dataclass
class Unit:
    """One sentence (or list item) of the answer body; the support judge gives each one a verdict."""
    n: int  # 1-based number shown to the judge
    line: int  # index of the body line it came from
    text: str
    verdict: str = ""  # supported | unsupported | conflict | no_claim (set by verify.py)
    why: str = ""


def normalize(text: str) -> str:
    """Lowercase; comparison and unit symbols (< > = % $ +) kept as their own tokens, so "<128" never matches
    ">128" (R6 probe fix); every other run of non-letters/digits becomes one space. Applied to quote and document
    alike."""
    text = re.sub(r"([<>=%$+])", r" \1 ", text.lower().replace("≤", "<=").replace("≥", ">="))
    return " ".join(re.sub(r"[^0-9a-z<>=%$+]+", " ", text).split())


def word_count(normalized: str) -> int:
    """Words and numbers only: symbols don't make a fragment long enough to prove anything."""
    return sum(1 for t in normalized.split() if re.search(r"[0-9a-z]", t))


def doc_lines(content: str) -> set[str]:
    """The document's lines, normalized, list markers removed: the units a short quote may match as a whole."""
    lines = (LIST_MARKER.sub("", line, count=1) for line in content.splitlines())
    return {n for n in (normalize(line) for line in lines) if n}


def split_answer(text: str) -> tuple[str, list[Quote]]:
    """(body, quotes). Without an evidence block: the whole text is the body and there are no quotes."""
    m = None
    for m in EVIDENCE_LINE.finditer(text):  # the last marker wins: "evidence" could also be a word in the body
        pass
    if m is None:
        return text.strip(), []
    body, block = text[:m.start()].strip(), text[m.end():]
    quotes = []
    for line in block.splitlines():
        q = QUOTE_LINE.match(line)
        if q:
            quotes.append(Quote(doc_id=q.group(1), text=q.group(2).strip()))
    return body, quotes


def strip_evidence(text: str) -> str:
    """The body only (for the judge, the submission and the UI)."""
    return split_answer(text)[0]


def quote_found(quote: str, content: str) -> bool:
    """Whole tokens only (padded with spaces): "< 128" must not match inside "< 1280"."""
    return f" {normalize(quote)} " in f" {normalize(content)} "


def check_quotes(quotes: list[Quote], docs: list[dict]) -> list[Quote]:
    """Marks each quote found or not. A reused doc_id (4 in the dataset) can name two documents: either may hold it.

    Length rule (R6 probe fix): a quote of MIN_QUOTE_WORDS+ words may be any part of the document; a shorter one is
    accepted only when it is a whole line of the document (a list item or table row such as "- short: <128"), at least
    2 words. The probe showed 14 of 15 failed quotes were exact whole lines rejected as too short."""
    by_id: dict[str, list[str]] = {}
    for d in docs:
        by_id.setdefault(d["doc_id"], []).append(d["content"])
    for q in quotes:
        norm = normalize(LIST_MARKER.sub("", q.text.strip(), count=1))
        words = word_count(norm)
        if q.doc_id not in by_id:
            q.found, q.reason = False, "document not retrieved"
        elif words >= MIN_QUOTE_WORDS:
            q.found = any(quote_found(q.text, c) for c in by_id[q.doc_id])
            q.reason = "" if q.found else "not in document"
        elif words >= MIN_LINE_WORDS and any(norm in doc_lines(c) for c in by_id[q.doc_id]):
            q.found, q.reason = True, ""
        else:
            q.found = False
            q.reason = (f"too short (under {MIN_QUOTE_WORDS} words and not a whole line of the document)"
                        if words >= MIN_LINE_WORDS else f"too short (under {MIN_LINE_WORDS} words)")
    return quotes


def split_units(body: str) -> list[Unit]:
    """The body's sentences and list items, numbered, each remembering its line (for pruning)."""
    units: list[Unit] = []
    for i, line in enumerate(body.splitlines()):
        content = PREFIX.sub("", line, count=1).strip()
        if not content:
            continue
        for sentence in split_sentences(content):
            units.append(Unit(n=len(units) + 1, line=i, text=sentence))
    return units


def split_sentences(text: str) -> list[str]:
    parts, start = [], 0
    for m in SENTENCE_END.finditer(text):
        parts.append(text[start:m.end(1)].strip())
        start = m.end()
    parts.append(text[start:].strip())
    return [p for p in parts if p]


def prune(body: str, units: list[Unit], keep: set[str] = frozenset({"supported", "no_claim"})) -> str:
    """The body without the sentences whose verdict is not in `keep`. Lines left empty are dropped; list markers and
    headings stay with their line."""
    by_line: dict[int, list[Unit]] = {}
    for u in units:
        by_line.setdefault(u.line, []).append(u)
    out = []
    for i, line in enumerate(body.splitlines()):
        if i not in by_line:
            out.append(line)
            continue
        kept = [u.text for u in by_line[i] if u.verdict in keep]
        if kept:
            m = PREFIX.match(line)
            out.append((m.group(1) if m else "") + " ".join(kept))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def is_refusal(body: str) -> bool:
    return bool(REFUSAL.search(body))


def strip_citations(text: str) -> str:
    return CITATION.sub("", text).strip()
