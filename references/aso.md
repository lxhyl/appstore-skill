# ASO: keywords without a paid tool

Three questions decide a keyword: **does anyone search it** (demand), **can we rank for it** (competition), and **which field do we spend to get it** (indexing). All three are answerable from free Apple endpoints. Everything else is decoration.

## Demand — search hints

```sh
curl -s "https://search.itunes.apple.com/WebObjects/MZSearchHints.woa/wa/hints?clientApplication=Software&term=<term>&cb=<random>" \
  -H "X-Apple-Store-Front: 143441-1,29"
```

Returns an XML plist; each `<string>` is a suggested term. Demand tier: a term that appears from a **1–3 character prefix** is the strongest. Be polite — ≥1.5s between calls, ≤80 per session, back off on errors.

**What this endpoint actually measures.** The two findings below came from controlled probes
run in 2026-08 (same term across storefront headers, with and without a cache-buster). They
are stable enough to build on and not worth re-deriving casually — but they describe an
undocumented endpoint, so treat them as observed behaviour with a date on it, not as contract:

- **The suggestion pool is chosen by the language of the query term. The `X-Apple-Store-Front` header does not work.** With a US header and a cache-buster, `tischtennis` still returns German, `卓球` still returns Japanese, `배드` still returns Korean.
- There is an **edge cache whose key does not include the storefront header**. Whichever response gets cached first is served to every storefront afterward — which is how "US calls return German results" happens when your exit IP is in Germany. **Always append `&cb=<random>`**, and never trust the storefront label in a cache filename.

Consequences:

| Term type | Signal |
|---|---|
| Language-unique spelling (CJK, Korean, Thai, Cyrillic, `tischtennis`, `bulutangkis`, `cầu lông`) | **Valid** — the query language selects the audience |
| Latin words identical across languages (`badminton`, `tennis`, `party`, `fitness`) | **Mixed pool.** Low demand here does **not** prove low demand. Short prefixes are worst — global brands drown them |
| Same language, different storefront (US vs GB, es-ES vs es-MX, TW vs HK) | **Impossible.** Hints cannot do it |

## Competition and per-country truth — Search API

The `country=` parameter here **does** work and is trustworthy.

```sh
curl -s "https://itunes.apple.com/search?term=X&country=us&entity=software&limit=10"
curl -s "https://itunes.apple.com/lookup?id=<appid>&country=<cc>"
```

Competition = rating counts of the top ten. Any claim of the form "market A searches this more than market B" must come from here, never from hints.

## Rank tracking

`scripts/rank-check.py` — same Search API at `limit=200`, find your own `trackId`, one CSV per run day. It is a **proxy** for real store rank: read deltas, never absolute positions. Snapshot before any change; that file is your only control.

## Where a keyword actually gets indexed

Two different mechanisms, don't conflate them:

- **Display fallback** — a storefront you gave no store language *shows* your primary locale. Purely visual.
- **Keyword indexing** — each storefront indexes the name/subtitle/keywords fields of a **fixed set of locales**, whether or not they're displayed. This is what you're spending characters on.

The general rule, triangulated from four ASO vendors (AppTweak, MobileAction, aso.dev, AppFollow — all agreeing, all reverse-engineered, re-verify before a redesign):

- **Local store language + `en-GB` is the pattern for virtually every storefront.** `en-GB` is therefore **not a UK field — it is your global English keyword field**, indexing in GB, AU, DE, FR, IT, ES, MX, BR, KR, CN, TW, HK, RU, NL, SE, PL, TR, TH, VN, ID, SG, IN, SA. Don't spend it on UK-only vocabulary, and don't waste local-language fields on international English terms it already covers.
- **`en-US` is indexed only in the US and Japan.** Japan is the exception that reads `en-US`, not `en-GB` — Japanese-market English terms must sit in `en-US` or `ja`.
- **The US storefront additionally indexes `es-MX`** — ~100 free extra characters in the US. Spend them on genuinely-searched US-Hispanic terms plus `en-US` overflow.
- AU has no `en-AU` from you → `en-GB` is AU's keyword surface. CA displays and indexes your primary as its effective `en-CA` unless you add one.

Because the *union* of indexed fields is searchable per storefront, **a word duplicated across `en-US` / `en-GB` / `es-MX` is wasted characters everywhere those fields reach**. Budget the three as one.

## The three structural diseases

Every market's copy had all three before the audit. Check for them first — they're free character recovery, before any new-word research.

1. **Fields repeating each other.** Words in the name/subtitle written again into keywords. Apple indexes all three fields separately, so each repeat burns ~15 characters per locale for nothing. A linter catches this automatically.
2. **Strong words buried.** The highest-demand term sitting in `keywords` (lowest weight) while `name`/`subtitle` carry an invented category phrase. Fix: promote the real term into name/subtitle.
3. **Betting on dead words.** A category phrase you invented that nobody searches. **Any category term must be hint-verified before it goes into name or subtitle.**

Two corollaries you will otherwise learn the hard way:

- **Conclusions never transfer across languages.** The same characters can be a top-1 suggestion in Traditional Chinese and a dead word in Japanese. Verify every language independently.
- **Compounding rules differ by language.** German won't match `partyspiele` from `party` (the compound must be indexed whole). Korean normalizes spaces (`체감스포츠` ≡ `체감 스포츠`), so one token combines freely. Japanese users don't type spaces, so only compact compounds get suggestions.

## Design the round so it can be proven wrong

A keyword rewrite that only "feels better" teaches nothing. Build the control in:

- **Negative control** — a word you deliberately removed. If rankings for it decay as expected, the mechanism is working. If downloads fall with it, your dead-word hypothesis was wrong.
- **Single-field probes** — place a term in exactly one field (e.g. only in `es-MX`, only in `en-GB`) and watch a storefront that shouldn't otherwise see it. That is a direct test of the indexing map, and the cheapest self-audit that exists.
- **Snapshot t=0** before pushing: rank CSV, per-country downloads, rating counts. Tag the copy in git as the rollback point.
- **Set the review date in advance** (≈1 week) and write down the success criteria before you look.

Reading results:

- **Rank moves first, downloads follow.** Rank up with flat downloads is the normal sequence, not a failure.
- **Rating count is the conversion ceiling.** Zero ratings caps everything copy can do; don't attribute that to the words.
- Don't confuse a traffic spike with success. Free-app-promo bots, a price change, a feature placement — check the shape before crediting the copy.
- Sales & Trends daily reports (`asc analytics`, Finance role + vendor number) give per-country downloads at T+1. Impression/conversion data needs App Analytics, which needs **Admin**.

---

*Verified 2026-08. Both endpoints used here are undocumented and unversioned: the hints
endpoint and the iTunes Search API can change or start rate-limiting without notice, and the
indexing map is reverse-engineered from four ASO vendors rather than published by Apple. Re-run
the single-field probes above before betting a redesign on it — that is exactly what they are
for.*
