"""Find notices that name the tribe or mention the areas it claims.

Matching is phrase based, case-insensitive and respects word boundaries,
so "Ute" does not match "Utes" inside "minutes", and exclusion phrases let
an office ignore names that contain its own (e.g. exclude "Northern
Cheyenne" when watching for "Cheyenne").
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from django.utils.html import escape
from django.utils.safestring import SafeString, mark_safe

from repatdesk.core.models import WatchTerm
from repatdesk.notices.models import MatchLevel

FIELDS = (("title", "Title"), ("abstract", "Summary"), ("full_text", "Full text"))
SNIPPET_RADIUS = 90
MAX_SNIPPETS = 3


@dataclass(frozen=True)
class CompiledTerm:
    term: str
    category: str
    pattern: re.Pattern[str]

    @property
    def level(self) -> str:
        if self.category in WatchTerm.NAMED_CATEGORIES:
            return MatchLevel.NAMED
        return MatchLevel.AREA


def term_pattern(term: str) -> re.Pattern[str]:
    words = [re.escape(word) for word in term.split()]
    body = r"[\s\-–—]+".join(words) if words else re.escape(term)
    return re.compile(rf"(?<![\w]){body}(?![\w])", re.IGNORECASE)


def compile_terms(terms: Iterable[WatchTerm]) -> tuple[list[CompiledTerm], list[re.Pattern[str]]]:
    watch: list[CompiledTerm] = []
    exclude: list[re.Pattern[str]] = []
    for item in terms:
        text = (item.term or "").strip()
        if not text or not item.active:
            continue
        if item.category == WatchTerm.Category.EXCLUDE:
            exclude.append(term_pattern(text))
        else:
            watch.append(CompiledTerm(text, item.category, term_pattern(text)))
    return watch, exclude


def load_terms() -> tuple[list[CompiledTerm], list[re.Pattern[str]]]:
    return compile_terms(WatchTerm.objects.filter(active=True))


def _mask(text: str, exclusions: list[re.Pattern[str]]) -> str:
    """Blank out excluded phrases while keeping offsets stable."""
    for pattern in exclusions:
        text = pattern.sub(lambda m: " " * len(m.group(0)), text)
    return text


def _snippet(original: str, start: int, end: int) -> str:
    left = max(0, start - SNIPPET_RADIUS)
    right = min(len(original), end + SNIPPET_RADIUS)
    snippet = " ".join(original[left:right].split())
    prefix = "…" if left > 0 else ""
    suffix = "…" if right < len(original) else ""
    return f"{prefix}{snippet}{suffix}"


def match_text(
    fields: dict[str, str],
    terms: list[CompiledTerm],
    exclusions: list[re.Pattern[str]],
) -> tuple[str, list[dict]]:
    """Return the strongest match level and per-term details."""
    details: list[dict] = []
    level = MatchLevel.NONE
    for term in terms:
        hits = 0
        snippets: list[dict] = []
        for field, label in FIELDS:
            original = fields.get(field) or ""
            if not original:
                continue
            masked = _mask(original, exclusions)
            for found in term.pattern.finditer(masked):
                hits += 1
                if len(snippets) < MAX_SNIPPETS:
                    snippets.append(
                        {"field": label, "text": _snippet(original, found.start(), found.end())}
                    )
        if hits:
            details.append(
                {
                    "term": term.term,
                    "category": term.category,
                    "level": str(term.level),
                    "count": hits,
                    "snippets": snippets,
                }
            )
            if term.level == MatchLevel.NAMED:
                level = MatchLevel.NAMED
            elif level == MatchLevel.NONE:
                level = MatchLevel.AREA
    details.sort(key=lambda d: (d["level"] != MatchLevel.NAMED, -d["count"], d["term"]))
    return str(level), details


def match_notice(notice, terms=None, exclusions=None) -> tuple[str, list[dict]]:
    if terms is None or exclusions is None:
        terms, exclusions = load_terms()
    return match_text(
        {"title": notice.title, "abstract": notice.abstract, "full_text": notice.full_text},
        terms,
        exclusions,
    )


def highlight(text: str, words: Iterable[str]) -> SafeString:
    """Escape ``text`` and wrap each watched phrase in ``<mark>``."""
    words = [w for w in words if w]
    if not text:
        return mark_safe("")
    if not words:
        return escape(text)
    combined = re.compile(
        "|".join(f"(?:{term_pattern(w).pattern})" for w in sorted(words, key=len, reverse=True)),
        re.IGNORECASE,
    )
    out: list[str] = []
    cursor = 0
    for found in combined.finditer(text):
        out.append(escape(text[cursor : found.start()]))
        out.append(f"<mark>{escape(found.group(0))}</mark>")
        cursor = found.end()
    out.append(escape(text[cursor:]))
    return mark_safe("".join(out))  # noqa: S308 - every piece is escaped above
