import json

from conftest import CLEAN, run_script, swap, write_source

APP_INFO_KEYS = {"name", "subtitle", "privacyPolicyUrl", "privacyChoicesUrl",
                 "privacyPolicyText"}
VERSION_KEYS = {"description", "keywords", "marketingUrl", "promotionalText",
                "supportUrl", "whatsNew"}


def generate(project, *extra):
    r = run_script("gen-metadata.py", "--version", "1.2.2", *extra, cwd=project)
    assert r.returncode == 0, r.stderr
    return r


def test_writes_apples_split_of_the_fields(project):
    generate(project)
    app_info = json.loads((project / "metadata/app-info/en-US.json").read_text())
    version = json.loads((project / "metadata/version/1.2.2/en-US.json").read_text())

    # name/subtitle survive across versions, so they live on app-info
    assert app_info["name"] == "Rally Coach"
    assert app_info["subtitle"] == "Score every rally"
    assert "description" not in app_info
    assert version["description"].startswith("Track matches")
    assert version["whatsNew"].startswith("Faster startup")


def test_emits_only_keys_asc_accepts(project):
    """`asc metadata validate` decodes strictly and rejects unknown keys."""
    generate(project)
    app_info = json.loads((project / "metadata/app-info/en-US.json").read_text())
    version = json.loads((project / "metadata/version/1.2.2/en-US.json").read_text())
    assert set(app_info) <= APP_INFO_KEYS
    assert set(version) <= VERSION_KEYS


def test_directory_is_version_singular(project):
    generate(project)
    assert (project / "metadata/version/1.2.2").is_dir()
    assert not (project / "metadata/versions").exists()


def test_empty_value_is_omitted_not_written_as_empty_string(project):
    """An empty string is a value — writing it would blank the live field."""
    write_source(project, text=swap(CLEAN, "Promotional Text", ""))
    generate(project)
    version = json.loads((project / "metadata/version/1.2.2/en-US.json").read_text())
    assert "promotionalText" not in version


def test_regenerating_is_byte_identical(project):
    generate(project)
    first = (project / "metadata/version/1.2.2/en-US.json").read_bytes()
    generate(project)
    assert (project / "metadata/version/1.2.2/en-US.json").read_bytes() == first


def test_shared_urls_are_written_into_every_locale(project):
    write_source(project, locale="de-DE")
    generate(project)
    for locale in ("en-US", "de-DE"):
        version = json.loads(
            (project / f"metadata/version/1.2.2/{locale}.json").read_text())
        assert version["supportUrl"] and version["marketingUrl"]


def test_unknown_locale_is_rejected_rather_than_silently_skipped(project):
    r = run_script("gen-metadata.py", "--version", "1.2.2",
                   "--locales", "fr-FR", cwd=project)
    assert r.returncode == 1
    assert "fr-FR" in r.stderr


def test_missing_source_directory_exits_nonzero(tmp_path):
    r = run_script("gen-metadata.py", "--version", "1.2.2", cwd=tmp_path)
    assert r.returncode == 1
