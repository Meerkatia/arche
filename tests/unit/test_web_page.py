"""The no-install page (docs/web, served at /arche/web/): the browser downloads a public repository's
files from GitHub and runs the arche scripts in Pyodide. These tests check the parts that can run
without a browser: the engine zip that tools/web_engine.py packs runs `arche.main` on a folder with
no git, as it does in Pyodide; the Pages workflow ships what the page loads; and the address box
accepts what people paste. Node is not part of the skill; the address test is skipped without it."""
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from arche_lib.langs import LANG_BY_EXT

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "docs" / "web"
WORKFLOW = ROOT / ".github" / "workflows" / "pages.yml"
NODE = shutil.which("node")

REPO = {
    "app/main.py": "from app import db\n\nprint(db.connect())\n",
    "app/db.py": "def connect():\n    return 'ok'\n",
    "models/orders.sql": "CREATE TABLE mart.orders AS SELECT id, amount FROM raw.orders WHERE amount > 0;\n",
    "logo.png": "not really an image",
}


def build_engine(tmp_path):
    out = tmp_path / "arche-engine.zip"
    subprocess.run([sys.executable, str(ROOT / "tools" / "web_engine.py"), str(out)], check=True,
                   capture_output=True)
    return out


def test_engine_zip_holds_the_skill_scripts_and_assets(tmp_path):
    names = zipfile.ZipFile(build_engine(tmp_path)).namelist()
    assert "skill/scripts/arche.py" in names
    assert "skill/scripts/arche_lib/__init__.py" in names
    assert "skill/assets/map-template.html" in names
    assert not [name for name in names if "__pycache__" in name or name.endswith(".pyc")]


def test_engine_zip_is_the_same_for_the_same_files(tmp_path):
    first = build_engine(tmp_path).read_bytes()
    assert build_engine(tmp_path).read_bytes() == first


def test_engine_runs_arche_on_a_folder_without_git(tmp_path):
    # The page unpacks the zip at /arche and calls arche.main the same way.
    with zipfile.ZipFile(build_engine(tmp_path)) as archive:
        archive.extractall(tmp_path / "engine")
    repo = tmp_path / "repo" / "shop"
    for path, text in REPO.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text, encoding="utf-8")
    script = ("import json, sys\nsys.dont_write_bytecode = True\nsys.path.insert(0, sys.argv[1])\nimport arche\n"
              "print(json.dumps(arche.main([sys.argv[2], '--out', sys.argv[3], '--lang', 'ko'])))")
    done = subprocess.run([sys.executable, "-I", "-c", script, str(tmp_path / "engine" / "skill" / "scripts"),
                           str(repo), str(tmp_path / "out")], check=True, capture_output=True, text=True)
    summary = json.loads(done.stdout.strip().splitlines()[-1])
    assert summary["analyzed"] == 3
    assert summary["commit"] is None
    page = (tmp_path / "out" / "map.html").read_text(encoding="utf-8")
    assert "mart.orders" in page
    report = (tmp_path / "out" / "report.html").read_text(encoding="utf-8")
    # app.js moves the frame between the two pages through these exact strings.
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert page.count('"report":"report.html"') == 1 and "'\"report\":\"report.html\"'" in app
    assert 'href="map.html#' in report and "a[href^=\"map.html\"]" in app


def test_pages_workflow_ships_what_the_page_loads():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "cp -R docs/web/. _site/web/" in workflow
    assert "python3 tools/web_engine.py _site/web/arche-engine.zip" in workflow
    assert re.search(r"PYODIDE_VERSION: \d+\.\d+\.\d+\n", workflow)
    shipped = set(re.search(r"cp (pyodide\.mjs[^\"]*?) \"\$GITHUB_WORKSPACE", workflow).group(1).split())
    assert {"pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"} <= shipped
    worker = (WEB / "worker.js").read_text(encoding="utf-8")
    assert "'pyodide/pyodide.mjs'" in worker and "'arche-engine.zip'" in worker
    page = (WEB / "index.html").read_text(encoding="utf-8")
    for asset in re.findall(r'(?:src|href)="([\w.-]+\.(?:js|css))"', page):
        assert (WEB / asset).is_file(), asset
    # The page runs the scripts a change touches, so such a change must redeploy it.
    for path in ("docs/web/**", "skills/arche/scripts/**", "skills/arche/assets/**", "tools/web_engine.py"):
        assert "      - " + path + "\n" in workflow


def test_worker_reads_code_first_in_every_language_the_scan_covers():
    worker = (WEB / "worker.js").read_text(encoding="utf-8")
    code = re.compile(re.search(r"const CODE = /(.*)/i;", worker).group(1), re.I)
    media = re.compile(re.search(r"const MEDIA = /(.*)/i;", worker).group(1), re.I)
    for suffix in LANG_BY_EXT:
        assert code.search("src/file" + suffix), suffix
        assert not media.search("src/file" + suffix), suffix


def test_page_and_worker_reach_only_github():
    hosts = set()
    for name in ("app.js", "worker.js", "index.html"):
        hosts |= set(re.findall(r"https://([\w.-]+)/", (WEB / name).read_text(encoding="utf-8")))
    assert hosts <= {"api.github.com", "raw.githubusercontent.com", "github.com", "meerkatia.github.io"}


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_address_box_reads_what_people_paste():
    cases = {
        "pallets/click": {"owner": "pallets", "name": "click", "ref": ""},
        " https://github.com/dbt-labs/jaffle_shop_duckdb ": {"owner": "dbt-labs", "name": "jaffle_shop_duckdb", "ref": ""},
        "github.com/Meerkatia/arche.git": {"owner": "Meerkatia", "name": "arche", "ref": ""},
        "https://github.com/fivetran/dbt_stripe/tree/v0.15.0": {"owner": "fivetran", "name": "dbt_stripe", "ref": "v0.15.0"},
        "https://www.github.com/pallets/click/?tab=readme": {"owner": "pallets", "name": "click", "ref": ""},
        "pallets": None,
        "pallets/click/blob/main/README.md": None,
        "a/..": None,
        "https://gitlab.com/a/b": None,
    }
    script = ("import(process.argv[1]).then(m => console.log(JSON.stringify("
              "JSON.parse(process.argv[2]).map(text => m.parse(text)))))")
    done = subprocess.run([NODE, "--input-type=module", "-e", script, (WEB / "app.js").as_uri(), json.dumps(list(cases))],
                          check=True, capture_output=True, text=True)
    assert json.loads(done.stdout) == list(cases.values())


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_page_says_everything_in_english_and_korean():
    script = ("import(process.argv[1]).then(m => console.log(JSON.stringify(Object.fromEntries(Object.entries(m.TEXT)"
              ".map(([lang, t]) => [lang, {keys: Object.keys(t), errors: Object.keys(t.errors), title: t.title}])))))")
    done = subprocess.run([NODE, "--input-type=module", "-e", script, (WEB / "app.js").as_uri()],
                          check=True, capture_output=True, text=True)
    text = json.loads(done.stdout)
    assert sorted(text) == ["en", "ko"]
    assert text["en"]["keys"] == text["ko"]["keys"]
    assert text["en"]["errors"] == text["ko"]["errors"]
    page = (WEB / "index.html").read_text(encoding="utf-8")
    assert set(re.findall(r'data-t="(\w+)"', page)) <= set(text["en"]["keys"])
    assert text["en"]["title"] in page
    # The example pictures show the map in the language of the page.
    for shot in re.findall(r'data-shot="(\w+)"', page):
        for lang in text:
            assert (WEB / "img" / f"{shot}-{lang}.webp").is_file(), (shot, lang)
