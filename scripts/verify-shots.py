#!/usr/bin/env python3
"""Verify the screenshots on App Store Connect are the ones you meant to ship.

Counting is not enough: a set inherited from the previous version has the same
number of files, so a locale that never uploaded still reads as complete. This
compares App Store Connect's `sourceFileChecksum` against the MD5 of the staged
files, per locale and per file — the only check that catches a stale set.

Staging layout expected:  <dir>/<locale>/*.png   (pass --dir more than once to
cover separate sets, e.g. phone and watch, that share a localization).

Usage:
  python3 verify-shots.py --version-id <UUID> --dir ./screenshots/upload
  python3 verify-shots.py --version-id <UUID> --dir ./upload --dir ./watch-upload
  python3 verify-shots.py --version-id <UUID> --dir ./upload --locales en-US,ja
Exit 1 if any locale is not shipping exactly what is staged.

MD5 is what App Store Connect itself keys on — `asc screenshots upload
--skip-existing` skips "files whose MD5 checksum already exists in the target
screenshot set" — so this compares like with like.

Requires Python 3.10+ and an authenticated `asc` on PATH.
"""
import argparse
import hashlib
import json
import pathlib
import subprocess
import time


def asc_json(*args, profile: str | None = None, tries: int = 3):
    """ASC reads fail transiently often enough that a single miss reads as a
    missing upload — retry before believing a zero."""
    cmd = ["asc"] + (["--profile", profile] if profile else []) + list(args)
    for attempt in range(tries):
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode == 0:
            try:
                return json.loads(p.stdout)
            except json.JSONDecodeError:
                pass  # empty stdout happens; retry
        if attempt < tries - 1:
            time.sleep(1.5 * (attempt + 1))
    return None


def loc_id(version_id: str, locale: str, profile: str | None) -> str | None:
    d = asc_json("localizations", "list", "--version", version_id,
                 "--locale", locale, "--output", "json", profile=profile)
    rows = d.get("data", d) if isinstance(d, dict) else (d or [])
    return rows[0]["id"] if rows else None


def remote(localization_id: str, profile: str | None) -> dict[str, str]:
    """{fileName: checksum} across every set on this localization."""
    d = asc_json("screenshots", "list", "--version-localization", localization_id,
                 "--output", "json", profile=profile)
    out = {}
    for s in (d or {}).get("sets", []):
        for shot in s.get("screenshots", []):
            a = shot.get("attributes", {})
            if a.get("fileName"):
                out[a["fileName"]] = a.get("sourceFileChecksum", "")
    return out


def local(dirs: list[pathlib.Path], locale: str) -> dict[str, str]:
    out = {}
    for d in dirs:
        p = d / locale
        if p.is_dir():
            for f in sorted(p.glob("*.png")):
                # not a security hash — this is the checksum ASC itself stores
                out[f.name] = hashlib.md5(
                    f.read_bytes(), usedforsecurity=False
                ).hexdigest()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version-id", required=True, help="App Store version UUID")
    ap.add_argument("--dir", action="append", required=True, type=pathlib.Path,
                    help="staging root holding <locale>/ subdirs (repeatable)")
    ap.add_argument("--locales", help="comma-separated; default = the staged dir names")
    ap.add_argument("--profile", help="asc auth profile")
    args = ap.parse_args()

    if args.locales:
        locales = [s.strip() for s in args.locales.split(",") if s.strip()]
    else:
        locales = sorted({p.name for d in args.dir if d.is_dir()
                          for p in d.iterdir() if p.is_dir()})
    if not locales:
        print("no staged locales found under", *args.dir)
        return 1

    bad = []
    print(f"{'locale':9}{'on ASC':>8}{'match':>7}  status")
    for loc in locales:
        lid = loc_id(args.version_id, loc, args.profile)
        if not lid:
            print(f"{loc:9}{'—':>8}{'—':>7}  localization missing")
            bad.append(f"{loc}: no localization")
            continue
        want, got = local(args.dir, loc), remote(lid, args.profile)
        if not want:
            print(f"{loc:9}{len(got):>8}{'—':>7}  nothing staged locally")
            bad.append(f"{loc}: nothing staged")
            continue
        same = [n for n, c in want.items() if got.get(n) == c]
        missing = [n for n in want if n not in got]
        stale = [n for n in want if n in got and got[n] != want[n]]
        extra = [n for n in got if n not in want]
        status = "ok"
        if missing or stale or extra:
            parts = []
            if missing:
                parts.append(f"missing {','.join(sorted(missing)[:3])}")
            if stale:
                parts.append(f"differs {','.join(sorted(stale)[:3])}")
            if extra:
                parts.append(f"leftover {','.join(sorted(extra)[:3])}")
            status = "⚠ " + "; ".join(parts)
            bad.append(f"{loc}: {status}")
        print(f"{loc:9}{len(got):>8}{len(same):>7}  {status}")

    print()
    if bad:
        print(f"{len(bad)} locale(s) not shipping what was staged:")
        for b in bad:
            print("  -", b)
        return 1
    print("every locale matches the staged files byte for byte")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
