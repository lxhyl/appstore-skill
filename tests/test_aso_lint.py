import pytest
from conftest import CLEAN, run_script, swap, write_source


def lint(project, *extra):
    return run_script("aso-lint.py", *extra, cwd=project)


def lint_with(project, heading, value, *extra):
    write_source(project, text=swap(CLEAN, heading, value))
    return lint(project, *extra)


def test_clean_source_passes(project):
    r = lint(project)
    assert r.returncode == 0, r.stdout + r.stderr


# ── errors ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("mark", [
    "Swing your Apple Watch",   # the actual v1.1 rejection
    "애플워치와 함께",
    "アップルウォッチ対応",
    "苹果手表适配",
    "Better than Nintendo Wii",
])
def test_trademark_in_subtitle_is_an_error(project, mark):
    r = lint_with(project, "Subtitle", mark)
    assert r.returncode == 1
    assert "5.2.5" in r.stderr


@pytest.mark.parametrize("allowed", [
    "Works on your Watch",      # the generic noun is fine
    "Track on iPhone",          # referential use is explicitly permitted
    "Auch fur die Uhr",
])
def test_generic_noun_and_iphone_are_not_flagged(project, allowed):
    r = lint_with(project, "Subtitle", allowed)
    assert r.returncode == 0, r.stderr


def test_trademark_in_description_is_only_a_warning(project):
    r = lint_with(project, "Description", "Not affiliated with Apple in any way.")
    assert r.returncode == 0
    assert "WARN" in r.stdout


def test_over_limit_is_an_error(project):
    r = lint_with(project, "Subtitle", "x" * 31)
    assert r.returncode == 1
    assert "limit 30" in r.stderr


def test_non_bmp_character_is_an_error(project):
    r = lint_with(project, "Subtitle", "Score every rally 🎾")
    assert r.returncode == 1
    assert "non-BMP" in r.stderr


def test_space_adjacent_to_comma_is_an_error(project):
    r = lint_with(project, "Keywords", "badminton, tennis,racket")
    assert r.returncode == 1
    assert "space adjacent to a comma" in r.stderr


def test_duplicate_keyword_is_an_error(project):
    r = lint_with(project, "Keywords", "badminton,tennis,badminton")
    assert r.returncode == 1
    assert "repeats" in r.stderr


def test_empty_keyword_term_is_an_error(project):
    r = lint_with(project, "Keywords", "badminton,,tennis")
    assert r.returncode == 1
    assert "empty term" in r.stderr


def test_keyword_repeating_the_name_is_an_error(project):
    """The fields are indexed separately — a repeat is ~15 wasted characters."""
    r = lint_with(project, "Keywords", "rally,tennis,racket")
    assert r.returncode == 1
    assert "already appears in name or subtitle" in r.stderr


def test_literal_app_keyword_is_an_error(project):
    r = lint_with(project, "Keywords", "app,tennis,racket")
    assert r.returncode == 1
    assert "'app'" in r.stderr


def test_missing_section_is_an_error(project):
    write_source(project, text=CLEAN.split("## What's New")[0])
    r = lint(project)
    assert r.returncode == 1
    assert "missing section" in r.stderr


# ── warnings ─────────────────────────────────────────────────────────────────

def test_underused_keywords_warn_but_pass(project):
    r = lint_with(project, "Keywords", "badminton,tennis")
    assert r.returncode == 0
    assert "/100 characters" in r.stdout


def test_plural_and_singular_pair_warns(project):
    r = lint_with(project, "Keywords", "racket,rackets,smash,drill,league,volley")
    assert r.returncode == 0
    assert "stems" in r.stdout


def test_multi_word_phrase_warns(project):
    r = lint_with(project, "Keywords", "badminton drills,tennis,smash")
    assert r.returncode == 0
    assert "multi-word phrase" in r.stdout


def test_strict_turns_warnings_into_failure(project):
    r = lint_with(project, "Keywords", "badminton,tennis", "--strict")
    assert r.returncode == 1


def test_short_cjk_subtitle_warns(tmp_path):
    write_source(tmp_path, locale="ja", text=swap(CLEAN, "Subtitle", "試合を記録"))
    r = lint(tmp_path, "--locales", "ja")
    assert r.returncode == 0
    assert "/30 characters" in r.stdout


def test_latin_subtitle_does_not_get_the_cjk_warning(project):
    r = lint(project)
    assert "/30 characters" not in r.stdout
