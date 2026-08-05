---
name: appstore
description: >
  Shipping and operating an iOS app on the App Store: review rules and the rejection casebook,
  driving App Store Connect from the `asc` CLI (metadata, screenshots, versions, submission),
  generating localized screenshots from the simulator by script, and cross-storefront ASO keywords.
  Use when the user wants to submit or update an App Store release, edit store copy, produce
  screenshots, handle a rejection, or work on keywords — or mentions App Store Connect, asc, ASC,
  ASO, App Review, guideline numbers, or TestFlight uploads.
---

# Shipping to the App Store

## Three pipelines, three sources of truth

A release is not one thing. It is three, each with its truth in a different place. Confusing them is where the damage comes from.

| Pipeline | Source of truth | How it goes wrong |
|---|---|---|
| Binary + version numbers | ASC **version records** | Guessing the next version from `asc builds list` version strings → numbers inflate forever |
| Store copy | `source/<locale>.md` in the repo | Editing ASC directly without writing back → the next generate silently reverts a live fix |
| Screenshots | The **capture script**, not the PNGs | Hand-shot, hand-retouched images can't be reproduced for the next version |

## Four standing rules

1. **`--dry-run` before every write.** `asc metadata push` without `--dry-run` writes production immediately (`--confirm` is required only with `--allow-deletes` or `--review-dir`). **Never pass `--allow-deletes`** — it plans every remote locale you don't have locally as a delete.
2. **Verify by machine, not by eye.** Character limits by lint, screenshots by checksum, every push by reading back. Counts prove nothing: a set inherited from the previous version has exactly the right number of files.
3. **`asc <cmd> --help` is the only authority.** Don't write flags from memory — `--app-info` takes an App Info **ID value**, not a boolean, and that assumption cost a run. `asc search <term>` finds commands and examples.
4. **A review round-trip is 24–48h.** Every check that can run locally runs before submission, not after.

## Requirements

