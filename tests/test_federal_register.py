from datetime import date

import pytest
import requests
import responses

from repatdesk.notices.federal_register import FederalRegisterClient, FederalRegisterError
from tests.conftest import load_fixture

API = "https://fr.test/api/v1/documents.json"


def make_client(**kw):
    return FederalRegisterClient(base_url="https://fr.test/api/v1", backoff=0, **kw)


def test_search_params_cover_agency_type_term_and_fields(settings):
    params = make_client().search_params(date(2026, 1, 1), date(2026, 2, 1), page=3)
    as_dict = {}
    for key, value in params:
        as_dict.setdefault(key, []).append(value)
    assert as_dict["conditions[agencies][]"] == ["national-park-service"]
    assert as_dict["conditions[type][]"] == ["NOTICE"]
    assert as_dict["conditions[publication_date][gte]"] == ["2026-01-01"]
    assert as_dict["conditions[publication_date][lte]"] == ["2026-02-01"]
    assert as_dict["page"] == ["3"]
    assert (
        "Native American Graves Protection and Repatriation Act" in as_dict["conditions[term]"][0]
    )
    assert {"document_number", "raw_text_url", "dates"} <= set(as_dict["fields[]"])


@responses.activate
def test_iter_notices_follows_pagination():
    responses.get(API, json=load_fixture("fr_search_page1.json"))
    responses.get(API, json=load_fixture("fr_search_page2.json"))
    results = list(make_client().iter_notices(date(2026, 3, 1)))
    assert [r["document_number"] for r in results] == [
        "2026-04001",
        "2026-04002",
        "2026-04100",
        "2026-04101",
    ]
    assert len(responses.calls) == 2
    assert "page=2" in responses.calls[1].request.url


@responses.activate
def test_retries_on_server_errors_then_succeeds():
    responses.get(API, status=503)
    responses.get(API, json={"results": [], "total_pages": 0})
    assert list(make_client().iter_notices(date(2026, 3, 1))) == []
    assert len(responses.calls) == 2


@responses.activate
def test_raises_after_exhausting_retries():
    responses.get(API, status=500)
    with pytest.raises(FederalRegisterError):
        list(make_client(retries=2).iter_notices(date(2026, 3, 1)))
    assert len(responses.calls) == 2


@responses.activate
def test_network_errors_are_wrapped():
    responses.get(API, body=requests.ConnectionError("boom"))
    with pytest.raises(FederalRegisterError, match="boom"):
        list(make_client(retries=1).iter_notices(date(2026, 3, 1)))


@responses.activate
def test_fetch_text_and_user_agent():
    responses.get("https://fr.test/text.txt", body="hello")
    client = make_client()
    assert client.fetch_text("https://fr.test/text.txt") == "hello"
    assert client.fetch_text("") == ""
    assert "Repatdesk" in responses.calls[0].request.headers["User-Agent"]
