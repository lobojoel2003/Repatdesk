import pytest

from repatdesk.core.models import WatchTerm
from repatdesk.notices.matching import compile_terms, highlight, match_text, term_pattern


def terms(*items):
    return compile_terms(
        [
            WatchTerm(term=t, category=c, active=a)
            for t, c, a in [(*i, True) if len(i) == 2 else i for i in items]
        ]
    )


def test_named_match_beats_area_match():
    watch, exclude = terms(("Example Tribal Nation", "tribe"), ("Lone Pine County", "county"))
    level, details = match_text(
        {
            "title": "Notice",
            "abstract": "",
            "full_text": "removed from Lone Pine County ... and the Example Tribal Nation.",
        },
        watch,
        exclude,
    )
    assert level == "named"
    assert [d["term"] for d in details] == ["Example Tribal Nation", "Lone Pine County"]


def test_area_only_match():
    watch, exclude = terms(("Example Tribal Nation", "tribe"), ("Lone Pine County", "county"))
    level, details = match_text({"full_text": "found in Lone Pine County"}, watch, exclude)
    assert level == "area"
    assert details[0]["level"] == "area"


def test_no_match():
    watch, exclude = terms(("Example Tribal Nation", "tribe"))
    assert match_text({"full_text": "nothing relevant"}, watch, exclude) == ("none", [])


def test_word_boundaries_and_case():
    watch, exclude = terms(("Ute", "tribe"))
    assert match_text({"full_text": "the minutes were computed"}, watch, exclude)[0] == "none"
    assert match_text({"full_text": "the UTE Indian Tribe"}, watch, exclude)[0] == "named"


def test_whitespace_and_line_breaks_inside_a_name():
    watch, exclude = terms(("Example Tribal Nation", "tribe"))
    level, _ = match_text({"full_text": "the Example\nTribal   Nation"}, watch, exclude)
    assert level == "named"


def test_exclusion_phrases_are_ignored():
    watch, exclude = terms(("Cheyenne", "tribe"), ("Northern Cheyenne", "exclude"))
    level, _ = match_text({"full_text": "the Northern Cheyenne Tribe"}, watch, exclude)
    assert level == "none"
    level, details = match_text(
        {"full_text": "the Northern Cheyenne Tribe and the Cheyenne and Arapaho Tribes"},
        watch,
        exclude,
    )
    assert level == "named" and details[0]["count"] == 1


def test_inactive_terms_are_skipped():
    watch, exclude = terms(("Example Tribal Nation", "tribe", False))
    assert watch == [] and exclude == []


def test_snippets_are_limited_and_labelled():
    watch, exclude = terms(("Nation", "tribe"))
    text = " ".join(["the Nation"] * 10)
    _, details = match_text({"title": "Nation", "full_text": text}, watch, exclude)
    assert details[0]["count"] == 11
    assert len(details[0]["snippets"]) == 3
    assert details[0]["snippets"][0]["field"] == "Title"


def test_highlight_escapes_html_and_marks_terms():
    html = highlight("<script>x</script> Example Tribal Nation", ["Example Tribal Nation"])
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "<mark>Example Tribal Nation</mark>" in html


def test_highlight_without_terms_escapes():
    assert highlight("<b>", []) == "&lt;b&gt;"
    assert highlight("", ["x"]) == ""


@pytest.mark.parametrize("term", ["St. Mary's", "Ho-Chunk", "Pueblo of Zuni (A:shiwi)"])
def test_term_pattern_handles_punctuation(term):
    assert term_pattern(term).search(f"text {term} text")
