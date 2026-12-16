"""Client for the Federal Register public API (no API key required).

Docs: https://www.federalregister.gov/developers/documentation/api/v1
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from datetime import date

import requests
from django.conf import settings

logger = logging.getLogger("repatdesk.notices")

SEARCH_TERM = '"Native American Graves Protection and Repatriation Act"'
FIELDS = [
    "abstract",
    "action",
    "agencies",
    "citation",
    "dates",
    "document_number",
    "html_url",
    "pdf_url",
    "publication_date",
    "raw_text_url",
    "title",
    "type",
]
PER_PAGE = 100
MAX_PAGES = 50


class FederalRegisterError(RuntimeError):
    pass


class FederalRegisterClient:
    def __init__(
        self,
        base_url: str | None = None,
        agency: str | None = None,
        timeout: int | None = None,
        session: requests.Session | None = None,
        retries: int = 3,
        backoff: float = 2.0,
    ) -> None:
        self.base_url = (base_url or settings.REPATDESK_FR_API_URL).rstrip("/")
        self.agency = agency if agency is not None else settings.REPATDESK_FR_AGENCY
        self.timeout = timeout or settings.REPATDESK_FR_TIMEOUT
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = settings.REPATDESK_USER_AGENT
        self.session.headers["Accept"] = "application/json"
        self.retries = retries
        self.backoff = backoff

    def _get(self, url: str, params=None) -> requests.Response:
        last_error: Exception | None = None
        for attempt in range(1, self.retries + 1):
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
                if response.status_code in (429, 500, 502, 503, 504):
                    raise FederalRegisterError(
                        f"Federal Register returned HTTP {response.status_code}"
                    )
                response.raise_for_status()
                return response
            except (requests.RequestException, FederalRegisterError) as exc:
                last_error = exc
                logger.warning("Federal Register request failed (attempt %s): %s", attempt, exc)
                if attempt < self.retries:
                    time.sleep(self.backoff * attempt)
        raise FederalRegisterError(str(last_error)) from last_error

    def search_params(self, since: date, until: date | None = None, page: int = 1) -> list:
        params: list[tuple[str, str]] = [
            ("per_page", str(PER_PAGE)),
            ("page", str(page)),
            ("order", "oldest"),
            ("conditions[term]", SEARCH_TERM),
            ("conditions[type][]", "NOTICE"),
            ("conditions[publication_date][gte]", since.isoformat()),
        ]
        if until:
            params.append(("conditions[publication_date][lte]", until.isoformat()))
        if self.agency:
            params.append(("conditions[agencies][]", self.agency))
        params.extend(("fields[]", field) for field in FIELDS)
        return params

    def iter_notices(self, since: date, until: date | None = None) -> Iterator[dict]:
        """Yield every matching document published on or after ``since``."""
        page = 1
        while page <= MAX_PAGES:
            response = self._get(
                f"{self.base_url}/documents.json", params=self.search_params(since, until, page)
            )
            payload = response.json()
            yield from payload.get("results") or []
            total_pages = int(payload.get("total_pages") or 1)
            if page >= total_pages or not payload.get("next_page_url"):
                return
            page += 1

    def fetch_text(self, url: str) -> str:
        if not url:
            return ""
        response = self._get(url)
        return response.text
