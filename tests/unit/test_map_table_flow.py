"""map.html's data flow view: the tables SQL files write, from where data comes in to the tables nothing
else reads, with what each file does to the data and the line it was read from.

table_flow (arche_lib/tableflow.py) builds the data from graph.json and columns.json; the layout in
map-template.html (between its arche:tables markers) is run with Node to check that data flows top
to bottom. Node is not part of the skill; those tests are skipped where it is not installed."""
import json
import re
import shutil
import subprocess

import pytest

from conftest import SCRIPTS_DIR

TEMPLATE = SCRIPTS_DIR.parent / "assets" / "map-template.html"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")

PLAIN = {
    "staging/orders.sql": "CREATE TABLE stage.orders AS SELECT id, customer_id, amount FROM raw.orders WHERE status = 'paid';\n",
    "staging/customers.sql": "CREATE TABLE stage.customers AS SELECT id, name FROM raw.customers;\n",
    "marts/revenue.sql": ("CREATE TABLE mart.revenue AS\nSELECT c.name, sum(o.amount) AS revenue\nFROM stage.orders o\n"
                          "JOIN stage.customers c ON c.id = o.customer_id\nGROUP BY c.name;\n"),
    "reports/top.sql": "SELECT name FROM mart.revenue ORDER BY revenue DESC LIMIT 10;\n",
    "app/main.py": "pass\n",
}

DBT = {
    "dbt_project.yml": "name: shop\nversion: '1.0'\nprofile: shop\nmodel-paths: ['models']\nseed-paths: ['seeds']\n",
    "seeds/raw_orders.csv": 'id,customer_id,note\n1,10,"two\nlines"\n2,11,b\n3,10,c\n',
    "seeds/raw_customers.csv": "id,name\n10,Ann\n11,Bo\n",
    "models/stg_orders.sql": "select id as order_id, customer_id from {{ ref('raw_orders') }}\n",
    "models/stg_customers.sql": "select id as customer_id, name from {{ ref('raw_customers') }}\n",
    "models/customers.sql": ("select c.customer_id, c.name, count(o.order_id) as orders\n"
                             "from {{ ref('stg_customers') }} c\n"
                             "left join {{ ref('stg_orders') }} o on o.customer_id = c.customer_id\n"
                             "group by c.customer_id, c.name\n"),
    "models/schema.yml": ("version: 2\nmodels:\n  - name: customers\n    description: One row per customer.\n"
                          "    columns:\n      - name: customer_id\n        tests: [unique, not_null]\n"),
}


def _map_data(out):
    html = (out / "map.html").read_text(encoding="utf-8")
    block = re.search(r'<script type="application/json" id="atlas">(.*?)</script>', html, re.S)[1]
    return html, json.loads(block.replace("\\u003c", "<"))


def _by_name(tables):
    return {node["name"]: (index, node) for index, node in enumerate(tables["nodes"])}


def test_plain_sql_tables_flow_from_outside_tables_to_the_result_with_their_operations(make_repo, run_script, tmp_path):
    out = tmp_path / "out"
    assert run_script("arche.py", make_repo(PLAIN), "--out", out, "--lang", "ko").returncode == 0
    html, data = _map_data(out)
    tables = data["tables"]
    names = _by_name(tables)
    # A query that writes no table (reports/top.sql) is not a step; tables no scanned file writes are outside.
    assert set(names) == {"orders", "customers", "revenue", "raw.orders", "raw.customers"}
    assert names["raw.orders"][1]["kind"] == "outside" and names["raw.orders"][1]["file"] == -1
    files = [item["path"] for item in data["files"]]
    revenue = names["revenue"][1]
    assert revenue["kind"] == "model" and files[revenue["file"]] == "marts/revenue.sql" and revenue["id"] == "mart.revenue"
    assert [op[:2] for op in revenue["ops"]] == [["join", 4], ["aggregate", 2]]
    assert [op[0] for op in names["orders"][1]["ops"]] == ["filter"]
    edges = {(tables["nodes"][a]["name"], tables["nodes"][b]["name"]) for a, b, _, _ in tables["edges"]}
    assert edges == {("raw.orders", "orders"), ("raw.customers", "customers"), ("orders", "revenue"), ("customers", "revenue")}
    assert data["t"]["tables"] == "데이터 흐름"


