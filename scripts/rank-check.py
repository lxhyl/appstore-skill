#!/usr/bin/env python3
"""Spot-check App Store search rank across storefronts, one CSV per run day.

Reads a terms file — {"<country>": {"terms": [...]}, "_comment": ignored} —
queries the iTunes Search API per (country, term), finds the app's position in
the first N results, and writes ranks_<date>.csv.

The Search API is a PROXY for real App Store search rank: read deltas between
runs, never absolute positions. Snapshot before any metadata change — that file
is the only control you get.

Usage:
  python3 rank-check.py --app-id 123456789 --terms terms.json --out ./ranks
  python3 rank-check.py --app-id 123456789 --terms terms.json --limit 200
"""
import argparse
import csv
import datetime
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

DELAY = 1.2  # politeness between calls


def search_rank(app_id: int, term: str, country: str, limit: int) -> tuple[int | None, int]:
    q = urllib.parse.urlencode({
        "term": term, "country": country, "entity": "software", "limit": limit,
    })
    req = urllib.request.Request(
        f"https://itunes.apple.com/search?{q}",
        headers={"User-Agent": "aso-rank-check/1.0"},
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
            results = data.get("results", [])
            for i, item in enumerate(results, start=1):
                if item.get("trackId") == app_id:
                    return i, len(results)
            return None, len(results)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))
    return None, 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--app-id", type=int, required=True)
    ap.add_argument("--terms", required=True, type=pathlib.Path,
                    help='JSON: {"us": {"terms": ["a","b"]}, "de": {...}}')
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("."))
    ap.add_argument("--limit", type=int, default=200)
    args = ap.parse_args()

    try:
        spec = json.loads(args.terms.read_text())
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read {args.terms}: {e}", file=sys.stderr)
        return 1

    plan = []
    for country, cfg in spec.items():
        if country.startswith("_"):
            continue
        if not isinstance(cfg, dict) or "terms" not in cfg:
            print(f'{args.terms}: "{country}" needs a "terms" list, e.g. '
                  f'{{"{country}": {{"terms": ["badminton"]}}}}', file=sys.stderr)
            return 1
        terms = cfg["terms"]
        if not isinstance(terms, list) or not all(isinstance(t, str) for t in terms):
            print(f'{args.terms}: "{country}".terms must be a list of strings',
                  file=sys.stderr)
            return 1
        plan += [(country, t) for t in terms]

    if not plan:
        print(f"{args.terms}: no terms to check", file=sys.stderr)
        return 1

    today = datetime.date.today().isoformat()
    args.out.mkdir(parents=True, exist_ok=True)
    out = args.out / f"ranks_{today}.csv"
    if out.exists():
        print(f"note: overwriting today's existing {out}")

    # Written row by row: a long run interrupted at term 180 of 200 still
    # leaves a usable snapshot, and a snapshot is the only control you get.
    errors = 0
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "country", "term", "rank", "results"])
        w.writeheader()
        for country, term in plan:
            try:
                rank, total = search_rank(args.app_id, term, country, args.limit)
            except Exception as e:
                print(f"{country:3} {term!r}: ERROR {e}", file=sys.stderr)
                rank, total = None, -1
                errors += 1
            w.writerow({"date": today, "country": country, "term": term,
                        "rank": rank if rank is not None else "",
                        "results": total})
            f.flush()
            shown = rank if rank is not None else f">{total}" if total >= 0 else "err"
            print(f"{country:3} {term:<28} rank={shown}")
            time.sleep(DELAY)

    print(f"\nwrote {out} ({len(plan)} rows, {errors} error(s))")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
