#!/usr/bin/env python3
"""Gate `source/<locale>.md` before it ever reaches App Store Connect.

A review round-trip costs 24-48h, so every rejection cause that CAN be checked
locally IS checked locally. This encodes the ones that have actually bitten:
trademark tokens in metadata (guideline 5.2.5), character overruns, and wasted
keyword characters.

ERRORS (exit 1)
  - structure: all six sections present, each with a fenced value
  - character limits, counted as BOTH code points and UTF-16 units
  - non-BMP characters (emoji) — they make the two counts diverge
  - keyword format: no space adjacent to a comma, no empty or duplicate term,
    no term already used in that locale's name or subtitle, no "app"
  - trademarks in name / subtitle / keywords

WARNINGS (exit 0, unless --strict)
  - under-utilisation: keywords < 90 chars, CJK subtitle < 20 chars
  - multi-word keyword phrases (allowed, but every space is a spent character)
  - Latin plural+singular pairs (Apple stems; keep one form)
  - bare generic terms
  - trademarks in description / promotionalText / whatsNew (context can be innocent)
  - whatsNew identical to the committed HEAD version — stale release notes

Usage:
  python3 aso-lint.py
  python3 aso-lint.py --source ./source --strict
  python3 aso-lint.py --locales de-DE,ja

Requires Python 3.10+.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from source_format import (  # noqa: E402
    FIELDS,
    LIMITS,
    SourceError,
    keyword_terms,
    lengths,
    load_locale,
    locale_files,
    non_bmp,
    parse_source,
)

# ── Trademarks ───────────────────────────────────────────────────────────────
# The banned token is "Apple" itself, in EVERY locale, including transliterations.
# Drop "Apple" and keep the generic noun: bare "Watch", "Health", Uhr, reloj,
# 手表, 시계 are all fine. "iPhone" is referential use and explicitly permitted —
# it is deliberately NOT in this list; do not self-censor it.
TRADEMARKS = [
    r"\bapple\b", r"애플", r"アップル", r"苹果", r"蘋果",
    # Third-party marks — store copy tends to reach for competitor names.
    r"\bwii\b", r"\bnintendo\b", r"switch\s*sports", r"joy-?con", r"\bkinect\b",
    r"\bplaystation\b", r"\bxbox\b", r"ring\s*fit", r"beat\s*saber", r"just\s*dance",
]
TRADEMARK_RE = re.compile("|".join(TRADEMARKS), re.IGNORECASE)

HARD_TM_FIELDS = {"name", "subtitle", "keywords"}   # error
SOFT_TM_FIELDS = {"description", "promotionalText", "whatsNew"}  # warning

GENERIC_TERMS = {"app", "game", "games", "apps", "游戏", "應用", "应用",
                 "ゲーム", "アプリ", "게임", "앱"}

CJK_LOCALES = ("zh", "ja", "ko")

KEYWORDS_TARGET = 90   # of 100
CJK_SUBTITLE_TARGET = 20  # of 30
# ─────────────────────────────────────────────────────────────────────────────


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, locale: str, msg: str) -> None:
        self.errors.append(f"{locale}: {msg}")

    def warn(self, locale: str, msg: str) -> None:
        self.warnings.append(f"{locale}: {msg}")


def is_cjk(locale: str) -> bool:
    return locale.split("-")[0] in CJK_LOCALES


def check_structure(locale: str, values: dict[str, str], rep: Report) -> None:
    for heading, key, _limit, _res in FIELDS:
        if key not in values:
            rep.error(locale, f"missing section '{heading}'")
        elif not values[key].strip():
            rep.error(locale, f"section '{heading}' has an empty value")


def check_limits(locale: str, values: dict[str, str], rep: Report) -> None:
    for key, value in values.items():
        limit = LIMITS.get(key)
        if limit is None:
            continue
        points, units = lengths(value)
        if points > limit or units > limit:
            rep.error(locale, f"{key} is {points} code points / {units} UTF-16 "
                              f"units, limit {limit}")
        bad = non_bmp(value)
        if bad:
            rep.error(locale, f"{key} contains non-BMP character(s) "
                              f"{' '.join(bad)} — the two counts diverge")


def check_keywords(locale: str, values: dict[str, str], rep: Report) -> None:
    raw = values.get("keywords", "")
    if not raw.strip():
        return

    if re.search(r"\s,|,\s", raw):
        rep.error(locale, "keywords has a space adjacent to a comma — every "
                          "space is a spent character")

    terms = keyword_terms(raw)
    seen: set[str] = set()
    for term in terms:
        t = term.strip().lower()
        if not t:
            rep.error(locale, "keywords has an empty term (double comma or "
                              "trailing comma)")
            continue
        if t in seen:
            rep.error(locale, f"keywords repeats {t!r}")
        seen.add(t)
        if t == "app":
            rep.error(locale, "keywords contains 'app' — never indexed, pure waste")
        if t in GENERIC_TERMS:
            rep.warn(locale, f"keyword {t!r} is a bare generic term")
        if " " in t:
            rep.warn(locale, f"keyword {t!r} is a multi-word phrase — allowed, "
                             f"but the space costs a character")

    # Fields are indexed separately, so a word already in name/subtitle is
    # ~15 wasted characters here.
    already = f"{values.get('name', '')} {values.get('subtitle', '')}".lower()
    for word in re.findall(r"[^\W\d_]+", already, re.UNICODE):
        if word in seen:
            rep.error(locale, f"keyword {word!r} already appears in name or "
                              f"subtitle — the fields are indexed separately")

    # Apple stems Latin words, so cat + cats is one of them wasted.
    for t in seen:
        if t.isascii() and t + "s" in seen:
            rep.warn(locale, f"keywords has both {t!r} and {t + 's'!r} — Apple "
                             f"stems, keep one")

    points, _ = lengths(raw)
    if points < KEYWORDS_TARGET:
        rep.warn(locale, f"keywords uses {points}/100 characters — unused "
                         f"characters are the cheapest asset on the page")


def check_trademarks(locale: str, values: dict[str, str], rep: Report) -> None:
    for key, value in values.items():
        for m in TRADEMARK_RE.finditer(value):
            hit = m.group(0)
            if key in HARD_TM_FIELDS:
                rep.error(locale, f"{key} contains trademark {hit!r} (5.2.5) — "
                                  f"drop it, keep the generic noun")
            elif key in SOFT_TM_FIELDS:
                rep.warn(locale, f"{key} mentions {hit!r} — check the context is "
                                 f"referential before shipping")


def check_utilisation(locale: str, values: dict[str, str], rep: Report) -> None:
    subtitle = values.get("subtitle", "")
    if subtitle and is_cjk(locale):
        points, _ = lengths(subtitle)
        if points < CJK_SUBTITLE_TARGET:
            rep.warn(locale, f"subtitle uses {points}/30 characters — CJK packs "
                             f"more meaning per character, spend them")


def head_source(path: pathlib.Path) -> dict[str, str] | None:
    """The committed HEAD copy of this source file.

    None when there is no git repo, no commit, or the file is untracked — a
    stale-notes check is a nicety, never a reason to fail a lint run.
    """
    try:
        p = subprocess.run(
            ["git", "show", f"HEAD:./{path.name}"],
            capture_output=True, text=True, cwd=path.resolve().parent,
        )
    except OSError:
        return None
    if p.returncode != 0:
        return None
    try:
        return parse_source(p.stdout)
    except SourceError:
        return None


def check_stale_whats_new(locale: str, values: dict[str, str],
                          path: pathlib.Path, rep: Report) -> None:
    committed = head_source(path)
    if not committed:
        return
    if committed.get("whatsNew", "").strip() == values.get("whatsNew", "").strip():
        rep.warn(locale, "whatsNew is identical to the committed HEAD version — "
                         "stale release notes")


def lint_locale(path: pathlib.Path, rep: Report) -> None:
    locale = path.stem
    try:
        values = load_locale(path)
    except SourceError as e:
        rep.error(locale, str(e))
        return
    check_structure(locale, values, rep)
    check_limits(locale, values, rep)
    check_keywords(locale, values, rep)
    check_trademarks(locale, values, rep)
    check_utilisation(locale, values, rep)
    check_stale_whats_new(locale, values, path, rep)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", type=pathlib.Path, default=pathlib.Path("source"),
                    help="directory of <locale>.md files (default: ./source)")
    ap.add_argument("--locales", help="comma-separated subset; default = every source file")
    ap.add_argument("--strict", action="store_true",
                    help="treat warnings as errors (use in CI)")
    args = ap.parse_args()

    if not args.source.is_dir():
        print(f"no source directory at {args.source}", file=sys.stderr)
        return 1

    files = locale_files(args.source)
    if args.locales:
        wanted = {s.strip() for s in args.locales.split(",") if s.strip()}
        files = [p for p in files if p.stem in wanted]
    if not files:
        print(f"no <locale>.md files under {args.source}", file=sys.stderr)
        return 1

    rep = Report()
    for path in files:
        lint_locale(path, rep)

    for w in rep.warnings:
        print(f"WARN  {w}")
    for e in rep.errors:
        print(f"ERROR {e}", file=sys.stderr)

    print(f"\n{len(files)} locale(s): {len(rep.errors)} error(s), "
          f"{len(rep.warnings)} warning(s)")
    if rep.errors:
        return 1
    if rep.warnings and args.strict:
        print("--strict: warnings are errors", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
