"""The failure paths users actually hit — bad input should explain itself, not
raise a traceback."""

import hashlib
import json

from conftest import run_script


def test_rank_check_rejects_terms_file_missing_the_terms_key(tmp_path):
    (tmp_path / "terms.json").write_text(json.dumps({"us": {}}))
    r = run_script("rank-check.py", "--app-id", "1", "--terms", "terms.json",
                   cwd=tmp_path)
    assert r.returncode == 1
    assert "Traceback" not in r.stderr
    assert '"terms"' in r.stderr


def test_rank_check_rejects_non_list_terms(tmp_path):
    (tmp_path / "terms.json").write_text(json.dumps({"us": {"terms": "badminton"}}))
    r = run_script("rank-check.py", "--app-id", "1", "--terms", "terms.json",
                   cwd=tmp_path)
    assert r.returncode == 1
    assert "Traceback" not in r.stderr


def test_rank_check_rejects_unparseable_json(tmp_path):
    (tmp_path / "terms.json").write_text("{not json")
    r = run_script("rank-check.py", "--app-id", "1", "--terms", "terms.json",
                   cwd=tmp_path)
    assert r.returncode == 1
    assert "Traceback" not in r.stderr


def test_rank_check_ignores_underscore_comment_keys(tmp_path):
    (tmp_path / "terms.json").write_text(json.dumps({"_comment": "notes"}))
    r = run_script("rank-check.py", "--app-id", "1", "--terms", "terms.json",
                   cwd=tmp_path)
    assert r.returncode == 1
    assert "no terms to check" in r.stderr


def test_verify_shots_exits_nonzero_when_nothing_is_staged(tmp_path):
    r = run_script("verify-shots.py", "--version-id", "FAKE",
                   "--dir", "./missing", cwd=tmp_path)
    assert r.returncode == 1
    assert "Traceback" not in r.stderr


def test_verify_shots_hashes_with_md5_which_is_what_asc_stores(tmp_path):
    import importlib.util
    import pathlib
    spec = importlib.util.spec_from_file_location(
        "verify_shots",
        pathlib.Path(__file__).resolve().parent.parent / "scripts/verify-shots.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    shots = tmp_path / "en-US"
    shots.mkdir()
    (shots / "01.png").write_bytes(b"pixels")
    assert mod.local([tmp_path], "en-US") == {
        "01.png": hashlib.md5(b"pixels", usedforsecurity=False).hexdigest()
    }