`asc` ≥ 2.0.0 (`brew install asc`, MIT, <https://asccli.sh>), Xcode command line tools for the
simulator/build steps, Python ≥ 3.10 for the scripts. **Everything here was verified against
asc 2.0.0 and 3.5.0 in 2026-08** — flags move between releases, so standing rule 3 above is not optional.

The CLI ships its own docs and skill pack: `asc install-skills` installs Rork's official pack
globally, `asc init` drops helper docs in a repo, `asc docs` reads the embedded guides. This
skill is complementary and independent — it is the operational judgement (which pipeline owns
what, what gets rejected, what to verify) rather than a command reference. If both are
installed, prefer `asc <cmd> -h` over either one for flag syntax.

## Auth (once)

```sh
asc auth login --name <profile> --key-id "$KEY_ID" --issuer-id "$ISSUER_ID" --private-key key.p8
asc doctor          # all green
asc apps list       # lists your app = actually authenticated
```

- The key must be an **App Store Connect API team key**, role App Manager or Admin. An **In-App Purchase key does not work** for the Connect API — `asc doctor` goes all green and tokens sign fine, but `apps list` is refused by Apple with `credentials invalid`.
- `.p8` must be mode 600. Git-ignore `.p8` and `.env`.
- Role decides capability: **App Analytics (impressions, conversion) needs Admin**; Sales & Trends only needs Finance + a vendor number. Make one key per role and select with `asc --profile <name> ...` — `--profile` goes **before** the subcommand.

## Release spine

```sh
APP=<app-id>
# 1. Version number: read the version RECORDS, not the builds list
asc versions list --app $APP
#    MARKETING_VERSION must exceed the RELEASED version (reusing a released train fails
#    90062/90186). Build numbers are global and monotonic: > the highest uploaded build.
#    Small fix = patch bump. Uploaded-but-unreleased higher numbers do NOT force you up.

# 2. Build (local archive → Organizer → Distribute, or asc publish appstore --ipa)
# 3. Create the version record (MANUAL release keeps the go-live date clean for attribution)
asc versions create --app $APP --version 1.2.2 --platform IOS --copyright "2026 <you>" --release-type MANUAL

# 4. Add store languages (version level)
asc localizations create --version <VERSION_ID> --locale en-GB

# 5. Metadata: lint → generate → offline validate → dry-run → push
python3 scripts/aso-lint.py --source source          # gates; exit 1 blocks the release
python3 scripts/gen-metadata.py --version 1.2.2      # source/*.md → metadata/
asc metadata validate --dir metadata
asc metadata push --app $APP --app-info <APP_INFO_ID> --version 1.2.2 --dir metadata --dry-run
asc metadata push --app $APP --app-info <APP_INFO_ID> --version 1.2.2 --dir metadata

# 6. Screenshots: one locale as a canary, then fan out; verify by checksum afterwards
asc screenshots upload --version-localization <LOC_ID> --path shots/en-US --device-type IPHONE_65 --replace --dry-run
python3 scripts/verify-shots.py --version-id <VERSION_ID> --dir shots

# 7. Machine readiness report (returns an ordered remediation plan)
asc validate --app $APP --version 1.2.2

# 8. Submit — outward-facing, ask the user first
asc publish appstore --app $APP --version 1.2.2 --submit --confirm
```

**Version state decides what is writable.** Once a version is `WAITING_FOR_REVIEW` / `IN_REVIEW`, Apple locks the version-level fields (description, keywords, screenshots) and a push is refused. `promotionalText` is the **only field editable without review** — after release it and its 170 characters are the entire firefighting surface.

## Review red lines (the expensive ones)

- **5.2.5 trademarks.** The banned token is **"Apple"** — in `name / subtitle / keywords / promotionalText / description / whatsNew`, in **any** locale: "Apple Watch", "Apple Health", and transliterations (애플워치, アップルウォッチ, 苹果手表). Drop "Apple" and keep the generic noun: bare **"Watch"**, "Health", Uhr, reloj, 手表, 시계 are all fine, and so is **"iPhone"** (referential use is explicitly permitted). This rule covers **store metadata text only**; "Apple Watch" inside the app's own UI is fine.
- **5.2.5 trade dress.** A phone drawn in the icon or screenshots must not read as an iPhone (uniform slim bezels, side button, camera cutout). Make the device obviously abstract, or leave it out.
- **Icon alpha.** The 1024×1024 must be **RGB with no alpha channel** — a fully opaque alpha channel is still rejected.
- **IAP review screenshot** must be a valid App Store screenshot size (1290×2796 works). Odd sizes fail `IMAGE_INCORRECT_DIMENSIONS`, and **a failed upload leaves a dangling record** you must `delete --confirm` before retrying.
- **The Paid Applications agreement is not in the public API** (`asc account status` returns unavailable). Unsigned agreement = products never load, no matter how correct the IAP metadata is. Check it in the web UI.

Full casebook, pre-submission checklist, and how to write Review Notes → `references/review.md`

## Going deeper

| Task | File |
|---|---|
| Localized copy: source format, generation, lint gates, drift, character budget | `references/metadata.md` |
| Scripted simulator screenshots: fake data, launch args, compositing, upload, verification | `references/screenshots.md` |
| Keywords: free data sources, cross-localization indexing map, dead words, falsifiable tests | `references/aso.md` |
| Review rules casebook and submission checklist | `references/review.md` |

Scripts (copy the whole `scripts/` directory into the project, change the constants at the top
of `gen-metadata.py`):

- `scripts/source_format.py` — the shared `source/<locale>.md` parser; the generator and the linter import it so they can never disagree.
- `scripts/gen-metadata.py` — `source/*.md` → the canonical `metadata/` JSON tree that `asc metadata push` reads.
- `scripts/aso-lint.py` — the gates: structure, character limits in both counting modes, keyword format, trademarks. Exit 1 blocks the release.
- `scripts/verify-shots.py` — compares ASC's `sourceFileChecksum` against the staged local files, per locale and per file.
- `scripts/rank-check.py` — iTunes Search API rank probe per (country × term), one CSV per run day, read as deltas.
