import pytest
import source_format as sf
from conftest import CLEAN


def test_parses_all_six_fields():
    v = sf.parse_source(CLEAN)
    assert set(v) == {"name", "subtitle", "promotionalText", "keywords",
                      "description", "whatsNew"}
    assert v["name"] == "Rally Coach"


@pytest.mark.parametrize("heading", [
    "## What's New (4000)",
    "## What’s New",          # curly apostrophe
    "## Whats New (4000)",
    "### WHAT'S NEW",
])
def test_heading_annotation_and_punctuation_are_ignored(heading):
    v = sf.parse_source(f"{heading}\n```\nhello\n```\n")
    assert v == {"whatsNew": "hello"}


def test_unknown_heading_does_not_capture_the_following_fence():
    v = sf.parse_source("## Notes\n```\nignore me\n```\n\n## Name\n```\nKeep\n```\n")
    assert v == {"name": "Keep"}


def test_multiline_value_keeps_internal_blank_lines():
    v = sf.parse_source("## Description\n```\npara one\n\npara two\n```\n")
    assert v["description"] == "para one\n\npara two"


def test_unclosed_fence_is_an_error():
    with pytest.raises(sf.SourceError):
        sf.parse_source("## Name\n```\nRally Coach\n")


def test_lengths_agree_within_the_bmp():
    assert sf.lengths("abc") == (3, 3)
    assert sf.lengths("卓球") == (2, 2)


def test_lengths_diverge_above_the_bmp():
    points, units = sf.lengths("a🎾")
    assert (points, units) == (2, 3)
    assert sf.non_bmp("a🎾") == ["🎾"]


def test_locale_files_skips_underscore_prefixed(tmp_path):
    (tmp_path / "en-US.md").write_text("x")
    (tmp_path / "_template.md").write_text("x")
    assert [p.name for p in sf.locale_files(tmp_path)] == ["en-US.md"]
