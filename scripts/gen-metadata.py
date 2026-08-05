#!/usr/bin/env python3
"""Generate the canonical `asc` metadata tree from `source/<locale>.md`.

Store copy is a build, not writing: `source/*.md` is the only editable truth and
this produces the JSON tree that `asc metadata push` reads. Never hand-edit the
output — regenerate it.

    source/<locale>.md  ──►  metadata/app-info/<locale>.json
                             metadata/version/<VERSION>/<locale>.json

`version` is singular; that is what `asc metadata pull` produces and what `push`
expects. `asc metadata validate` decodes strictly and REJECTS UNKNOWN KEYS, so
only the fields Apple defines for each resource are emitted, and fields with no
value are omitted rather than written as "" (an empty string is a value, and
would blank the live field).

Usage:
  python3 gen-metadata.py --version 1.2.2
  python3 gen-metadata.py --version 1.2.2 --source ./source --out ./metadata
  python3 gen-metadata.py --version 1.2.2 --locales en-US,de-DE

Then, always in this order:
  asc metadata validate --dir metadata
  asc metadata push --app "$APP" --app-info "$APP_INFO_ID" --version 1.2.2 --dir metadata --dry-run
  asc metadata push --app "$APP" --app-info "$APP_INFO_ID" --version 1.2.2 --dir metadata

Requires Python 3.10+.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from source_format import (  # noqa: E402
    FIELDS,
    SourceError,
    load_locale,
    locale_files,
)

# ── Change these for your project ────────────────────────────────────────────
SUPPORT_URL = "https://example.com/support"
MARKETING_URL = "https://example.com"
PRIVACY_POLICY_URL = "https://example.com/privacy"
# Copyright is NOT part of this tree — it lives on the version record:
#   asc versions create --copyright "2026 Your Company"
#   asc versions update --copyright "2026 Your Company"
# ─────────────────────────────────────────────────────────────────────────────

#: Only these keys survive `asc metadata validate`'s strict decode.
APP_INFO_KEYS = {"name", "subtitle", "privacyPolicyUrl", "privacyChoicesUrl",
                 "privacyPolicyText"}
VERSION_KEYS = {"description", "keywords", "marketingUrl", "promotionalText",
                "supportUrl", "whatsNew"}

SHARED_APP_INFO = {"privacyPolicyUrl": PRIVACY_POLICY_URL}
SHARED_VERSION = {"supportUrl": SUPPORT_URL, "marketingUrl": MARKETING_URL}


def split_fields(values: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    """Apple's split, not ours: name/subtitle live on the app-info localization
    (they survive across versions), everything else on the version localization."""
    app_info = {k: v for k, v in SHARED_APP_INFO.items() if v}
    version = {k: v for k, v in SHARED_VERSION.items() if v}
    for _heading, key, _limit, resource in FIELDS:
        value = values.get(key, "").strip()
        if not value:
            continue  # omit: "" is a value and would blank the live field
        (app_info if resource == "app-info" else version)[key] = value
    return app_info, version


def write_json(path: pathlib.Path, payload: dict[str, str], allowed: set[str]) -> None:
    unknown = set(payload) - allowed
    if unknown:
        raise SourceError(f"{path}: unknown key(s) {sorted(unknown)} would fail "
                          f"`asc metadata validate`")
    path.parent.mkdir(parents=True, exist_ok=True)
    # sort_keys + trailing newline so regenerating produces no spurious git diff
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--version", required=True,
                    help="the ASC VERSION RECORD string (`asc versions list`), "
                         "not the binary's MARKETING_VERSION")
    ap.add_argument("--source", type=pathlib.Path, default=pathlib.Path("source"),
                    help="directory of <locale>.md files (default: ./source)")
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("metadata"),
                    help="output metadata root (default: ./metadata)")
    ap.add_argument("--locales", help="comma-separated subset; default = every source file")
    args = ap.parse_args()

    if not args.source.is_dir():
        print(f"no source directory at {args.source}", file=sys.stderr)
        return 1

    files = locale_files(args.source)
    if args.locales:
        wanted = {s.strip() for s in args.locales.split(",") if s.strip()}
        files = [p for p in files if p.stem in wanted]
        missing = wanted - {p.stem for p in files}
        if missing:
            print(f"no source file for: {', '.join(sorted(missing))}", file=sys.stderr)
            return 1
    if not files:
        print(f"no <locale>.md files under {args.source}", file=sys.stderr)
        return 1

    written = 0
    for path in files:
        locale = path.stem
        try:
            values = load_locale(path)
            app_info, version = split_fields(values)
            write_json(args.out / "app-info" / f"{locale}.json", app_info, APP_INFO_KEYS)
            write_json(args.out / "version" / args.version / f"{locale}.json",
                       version, VERSION_KEYS)
        except SourceError as e:
            print(f"ERROR {e}", file=sys.stderr)
            return 1
        written += 2
        print(f"{locale:9} app-info[{len(app_info)}] version[{len(version)}]")

    print(f"\nwrote {written} files under {args.out} for version {args.version}")
    print(f"next: asc metadata validate --dir {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
