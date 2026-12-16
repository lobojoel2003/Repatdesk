from datetime import date

import pytest

from repatdesk.notices import parsing
from repatdesk.notices.models import NoticeType


@pytest.mark.parametrize(
    ("title", "kind", "correction"),
    [
        (
            "Notice of Inventory Completion: University of Kansas, Lawrence, KS",
            NoticeType.INVENTORY_COMPLETION,
            False,
        ),
        (
            "Notice of Intent To Repatriate Cultural Items: Field Museum, Chicago, IL",
            NoticeType.INTENT_TO_REPATRIATE,
            False,
        ),
        (
            "Notice of Intent to Repatriate: Museum X, Town, NM",
            NoticeType.INTENT_TO_REPATRIATE,
            False,
        ),
        (
            "Notice of Intended Disposition: U.S. Department of Agriculture, Forest Service, X, ID",
            NoticeType.INTENDED_DISPOSITION,
            False,
        ),
        (
            "Notice of Inventory Completion Amendment: Museum Y, Town, CO",
            NoticeType.INVENTORY_COMPLETION,
            True,
        ),
        (
            "Notice of Intent To Repatriate Cultural Items; Correction: Museum Z, Town, AZ",
            NoticeType.INTENT_TO_REPATRIATE,
            True,
        ),
        ("Boundary Advisory Board; Notice of Public Meeting", NoticeType.OTHER, False),
    ],
)
def test_classify_title(title, kind, correction):
    assert parsing.classify_title(title) == (kind, correction)


def test_correction_word_in_institution_name_is_not_a_correction():
    # Only the heading before the colon decides; a museum named for "amendment" is not one.
    assert parsing.classify_title(
        "Notice of Inventory Completion: Fifth Amendment Historical Society, Town, VA"
    ) == (NoticeType.INVENTORY_COMPLETION, False)


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        (
            "Notice of Inventory Completion: University of Kansas, Lawrence, KS",
            ("University of Kansas", "Lawrence", "KS"),
        ),
        (
            "Notice of Inventory Completion: U.S. Department of the Interior, Bureau of Land "
            "Management, Wyoming State Office, Cheyenne, WY",
            (
                "U.S. Department of the Interior, Bureau of Land Management, Wyoming State Office",
                "Cheyenne",
                "WY",
            ),
        ),
        (
            "Notice of Intent To Repatriate Cultural Items: Some Museum; Correction",
            ("Some Museum", "", ""),
        ),
        (
            "Notice of Inventory Completion: The Ohio History Connection, Columbus, OH.",
            ("The Ohio History Connection", "Columbus", "OH"),
        ),
        ("Boundary Advisory Board meeting", ("", "", "")),
    ],
)
def test_parse_institution(title, expected):
    assert parsing.parse_institution(title) == expected


def test_parse_transfer_date_from_dates_section():
    text = "Repatriation of the cultural items in this notice may occur on or after April 6, 2026."
    assert parsing.parse_transfer_date(text) == date(2026, 4, 6)


def test_parse_transfer_date_abbreviated_month_and_full_text_fallback():
    assert parsing.parse_transfer_date("", "may occur on or after Sept. 3, 2025") == date(
        2025, 9, 3
    )
    assert parsing.parse_transfer_date(
        "", "disposition may occur on or after Dec. 3, 2025"
    ) == date(2025, 12, 3)


def test_earliest_transfer_prefers_notice_then_computes():
    published = date(2026, 3, 6)
    stated = parsing.earliest_transfer(published, "may occur on or after April 10, 2026")
    assert stated == (date(2026, 4, 10), "Stated in the notice")
    computed = parsing.earliest_transfer(published, "")
    assert computed == (date(2026, 4, 5), "Computed: publication + 30 days")


def test_earliest_transfer_ignores_dates_before_publication():
    published = date(2026, 3, 6)
    result = parsing.earliest_transfer(published, "may occur on or after January 1, 2020")
    assert result[0] == date(2026, 4, 5)


def test_html_to_text_strips_markup_and_entities():
    text = parsing.html_to_text(
        "<html><body><pre>A &amp; B\n\n\n\n<b>C</b>   D</pre></body></html>"
    )
    assert text == "A & B\n\nC D"


def test_is_nagpra_notice():
    assert parsing.is_nagpra_notice("Notice of Inventory Completion: X, Y, KS")
    assert parsing.is_nagpra_notice(
        "Some title", "under the Native American Graves Protection and Repatriation Act"
    )
    assert not parsing.is_nagpra_notice(
        "Boundary Advisory Board; Notice of Public Meeting", "Trail maintenance"
    )


def test_parse_date():
    assert parsing.parse_date("2026-03-06") == date(2026, 3, 6)
    assert parsing.parse_date("nonsense") is None
    assert parsing.parse_date(None) is None
