"""The table flow map.html draws in its data flow view: tables from where data comes in to the tables
nothing else reads, with what each SQL file does on the way.

graph.json says which file writes which table and which tables a file reads; columns.json says how
each column of a table is made (joined on, aggregated, filtered, windowed, renamed). Nothing is run,
so a row count is given only for a CSV file in the repository that a dbt seed loads; a table that
no scanned file writes is an outside table. A file that writes no table (a test, an analysis, a
dashboard query) is not a step of the flow. Every operation carries the line it was read from."""
from __future__ import annotations

import csv
import io
from typing import Callable, Dict, List, Optional, Tuple

from .column_impact import _edges

MAX_TABLES = 3000
EXPRESSION_CHARS = 120
SEED_BYTES = 20 * 1024 * 1024
STATUS_RANK = {"verified": 2, "inferred": 1}
# Column edge kinds as the flow names them, in the order a card lists them.
OPS = (("join", ("join_key",)), ("aggregate", ("aggregate", "group_key")), ("filter", ("filter",)),
       ("window", ("window",)), ("rename", ("rename",)))
PARSE_RANK = {"parsed": 0, "partial": 1, "parse_error": 2}


def _short(table: str) -> str:
    """The name after the last dot, the way a model or a seed is named in the files."""
    return table.rsplit(".", 1)[-1]


def _seed_rows(text: str) -> Optional[int]:
    """Data rows of a CSV file with one header row; quoted line breaks count once."""
    try:
        rows = sum(1 for row in csv.reader(io.StringIO(text)) if row)
    except csv.Error:
        return None
    return max(0, rows - 1)


def _seeds(inventory: dict) -> Dict[str, str]:
    """CSV files by name, for the outside tables a dbt seed makes. A name two files share is left out."""
    found: Dict[str, List[str]] = {}
    for entry in inventory.get("files", ()):
        path = entry.get("path", "")
        if path.lower().endswith(".csv") and "sha256" in entry:
            found.setdefault(path.rsplit("/", 1)[-1][:-4].lower(), []).append(path)
    return {name: paths[0] for name, paths in found.items() if len(paths) == 1}


