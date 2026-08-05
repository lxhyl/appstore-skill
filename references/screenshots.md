# Screenshots by script

A store screenshot is a pure function of `(build, seeded data, locale, launch args, device)`. Make that function real and 20 locales × 7 shots costs one command and ten minutes. Shoot by hand and every copy tweak costs a day.

Five stages, each independently re-runnable:

```
seed → capture (simctl) → composite (bezel + caption) → stage per locale → upload → verify
```

> **Before hand-rolling this, check what `asc` already does.** As of asc 3.5.0 the CLI ships
> an `[experimental]` version of most of this pipeline: `asc screenshots run / capture /
> frame / list-frame-devices / review-generate / review-open / review-approve / plan / apply`.
> `review-generate` in particular is the HTML approval page described in §4. The pipeline
> below is the hand-rolled equivalent — use it when you need control the experimental
> commands don't give you (seeded fake data, launch arguments, panorama slicing), and check
> `asc screenshots -h` first in case they have since stabilised.

## 1. Seed

Write fake data straight into the simulator's container:

```sh
CONT=$(xcrun simctl get_app_container $SIM $BUNDLE data)
python3 gen-records.py "$CONT/Documents/records.json"
xcrun simctl spawn $SIM defaults write $BUNDLE onboardingDone -bool true
```

Rules that decide whether the shots look alive:

- **Anchor dates to now, relatively.** Absolute dates rot; "Today" and "Yesterday" go empty and the weekly chart is half blank the following week.
- **Populate every field the best-case UI needs.** A record missing one input silently downgrades the render — a grade badge doesn't appear, a stats card renders empty. Enrich fake records until the screen shows its strongest state.
- **Make the data coherent.** Scores, streaks, and totals that contradict each other are the thing a reviewer's eye lands on.

## 2. Capture

```sh
xcrun simctl bootstatus $SIM -b
xcrun simctl status_bar $SIM override --time "9:41" --dataNetwork wifi --wifiMode active \
  --wifiBars 3 --cellularMode notSupported --batteryState charged --batteryLevel 100
xcrun simctl ui $SIM appearance light
xcrun simctl terminate $SIM $BUNDLE
xcrun simctl launch $SIM $BUNDLE -AppleLanguages "(de)" -screenshotUnlocked …
sleep 3                                   # settle: animations, async loads
xcrun simctl io $SIM screenshot --type png raw/sim-de-03.png
```

- `status_bar override` forces the 9:41 clock — no locale or 12h/24h dance. **Re-apply after every boot.**
- Language comes from the `-AppleLanguages "(xx)"` launch argument, not from device settings.
- Store-only locales (`en-GB`, `es-MX` with no app translation) still get captured, not copied: they render in en/es but their *content* can be their own market's.

### Screenshot-only launch arguments

Ship a small set of flags, each gated so it is inert in production, that put the app into the exact state a shot needs:

| Purpose | Example |
|---|---|
| Jump to a tab / push a detail view | `-showStats`, `-showLatestMatch` |
| Scroll to a specific anchor | `-scrollLog` |
| Fake entitlements so paid content renders | `-screenshotUnlocked` |
| Suppress system sheets | `-screenshotNoGameCenter` |
| Fake data the simulator can't authorize headlessly (HealthKit) | `-screenshotWeekTraining 906,121,148` |
| Drive a live/connected screen | `-showSession` + a fake peer script |

Two traps:
- A HealthKit read without the fake flag triggers the **real authorization sheet** in the middle of the shot. Any screen touching Health needs the flag.
- Anchor scrolls to a **stable element ID**, not to a visual landmark. An async strip inserted above will push your landmark under the notch.

### Ordering

Anything that mutates state must come last. A fake-peer disconnect that writes a junk record poisons every list shot taken after it. **Re-seed before each locale, shoot the mutating screen last.**

### Device choice

Pick the device that fits the **densest screen in the worst-wrapping locale**, not the one you own. A six-row list that fits on a 393pt screen in English hides two rows behind a floating tab bar in German, and scrolling doesn't save you (max scroll still collides the headline with the notch). 6.9" (1320×2868) vs 6.5" (1242×2688) have near-identical aspect ratios, so the composited frame is unchanged — capture wide, downscale into the slot.

### Verify the capture, not your memory

Assert something structural about the pixels: "the left accent stripe sits at x≈71, so counting bright runs ≥150px tall at x=71 must find exactly 6." That catches the locale where a card silently fell off the screen — which reading 140 thumbnails does not.

## 3. Composite

Raw capture → background + localized caption + the shot inside **Apple's official device bezel**, rendered by headless Chrome at the master canvas size, then resized into the store slot. Bezel PNGs come from Apple's design resources:

```sh
curl -L -o /tmp/b.dmg https://devimages-cdn.apple.com/design/resources/download/Bezel-iPhone-16.dmg
echo Y | hdiutil attach -nobrowse -readonly /tmp/b.dmg
```

- **One caption table for all locales**, keyed by scene. Captions are marketing copy, not UI strings — they get the same all-locales discipline as everything else.
- A wide panorama can be sliced across two adjacent store slots; in the gallery they read as one image, so put the seam somewhere meaningful.
- Env filters (`ONLY=zh-Hans`, `SHOTS=03-sports`) so a one-caption fix doesn't re-render 140 images.

## 4. Human approval gate

Before uploading, generate **one self-contained HTML page**: every locale's full set in upload order, images inlined as data URIs, captions and the hero content labelled. That page is the thing a person can actually approve. A directory of 140 PNGs is not.

## 5. Upload

```sh
# the localization ID comes back as data[].id — NOT a bare array, and not the locale code
LOC=$(asc localizations list --version <VERSION_ID> --locale en-US --output json | jq -r '.data[0].id')
asc screenshots upload --version-localization "$LOC" --path upload/en-US \
  --device-type IPHONE_65 --replace --dry-run
```

- **`--dry-run` first** — it lists per locale what would be deleted and uploaded.
- `--device-type` filters by pixel dimensions; `--replace` deletes the existing set first.
- **Canary one locale**, verify, then fan out. `asc screenshots upload` will fan out for you
  — `--app <ID> --version <v> --path upload/` treats the immediate children of `--path` as
  locale directories — but do the canary by hand first anyway.
- `--skip-existing` skips files whose MD5 already exists in the target set, and `--resume`
  picks up a failed run from its artifact. Both are cheaper than a blind `--replace`.
- **Watch screenshots are a separate set** keyed by display type (`APP_WATCH_SERIES_10`). An `IPHONE_65` upload never touches them.
- Transient per-asset `context deadline exceeded` hits individual locales. Retry that locale alone.
- `asc screenshots list --output json` intermittently returns **empty stdout** for some locales. Retry, or use `--output table` — do not read one empty response as "nothing uploaded".

## 6. Verify by checksum

Counting files proves nothing: a set **inherited from the previous version** has exactly the right count, so a locale that never uploaded reads as complete. Compare ASC's `sourceFileChecksum` against the MD5 of the staged file, per locale, per file:

```sh
python3 scripts/verify-shots.py --version-id <VERSION_ID> --dir appstore/screenshots/upload
```

Wrap every ASC read in a retry — a single transient miss otherwise reads as a missing upload.

---

*Verified 2026-08 against asc 2.0.0 and 3.5.0 (identical on both). Flag names and the `[experimental]` set move between
releases — `asc screenshots -h` is the authority, not this file.*
