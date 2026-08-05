"""Shared parser for `source/<locale>.md`, the one editable truth for store copy.

Both `gen-metadata.py` and `aso-lint.py` import this so the generator and the
linter can never disagree about what a source file means.

File format — one file per locale, six fixed headings, each value in a fenced
block. The character count in the heading is an annotation for humans; it is
ignored by the parser and re-derived from the value.

    # en-US

    ## Name (30)
    ```
    Rally Coach
    ```

    ## Subtitle (30)
    ```
    Track every match
    ```

    ## Promotional Text (170)
    ```
    ...
    ```

    ## Keywords (100)
    ```
    badminton,tennis,rally
    ```

    ## Description (4000)
    ```
    ...
    ```

    ## What's New (4000)
    ```
    ...
    ```
"""

from __future__ import annotations

import pathlib
import re
import unicodedata

#: (heading, ASC field name, character limit, which ASC resource it lands on)
FIELDS: list[tuple[str, str, int, str]] = [
    ("Name", "name", 30, "app-info"),
    ("Subtitle", "subtitle", 30, "app-info"),
    ("Promotional Text", "promotionalText", 170, "version"),
    ("Keywords", "keywords", 100, "version"),
    ("Description", "description", 4000, "version"),
    ("What's New", "whatsNew", 4000, "version"),
]

FIELD_BY_KEY: dict[str, tuple[str, str, int, str]] = {
    _norm: f
    for f in FIELDS
    for _norm in (re.sub(r"[^a-z]", "", f[0].lower()),)
}

LIMITS: dict[str, int] = {f[1]: f[2] for f in FIELDS}

_FENCE = re.compile(r"^\s*```")
_HEADING = re.compile(r"^#{1,6}\s+(?P<title>.+?)\s*$")


class SourceError(Exception):
    """The source file cannot be parsed — structure is wrong, not the content."""


def _heading_key(title: str) -> str:
    """'What's New (4000)' -> 'whatsnew'. Annotation and punctuation dropped."""
    title = re.sub(r"\([^)]*\)\s*$", "", title)
    title = unicodedata.normalize("NFKD", title)
    return re.sub(r"[^a-z]", "", title.lower())


def parse_source(text: str) -> dict[str, str]:
    """Return {ascFieldName: value} for every heading that has a fenced value.

    Missing sections are simply absent from the result — deciding whether that
    is an error belongs to the linter, not the parser.
    """
    values: dict[str, str] = {}
    pending: str | None = None
    fence_body: list[str] | None = None

    for line in text.splitlines():
        if fence_body is not None:
            if _FENCE.match(line):
                if pending:
                    values[pending] = "\n".join(fence_body).strip("\n")
                pending, fence_body = None, None
            else:
                fence_body.append(line)
            continue

        if _FENCE.match(line):
            fence_body = []
            continue

        m = _HEADING.match(line)
        if m:
            spec = FIELD_BY_KEY.get(_heading_key(m.group("title")))
            pending = spec[1] if spec else None

    if fence_body is not None:
        raise SourceError("unclosed fenced block")
    return values


def load_locale(path: pathlib.Path) -> dict[str, str]:
    try:
        return parse_source(path.read_text(encoding="utf-8"))
    except SourceError as e:
        raise SourceError(f"{path}: {e}") from e


def locale_files(source_dir: pathlib.Path) -> list[pathlib.Path]:
    """Every source/<locale>.md, sorted. Files starting with '_' are ignored."""
    return sorted(
        p for p in source_dir.glob("*.md") if not p.name.startswith("_")
    )


def lengths(value: str) -> tuple[int, int]:
    """(Unicode code points, UTF-16 code units).

    Apple counts UTF-16; humans count code points. Forbid non-BMP characters
    and the two agree, which is why the linter can report a single number.
    """
    return len(value), sum(2 if ord(c) > 0xFFFF else 1 for c in value)


def non_bmp(value: str) -> list[str]:
    """Characters above the BMP (emoji, rare CJK) — these make the counts diverge."""
    return sorted({c for c in value if ord(c) > 0xFFFF})


def keyword_terms(keywords: str) -> list[str]:
    """The comma-separated terms, in order, untrimmed values preserved."""
    return keywords.split(",") if keywords else []