def test_dbt_seeds_get_their_row_count_from_the_csv_and_models_their_tests(make_repo, run_script, tmp_path):
    out = tmp_path / "out"
    assert run_script("arche.py", make_repo(DBT), "--out", out).returncode == 0
    _, data = _map_data(out)
    names = _by_name(data["tables"])
    seed = names["raw_orders"][1]
    # A quoted line break is one row, not two.
    assert seed["kind"] == "seed" and seed["rows"] == 3 and seed["cols"] == 3 and seed["path"] == "seeds/raw_orders.csv"
    customers = names["customers"][1]
    assert customers["tests"] == 2 and customers["desc"] == "One row per customer."
    assert [op[0] for op in customers["ops"]] == ["join", "aggregate"]
    assert all(node["rows"] is None for node in data["tables"]["nodes"] if node["kind"] == "model")


def test_a_scan_without_tables_has_no_data_flow(make_repo, run_script, tmp_path):
    out = tmp_path / "out"
    assert run_script("arche.py", make_repo({"app/main.py": "import os\n"}), "--out", out).returncode == 0
    _, data = _map_data(out)
    assert "tables" not in data


def test_a_flow_over_the_limit_says_so_instead_of_carrying_the_tables():
    from arche_lib.tableflow import table_flow

    graph = {"written_tables": [{"from": "file:a.sql", "table": "s.a", "line": 1}, {"from": "file:b.sql", "table": "s.b", "line": 1}],
             "edges": [{"kind": "READS", "from": "file:b.sql", "to": "file:a.sql", "table": "s.a", "status": "verified", "evidence": {"line": 1}}]}
    assert table_flow(graph, None, {"files": []}, lambda path: None, ["a.sql", "b.sql"], limit=1) == {"too_large": True, "tables_total": 2, "limit": 1}
    assert table_flow(graph, None, {"files": []}, lambda path: None, ["a.sql", "b.sql"])["edges"] == [[0, 1, 2, 1]]


RUNNER = """
const TF = JSON.parse(process.argv[1]);
const tfUp = TF.nodes.map(() => []), tfDown = TF.nodes.map(() => []);
for (const edge of TF.edges) { tfDown[edge[0]].push(edge[1]); tfUp[edge[1]].push(edge[0]); }
const shown = new Set(TF.nodes.map((node, i) => i));
const into = tfMerge(shown);
const laid = tfLayout(shown, into);
const row = new Map();
laid.rows.forEach((items, y) => items.forEach(i => row.set(i, y)));
console.log(JSON.stringify({rows: laid.rows, row: [...row], into: [...into], stage: [...laid.stageOf]}));
"""


def _layout_js(tables):
    text = TEMPLATE.read_text(encoding="utf-8")
    code = text.split("// arche:tables begin", 1)[1].split("// arche:tables end", 1)[0]
    out = subprocess.run([NODE, "-e", code + RUNNER, json.dumps(tables)], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def _node(name, kind="model"):
    return {"name": name, "id": name, "kind": kind, "file": 0, "line": 1, "cols": 0, "tests": 0, "rows": None, "desc": "", "parse": None, "ops": []}


@needs_node
def test_the_layout_runs_top_to_bottom_and_puts_every_result_on_the_last_row(make_repo, run_script, tmp_path):
    out = tmp_path / "out"
    assert run_script("arche.py", make_repo(PLAIN), "--out", out).returncode == 0
    tables = _map_data(out)[1]["tables"]
    laid = _layout_js(tables)
    row = dict(laid["row"])
    assert all(row[a] < row[b] for a, b, _, _ in tables["edges"])
    stage = dict(laid["stage"])
    names = _by_name(tables)
    assert stage[names["raw.orders"][0]] == "src" and stage[names["orders"][0]] == "mid" and stage[names["revenue"][0]] == "out"
    assert row[names["revenue"][0]] == len(laid["rows"]) - 1


@needs_node
def test_a_model_that_only_feeds_one_model_shares_its_card_and_a_cycle_does_not_hang():
    # stg_a_tmp -> stg_a -> mart <- stg_b ; stg_b reads two tables, so nothing folds into it.
    nodes = [_node("stg_a_tmp"), _node("stg_a"), _node("mart"), _node("stg_b"), _node("raw_b", "outside"), _node("raw_c", "outside")]
    edges = [[0, 1, 2, 1], [1, 2, 2, 1], [3, 2, 2, 1], [4, 3, 2, 1], [5, 3, 2, 1]]
    laid = _layout_js({"nodes": nodes, "edges": edges})
    assert laid["into"] == [[0, 1]]
    assert 0 not in dict(laid["row"])
    cycle = _layout_js({"nodes": [_node("a"), _node("b"), _node("c")], "edges": [[0, 1, 2, 1], [1, 2, 2, 1], [2, 1, 2, 1]]})
    assert sorted(dict(cycle["row"])) == [0, 1, 2]