def table_flow(graph: dict, columns: Optional[dict], inventory: dict, read: Callable[[str], Optional[str]],
               file_paths: List[str], limit: int = MAX_TABLES) -> Optional[dict]:
    """The `tables` entry of the map's data, or None when no scanned file writes a table that another reads.

    A node is `{name, id, kind, file, line, cols, tests, rows, desc, parse, ops}`: `kind` is model (a
    scanned file writes it), seed (a CSV file in the repository by that name) or outside; `file` is the
    index of its file in the map's file list (-1 for none), `ops` lists `[op, line, expression]` read
    from that file. An edge is `[from, to, status, line]`: `from` feeds `to`, `status` 2 when the scan
    resolved the read (or read a table from outside), 1 when it inferred it, and `line` is where the
    reading file names the table."""
    file_index = {path: position for position, path in enumerate(file_paths)}
    written: Dict[str, List[Tuple[str, int]]] = {}
    for item in graph.get("written_tables", ()):
        path = item.get("from", "")[5:]
        if path in file_index and isinstance(item.get("table"), str):
            written.setdefault(path, []).append((item["table"], item.get("line") or 1))
    if not written:
        return None
    nodes: Dict[str, dict] = {}
    for path, tables in sorted(written.items()):
        for table, line in tables:
            nodes.setdefault(table, {"name": _short(table), "id": table, "kind": "model", "file": file_index[path],
                                     "path": path, "line": line, "cols": 0, "tests": 0, "rows": None, "desc": "",
                                     "parse": None, "ops": []})

    seeds = _seeds(inventory)
    edges: Dict[Tuple[str, str], List[int]] = {}
    # A table no scanned file writes is either a READS edge with no target or an external_tables entry.
    outside = [{"kind": "READS", "from": item.get("from", ""), "table": item.get("table"), "to": None, "status": "verified",
                "evidence": {"line": item.get("line") or 0}} for item in graph.get("external_tables", ())]
    for edge in list(graph.get("edges", ())) + outside:
        if edge.get("kind") != "READS" or not isinstance(edge.get("table"), str):
            continue
        reader = edge.get("from", "")[5:]
        if reader not in written:
            continue
        name = edge["table"]
        source_path = (edge.get("to") or "")[5:]
        sources = [table for table, _ in written.get(source_path, ())]
        matching = [table for table in sources if _short(table).lower() == _short(name).lower()]
        sources = matching or sources
        if not sources:
            key = "outside:" + name.lower()
            if key not in nodes:
                seed = seeds.get(_short(name).lower())
                node = {"name": name, "id": name, "kind": "outside", "file": -1, "path": None, "line": 0, "cols": 0,
                        "tests": 0, "rows": None, "desc": "", "parse": None, "ops": []}
                if seed is not None:
                    text = read(seed)
                    node.update(kind="seed", path=seed, file=file_index.get(seed, -1), line=1)
                    if text is not None and len(text) <= SEED_BYTES:
                        node["rows"] = _seed_rows(text)
                        header = text.split("\n", 1)[0]
                        node["cols"] = len(next(csv.reader([header]), [])) if header.strip() else 0
                nodes[key] = node
            sources = [key]
        evidence = edge.get("evidence") if isinstance(edge.get("evidence"), dict) else {}
        status = STATUS_RANK.get(edge.get("status"), 0)
        for target, _ in written[reader]:
            for source in sources:
                if source == target:
                    continue
                pair = edges.setdefault((source, target), [status, evidence.get("line") or 0])
                pair[0] = max(pair[0], status)
    if not edges:
        return None
    if len(nodes) > limit:
        return {"too_large": True, "tables_total": len(nodes), "limit": limit}

    for model in graph.get("dbt_models", ()):
        path = (model.get("file") or "")[5:]
        for table, _ in written.get(path, ()):
            node = nodes[table]
            node["tests"] = len(model.get("tests") or ()) + sum(len(column.get("tests") or ()) for column in model.get("columns") or ())
            node["desc"] = str(model.get("description") or "")[:300]
            node["cols"] = len(model.get("columns") or ())
    if isinstance(columns, dict):
        table_of = {}
        counted: Dict[str, int] = {}
        for column in columns.get("columns", ()):
            if isinstance(column, dict) and isinstance(column.get("table"), str):
                table_of[column.get("id")] = column["table"]
                counted[column["table"]] = counted.get(column["table"], 0) + 1
        for table, count in counted.items():
            if table in nodes and nodes[table]["kind"] == "model":
                nodes[table]["cols"] = max(nodes[table]["cols"], count)
        first: Dict[Tuple[str, str], Tuple[int, str]] = {}
        kind_op = {kind: op for op, kinds in OPS for kind in kinds}
        for edge in _edges(columns):
            op = kind_op.get(edge.get("kind"))
            target = edge.get("to", "")
            table = target[6:] if target.startswith("table:") else table_of.get(target)
            node = nodes.get(table)
            evidence = edge.get("evidence") if isinstance(edge.get("evidence"), dict) else {}
            if op is None or node is None or evidence.get("path") != node["path"]:
                continue
            line = evidence.get("line") if type(evidence.get("line")) is int else 0
            expression = edge.get("expression") if isinstance(edge.get("expression"), str) else ""
            if (table, op) not in first or line < first[table, op][0]:
                first[table, op] = (line, expression[:EXPRESSION_CHARS])
        for (table, op), (line, expression) in first.items():
            nodes[table]["ops"].append([op, line, expression])
        order = {op: position for position, (op, _) in enumerate(OPS)}
        for node in nodes.values():
            node["ops"].sort(key=lambda item: order[item[0]])
        for statement in columns.get("statements", ()):
            for table, _ in written.get(statement.get("path"), ()):
                status = statement.get("status")
                if status in PARSE_RANK and PARSE_RANK[status] >= PARSE_RANK.get(nodes[table]["parse"], -1):
                    nodes[table]["parse"] = status

    keys = list(nodes)
    position = {key: index for index, key in enumerate(keys)}
    out_nodes = []
    for key in keys:
        node = nodes[key]
        out_nodes.append({field: node[field] for field in ("name", "id", "kind", "file", "line", "cols", "tests", "rows", "desc", "parse", "ops")}
                         | ({"path": node["path"]} if node["file"] < 0 and node["path"] else {}))
    return {"nodes": out_nodes, "edges": sorted([position[a], position[b], status, line] for (a, b), (status, line) in edges.items())}
