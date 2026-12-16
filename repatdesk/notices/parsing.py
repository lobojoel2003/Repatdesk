"""Turn Federal Register NAGPRA notice metadata into structured fields."""

from __future__ import annotations

import html
import re
from datetime import date, datetime, timedelta

from repatdesk.notices.models import NoticeType

TRANSFER_WAIT_DAYS = 30

_TYPE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"^\s*notice\s+of\s+inventory\s+completion", re.I),
        NoticeType.INVENTORY_COMPLETION,
    ),
    (
        re.compile(r"^\s*notice\s+of\s+intent\s+to\s+repatriate", re.I),
        NoticeType.INTENT_TO_REPATRIATE,
    ),
    (
        re.compile(r"^\s*notice\s+of\s+intended\s+disposition", re.I),
        NoticeType.INTENDED_DISPOSITION,
    ),
]
_CORRECTION = re.compile(r"\b(correction|amendment|amended)\b", re.I)
_STATE_CODE = re.compile(r"^[A-Z]{2}$")
_ON_OR_AFTER = re.compile(r"on\s+or\s+after\s+([A-Z][a-z]+\.?\s+\d{1,2},\s+\d{4})", re.I)
_TAGS = re.compile(r"<[^>]+>")
_WS = re.compile(r"[ \t\r\f\v]+")
_BLANK_LINES = re.compile(r"\n{3,}")

NAGPRA_MARKERS = (
    "native american graves protection and repatriation act",
    "nagpra",
)


def classify_title(title: str) -> tuple[str, bool]:
    """Return ``(notice_type, is_correction)`` for a notice title."""
    notice_type = NoticeType.OTHER
    for pattern, kind in _TYPE_PATTERNS:
        if pattern.search(title or ""):
            notice_type = kind
            break
    head = (title or "").split(":", 1)[0]
    return notice_type, bool(_CORRECTION.search(head))


def is_nagpra_notice(title: str, abstract: str = "", action: str = "") -> bool:
    if classify_title(title)[0] != NoticeType.OTHER:
        return True
    haystack = f"{title} {abstract} {action}".lower()
    return any(marker in haystack for marker in NAGPRA_MARKERS)


def parse_institution(title: str) -> tuple[str, str, str]:
    """Split ``"Notice of ...: Name, City, ST"`` into name, city and state.

    Institution names often contain commas ("U.S. Department of the
    Interior, Bureau of Land Management, ..."), so city and state are only
    taken from the end when the last part is a two-letter state code.
    """
    if not title or ":" not in title:
        return "", "", ""
    rest = title.split(":", 1)[1].strip()
    rest = re.sub(r"[;,]?\s*(correction|amendment)\s*$", "", rest, flags=re.I).strip()
    rest = rest.rstrip(". ")
    parts = [p.strip() for p in rest.split(",") if p.strip()]
    if len(parts) >= 3 and _STATE_CODE.match(parts[-1]):
        return ", ".join(parts[:-2]), parts[-2], parts[-1]
    return rest, "", ""


def _parse_long_date(text: str) -> date | None:
    cleaned = " ".join(text.replace(".", "").split())
    cleaned = re.sub(r"^Sept\b", "Sep", cleaned, flags=re.I)
    for fmt in ("%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def parse_transfer_date(*texts: str) -> date | None:
    """Find "may occur on or after <date>" in the DATES section or full text."""
    for text in texts:
        if not text:
            continue
        match = _ON_OR_AFTER.search(text)
        if match:
            parsed = _parse_long_date(match.group(1))
            if parsed:
                return parsed
    return None


def earliest_transfer(
    publication_date: date, dates_text: str = "", full_text: str = ""
) -> tuple[date, str]:
    """Earliest date repatriation or disposition may occur, and where it came from."""
    parsed = parse_transfer_date(dates_text, full_text)
    if parsed and parsed >= publication_date:
        return parsed, "Stated in the notice"
    return (
        publication_date + timedelta(days=TRANSFER_WAIT_DAYS),
        f"Computed: publication + {TRANSFER_WAIT_DAYS} days",
    )


def html_to_text(markup: str) -> str:
    """Reduce the Federal Register ``raw_text_url`` payload to plain text."""
    if not markup:
        return ""
    text = _TAGS.sub("", markup)
    text = html.unescape(text)
    text = _WS.sub(" ", text)
    text = "\n".join(line.strip() for line in text.splitlines())
    return _BLANK_LINES.sub("\n\n", text).strip()


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None
