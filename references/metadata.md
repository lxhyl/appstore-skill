# Metadata: 20 locales as a data pipeline

Store copy is not writing, it is a build. 20 locales × 6 fields = 120 strings with hard character limits, and each one must survive a round trip through App Store Connect. Type it into a web form and you will never again know what is live.

## Layout

```
appstore/
├── source/<locale>.md        ← the ONLY editable thing; committed to git
├── scripts/source_format.py  ← the shared source parser both tools import
├── scripts/gen-metadata.py   ← source/*.md → metadata/ JSON tree
├── scripts/aso-lint.py       ← gates that run before generating
└── metadata/                 ← generated, git-ignored, what asc reads
    ├── app-info/<locale>.json          { name, subtitle, privacyPolicyUrl }
    └── version/<VERSION>/<locale>.json { description, keywords, promotionalText,
                                          whatsNew, marketingUrl, supportUrl }
```

The split is Apple's, not yours: **name and subtitle live on the app-info localization** (they survive across versions), everything else on the **version localization**. The generated directory is `version` — **singular**. That is what `asc metadata pull` produces and what `push` expects.

`source/<locale>.md` is one file per locale with a fixed set of headings (Name / Subtitle / Promotional Text / Keywords / Description / What's New), each value in a fenced block, with the character count annotated in the heading. Uniform headings are what let the generator, the linter, and the old-vs-new diff all parse it.

Shared values (support URL, marketing URL, privacy policy URL, copyright) are constants in the generator and written into every locale — change the domain in one place.

## Limits

| Field | Limit |
|---|---|
| name | 30 |
| subtitle | 30 |
| keywords | 100 |
| promotionalText | 170 |
| description | 4000 |
| IAP display name / description | 30 / 45 |

Count in **both Unicode code points and UTF-16 units**, and forbid non-BMP characters (emoji) so the two counts can't diverge. `asc metadata validate --dir metadata` checks the limits offline; the linter should catch them before you even generate.

## Lint gates (run before every generate)

Errors — exit 1:
- Structure: all six sections present, each with a fenced value.
- Limits, in both counting modes; no non-BMP characters.
- Keyword field format: no spaces adjacent to commas, no empty or duplicate terms, no term that already appears in that locale's name or subtitle, no `"app"`.
- Trademarks: denylist hits are errors in name/subtitle/keywords, warnings in description/promotionalText/whatsNew (context there can be innocent — a human decides).

Warnings — reported, exit 0:
- Under-utilization: keywords < 90 chars, CJK subtitle < 20 chars. Unused characters are the cheapest asset on the whole store page.
- Multi-word keyword phrases (allowed, but every space is a spent character).
- Latin plural+singular pairs (keep one form; Apple stems).
- Bare generic terms ("game", "游戏").
- `whatsNew` identical to the committed HEAD version — stale release notes.

## The drift trap

Fixes applied directly to ASC — the `pull → edit JSON → apply` firefighting recipe — **do not flow back into `source/*.md`**. Regenerating from a stale source silently reverts the live fix. This is exactly how a trademark fix gets undone and the app gets rejected a second time for the same reason.

**Rule: re-sync before you edit.**

```sh
asc metadata pull --app $APP --version <v> --dir /tmp/asc-live
# diff field by field against source/, write back any live-only changes FIRST
# then make the new edit on top
```

After pushing, pull again and diff to confirm zero drift. "Pushed successfully" is not the same as "reads back the same".

## Pushing

```sh
asc metadata push --app $APP --app-info <APP_INFO_ID> --version 1.2.2 --dir metadata --dry-run
asc metadata push --app $APP --app-info <APP_INFO_ID> --version 1.2.2 --dir metadata
```

- `--app-info` takes the **App Info ID value**, not a boolean. Without it, name and subtitle are not pushed.
- **No `--dry-run` = it writes production.** `--confirm` is needed only with `--allow-deletes` or `--review-dir` (asc 3.x: apply only after verifying metadata review artifacts in that directory).
- **Never `--allow-deletes`.** It plans every remote locale missing locally as a delete.
- Omitted fields are no-ops, they do not delete.
- The version constant in the generator is the **ASC version record string** (`asc versions list`), not the binary's `MARKETING_VERSION`. Bump it per release.
- Rollback is a re-push: `git show <commit>:appstore/source/<locale>.md`, restore, regenerate, push. The operation is idempotent.

**What is writable when:** once a version is `WAITING_FOR_REVIEW` / `IN_REVIEW`, Apple locks description / keywords / screenshots. `promotionalText` is the only field editable at any time, on the live version — the only fast lane for a post-release fix.

## Version numbers

The number to beat is on the **version records**, not the builds list. `asc builds list` shows the `CFBundleShortVersionString` of uploads, which includes orphans you uploaded and never released. Chasing those inflates you from 1.0 to 1.3 while the store still shows 1.0.

```sh
asc versions list --app $APP      # this is the truth
```

- `MARKETING_VERSION` = the next ASC version record, incremented **minimally from the released version** — patch for fixes, minor for features. Reusing a released train fails 90062/90186.
- `CURRENT_PROJECT_VERSION` (the build number) is global and monotonic: greater than the highest uploaded build, always.
- Uploaded-but-unreleased higher versions do **not** force you upward.

Package with a script that **refuses a dirty tree** and **tags the commit `v<version>-<build>`** after a successful archive. An archive that can't be mapped to a commit is unshippable evidence. If the tag already exists on a different commit, stop and bump the build.

## Description structure

Keep the paragraph structure **identical across every locale** — same count, same order, one idea per paragraph. Then a copy change is an index-based edit in 20 files instead of 20 separate reading tasks, and a diff of paragraph counts catches a locale that fell behind.

Every added, changed, or removed displayed string is all-locales work, in every system the product has (native string catalogs, web i18n, store copy). English-only is never done.

---

*Verified 2026-08 against asc 2.0.0 and 3.5.0 (identical on both). The canonical JSON shape here matches `asc metadata init`
output exactly; `asc metadata validate` decodes strictly and rejects unknown keys, so re-run
`asc metadata init --dir /tmp/probe --version 1.0.0 --locale en-US` after a CLI upgrade to see
whether Apple's field set has moved. Character limits are Apple's and change rarely, but they
are Apple's to change.*
