import pathlib
import subprocess
import sys

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))


def run_script(name: str, *args: str, cwd: pathlib.Path | None = None):
    """Invoke a script the way a user does, so the CLI surface is under test too."""
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *args],
        capture_output=True, text=True, cwd=cwd,
    )


CLEAN = """\
# en-US

## Name (30)
```
Rally Coach
```

## Subtitle (30)
```
Score every rally
```

## Promotional Text (170)
```
New season, new stats.
```

## Keywords (100)
```
badminton,tennis,shuttle,racket,smash,doubles,serve,drill,league,ladder,volley
```

## Description (4000)
```
Track matches, spot patterns, win more.
```

## What's New (4000)
```
Faster startup and a redesigned stats tab.
```
"""


def write_source(root: pathlib.Path, locale: str = "en-US", text: str = CLEAN) -> pathlib.Path:
    src = root / "source"
    src.mkdir(parents=True, exist_ok=True)
    (src / f"{locale}.md").write_text(text, encoding="utf-8")
    return src


def swap(text: str, heading: str, value: str) -> str:
    """Replace the fenced value under a heading, leaving structure intact."""
    lines, out, state = text.splitlines(), [], "before"
    for line in lines:
        if state == "before" and line.startswith("## ") and heading in line:
            state = "at-heading"
            out.append(line)
            continue
        if state == "at-heading":
            out.append(line)          # opening fence
            out.append(value)
            state = "skipping"
            continue
        if state == "skipping":
            if line.strip().startswith("```"):
                out.append(line)      # closing fence
                state = "after"
            continue
        out.append(line)
    return "\n".join(out) + "\n"


@pytest.fixture
def project(tmp_path: pathlib.Path) -> pathlib.Path:
    write_source(tmp_path)
    return tmp_path
