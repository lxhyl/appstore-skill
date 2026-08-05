# Review: red lines, casebook, submission checklist

Review is two gates — an automated scan and a human spot-check — and one round-trip costs 24–48h. So the work is not guessing what the reviewer thinks. It is **encoding every known rejection cause as a check that runs locally**, so the same reason never rejects twice.

## Casebook

Every case below is a rejection that actually happened on a shipping app, recorded as
observed cause → fix. They are one team's experience, not an exhaustive reading of the
guidelines: App Review is human and inconsistent at the margins, so treat these as high-value
priors to check for, and Apple's [current guidelines](https://developer.apple.com/app-store/review/guidelines/)
as the authority.

### 5.2.5 — an Apple trademark in the metadata
**What happened:** the de-DE subtitle read `Schwing Handy oder Apple Watch`. v1.1 rejected.
**The rule:** the offending token is **"Apple"**. Banned in `name / subtitle / keywords / promotionalText / description / whatsNew`, across **all** locales: "Apple", "Apple Watch", "Apple Health", and transliterations — `애플워치`, `アップルウォッチ`, `苹果手表`, `蘋果手錶`.
**The fix:** drop "Apple", keep the generic noun. **Bare "Watch" is allowed**, as are Uhr / reloj / montre / orologio / 腕時計 / 시계 / 手表 / 手錶 / часы, and "Health" without "Apple". `Telefono o Watch` was never a problem.
**Keep `iPhone`** — "your app runs on iPhone" is referential use, explicitly permitted by Apple's trademark guidelines, and was never flagged. Don't self-censor it unless a reviewer names it.
**Scope:** store metadata **text** only. "Apple Watch" in the app's own UI is fully compliant.
**Regression check** (must return nothing, run after every copy change):

```sh
grep -rniE 'apple ?watch|apple ?health|애플|アップル|苹果|蘋果' appstore/source/
```

Same denylist belongs in the copy linter as a hard error for name/subtitle/keywords and a warning elsewhere (context can be innocent). Put third-party marks in it too — Wii, Nintendo, Switch Sports, Joy-Con, Kinect, PlayStation, Xbox, Ring Fit, Beat Saber, Just Dance — since store copy tends to reach for competitor names.

### 5.2.5 — an icon that looks like an iPhone
**What happened:** the icon drew a photorealistic iPhone (uniform slim bezels, side button, camera cutout). Rejected on trade dress.
**The rule:** any device in the art must read as obviously abstract/generic, or be absent. Removing the phone entirely is the cheapest safe answer.
**Alongside it:** the 1024×1024 must be **RGB with no alpha channel**. A fully opaque alpha channel is still rejected. Convert explicitly when cutting assets from a square master.

### IAP stuck at "not available"
The state machine that clears `MISSING_METADATA` → `READY_TO_SUBMIT`: **price + at least one localization + a review screenshot**.
- Localization: display name ≤30 chars, description ≤45 chars.
- The review screenshot must be a **valid App Store screenshot size** (1290×2796 works). Odd sizes fail `IMAGE_INCORRECT_DIMENSIONS`, and **a failed upload leaves a dangling record** that must be `delete --confirm`ed before retrying.
- All of that correct and products still don't load → check the **Paid Applications agreement**. Its status is **not in the public API** (`asc account status` returns unavailable); only the web UI shows it.

### Build rejected 90062 / 90186
The version string reuses an already-**released** version. `MARKETING_VERSION` must exceed the released version; the build number is global and monotonic, so it must exceed the highest uploaded build. Uploaded-but-unreleased higher numbers are orphans and do **not** raise the floor. See `references/metadata.md`.

### Capabilities used for something other than their obvious purpose
Anything where the API's name doesn't match why you use it goes in the Review Notes, or the reviewer reads it literally and rejects:
- `HKWorkoutSession` used **only to hold background runtime** (keep motion sensing alive when the wrist drops or the screen sleeps), reading and writing no health data → say plainly that it's a runtime mechanism, not fitness tracking.
- Local networking: a **pure listener** (accepts inbound only, no Bonjour, no outbound discovery) does not trigger the Local Network prompt per Apple Technote TN3179 → say that the missing permission dialog is intentional, not a bug.

## Writing the Review Notes

The reviewer has one device, one network, ten minutes. The notes must do three things:

1. **Explain any non-obvious architecture** in one sentence — e.g. "the game runs on a second screen, any browser on the same Wi-Fi."
2. **Give a test path that works with one device.** A simulator fallback, a synthetic-input demo mode, a demo account, a built-in autoplay — there must be one route a single person can walk end to end.
3. **Attach a demo video**, and cover the hostile-network fallback in it (AP/client isolation on corporate Wi-Fi blocks device-to-device, and the reviewer's network may have it).

Then one line each: what's free, what the IAP unlocks, whether there are subscriptions/ads/accounts, and whether data leaves the device.

Review Notes and IAP descriptions must track feature changes. **A removed feature left in the notes means the reviewer tests something that no longer exists.** Put both on the checklist whenever the feature set changes.

## Pre-submission checklist

```sh
asc validate --app $APP --version <v>   # official readiness report with an ordered fix plan
```

What it can't check, you check:

- [ ] Trademark grep clean across all locales
- [ ] Copy lint at 0 errors (name/subtitle 30, keywords 100, promo 170, description 4000)
- [ ] Screenshots verified by checksum, not by counting (`scripts/verify-shots.py`)
- [ ] Review Notes match the current feature set; demo video URL filled in
- [ ] IAP: price + localization + review screenshot all present; the unlock list in the description matches the real entitlement
- [ ] App Privacy answers match `PrivacyInfo.xcprivacy`
- [ ] Age rating, primary/secondary category, copyright year
- [ ] The **latest** valid build is attached to this version, not the previous one

## After a rejection

A metadata-only rejection needs **no new binary**: fix the copy, push again (a rejected version stays editable), resubmit.

```sh
asc publish appstore --app $APP --version <v> --submit --confirm
```

Submitting is outward-facing. Ask the user before running it.

---

*Verified 2026-08 against asc 2.0.0 and the App Store Review Guidelines as of that date.
Guideline numbering and Apple's trademark list both change — re-read 5.2.5 before treating the
denylist here as complete.*
