# appstore

An Agent Skill for **shipping and operating an iOS app on the App Store**: review red lines and a rejection casebook, driving App Store Connect from the [`asc`](https://asccli.sh) CLI, generating localized screenshots by script, and cross-storefront ASO keywords.

Works with Claude Code and any agent platform that reads the `SKILL.md` format.

*[中文文档](README.zh-CN.md)*

## What this solves

The expensive part of an App Store release is not the operations — it is that **one review round-trip costs 24–48 hours**. So the whole design goal is to run every check that *can* run locally *before* submitting.

Three pipelines, three different sources of truth. Confusing them is where the damage comes from:

| Pipeline | Source of truth | How it goes wrong |
|---|---|---|
| Binary + version numbers | ASC **version records** | Guessing the next version from `asc builds list` → numbers inflate forever |
| Store copy | `source/<locale>.md` in the repo | Editing ASC directly without writing back → the next generate silently reverts a live fix |
| Screenshots | The **capture script**, not the PNGs | Hand-shot images can't be reproduced for the next version |

## Contents

| File | What's in it |
|---|---|
| `SKILL.md` | Entry point: the three pipelines, four standing rules, the release spine, review red lines |
| `references/metadata.md` | Localized copy as a data pipeline: source format, generation, lint gates, the drift trap, character budget |
| `references/screenshots.md` | Scripted simulator screenshots: fake data, launch args, compositing, upload, verification |
| `references/aso.md` | Keywords: free data sources, the cross-localization indexing map, dead words, falsifiable tests |
| `references/review.md` | Rejection casebook, pre-submission checklist, how to write Review Notes |
| `scripts/` | Five scripts, see below |

## Requirements

- **[`asc`](https://asccli.sh) ≥ 2.0.0** — `brew install asc` (MIT-licensed third-party CLI, not an Apple product)
- **Python ≥ 3.10** — the scripts use `X | Y` type annotations
- **Xcode command line tools** — only for the screenshot and local-build steps
- An **App Store Connect API team key**, role App Manager or Admin

> ⚠️ **An In-App Purchase key does not work for the Connect API.** It makes `asc doctor` go all green and signs JWTs fine, but `asc apps list` is refused by Apple with `credentials invalid`.

## Install

Download the ZIP or clone, then drop the directory into your agent's skills directory:

```
# Claude Code
~/.claude/skills/appstore/

# or project-scoped
<your-project>/.claude/skills/appstore/
```

The agent decides when to load it from the frontmatter in `SKILL.md`.

### Relationship to the `asc` skill pack

`asc` ships its own: `asc install-skills` installs Rork's official pack globally, plus `asc init` and `asc docs`. This skill is **complementary and independent** — the official pack is a command reference, this is the operational judgement (which pipeline owns what, what gets rejected, what to verify). Both can be installed at once. **For flag syntax, `asc <cmd> -h` beats either one.**

## Scripts

Copy the whole `scripts/` directory into your project and change the constants at the top of `gen-metadata.py`.

| Script | What it does |
|---|---|
| `source_format.py` | The shared `source/<locale>.md` parser. Both the generator and the linter import it, so the two can never disagree about what a source file means |
| `gen-metadata.py` | `source/*.md` → the canonical JSON tree that `asc metadata push` reads |
| `aso-lint.py` | The gates: structure, character limits in both counting modes, keyword format, trademarks. Exit 1 blocks the release |
| `verify-shots.py` | Compares ASC's `sourceFileChecksum` against the staged local files, per locale and per file |
| `rank-check.py` | iTunes Search API rank probe per (country × term), one CSV per run day, read as deltas |

The order that matters:

```sh
python3 scripts/aso-lint.py --source source --strict
python3 scripts/gen-metadata.py --version 1.2.2
asc metadata validate --dir metadata
asc metadata push --app "$APP" --app-info "$APP_INFO_ID" --version 1.2.2 --dir metadata --dry-run
```

Source format — one file per locale, six fixed headings, each value in a fenced block:

````markdown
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
````

The character count in the heading is an annotation for humans; the parser ignores it and re-derives the count from the value.

## Safety

- **`asc metadata push` without `--dry-run` writes production immediately** (`--confirm` is required only with `--allow-deletes` or `--review-dir`)
- **Never pass `--allow-deletes`** — it plans every remote locale you don't have locally as a delete
- Keep `.p8` at mode 600, and git-ignore `.p8` and `.env` (this repo's `.gitignore` already does)
- Submitting for review is outward-facing. Ask a human before running `asc publish appstore --submit`

## Verification status

**Verified 2026-08 against asc 2.0.0 and 3.5.0** — the flag surface and the canonical metadata schema are identical on both. Each reference file carries its own verification note.

These age at different rates, and the difference matters:

- **`asc` flags** — move between releases. `asc <cmd> -h` is the only authority.
- **Apple's character limits and review rules** — change rarely, but they are Apple's to change.
- **The ASO indexing map and the hints endpoint** — undocumented, unversioned, reverse-engineered. The single-field probes in `references/aso.md` exist precisely so you can re-verify them yourself.

The casebook records rejections that actually happened on a shipping app. They are high-value priors to check for, not an exhaustive reading of the guidelines.

## Tests

```sh
python3 -m pytest tests/ -q
```

CI runs ruff and the test suite on Python 3.10–3.13.

## Disclaimer

Not affiliated with Apple Inc. App Store, App Store Connect, iPhone, and TestFlight are trademarks of Apple Inc. `asc` is a third-party CLI by Rork and is not part of this project.

`references/screenshots.md` describes downloading device bezels from Apple's design resources. Those assets are governed by Apple's own license terms; this repository neither contains nor redistributes them.

## License

[MIT](LICENSE)
