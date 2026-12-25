import time

from arche_lib import hotspots
from arche_lib.langs.rust import extract
from arche_lib.langs.rust_cargo import read_packages
from arche_lib.lexer import RUST, mask
from arche_lib.report import _audit
from test_graph_multilang import _graph

CARGO = '[package]\nname = "demo"\nversion = "0.1.0"\nedition = "2021"\n'


def _links(graph):
    return {(e["from"][5:], (e["to"] or "")[5:], e["status"], e.get("rule") or e.get("reason"))
            for e in graph["edges"] if e["kind"] == "IMPORTS"}


def _specs(text):
    return [(item["form"], item["spec"]) for item in extract("src/lib.rs", text)["imports"]]


def test_lifetimes_characters_and_raw_strings_do_not_hide_code():
    text = ("fn f<'a>(x: &'a str) -> char { '\"' }\n"
            "const A: &str = r#\"use crate::no; \"quoted\" \"#;\n"
            "const B: &str = \"two\nlines use crate::no;\";\n"
            "/* outer /* use crate::no; */ still a comment */\n"
            "const C: [char; 3] = ['\\'', '\\u{1F600}', '{'];\n"
            "use crate::yes;\n")
    masked = mask(text, RUST)
    assert masked.balanced
    assert _specs(text) == [("use", "crate::yes")]


def test_use_trees_keep_every_leaf_alias_and_glob():
    found = extract("src/lib.rs", "pub use a::{self, b::{C as D, E}, f::*};\nuse ::outer::x;\n")["imports"]
    leaves = {leaf for item in found for leaf in item["leaves"]}
    assert leaves == {("a",), ("a", "b", "C"), ("a", "b", "E"), ("a", "f", "*"), ("", "outer", "x")}
    assert [bool(item.get("reexport")) for item in found if item["spec"].startswith("a")] == [True] * 3


def test_items_of_a_file_and_not_of_its_functions_or_macros_are_symbols():
    text = ("pub struct A;\npub(crate) async fn run() { fn inner() {} }\n"
            "pub const fn size() -> usize { 1 }\nconst _: () = ();\n"
            "macro_rules! make { ($n:ident) => { pub struct $n; } }\n"
            "pin_project! { pub struct Wrapped { a: u8 } }\nmod inline { pub fn hidden() {} }\n")
    symbols = {(s["name"], s["kind"], s["exported"]) for s in extract("src/lib.rs", text)["symbols"]}
    assert symbols == {("A", "struct", True), ("run", "function", True), ("size", "function", True),
                       ("make", "macro", False), ("Wrapped", "struct", True)}


def test_cargo_reads_renames_workspace_dependencies_and_targets():
    files = {
        "Cargo.toml": '[workspace]\nmembers = ["app", "lib"]\n[workspace.package]\nedition = "2021"\n'
                      '[workspace.dependencies]\nshared = { package = "my-lib", path = "lib" }\n',
        "app/Cargo.toml": '[package]\nname = "app"\nedition.workspace = true\n[[bin]]\nname = "tool"\npath = "tools/tool.rs"\n'
                          '[dependencies]\nshared.workspace = true\nserde = "1"\n[target."cfg(unix)".dependencies.sys]\npackage = "unix-sys"\n',
        "lib/Cargo.toml": '[package]\nname = "my-lib"\n[lib]\nname = "core_lib"\npath = "src/root.rs"\n',
    }
    sources = {"app/src/main.rs", "app/tools/tool.rs", "app/tests/it.rs", "app/tests/common/mod.rs", "lib/src/root.rs"}
    packages = read_packages(frozenset(files) | sources, frozenset(sources), files.get)
    app = packages["app"]
    assert app.edition == "2021" and app.lib is None
    assert app.roots == ("app/src/main.rs", "app/tools/tool.rs", "app/tests/it.rs")
    assert {name: item["package"] for name, item in app.dependencies.items()} == {
        "shared": "my-lib", "serde": "serde", "sys": "unix-sys"}
    assert packages["lib"].lib == ("core_lib", "lib/src/root.rs") and packages["lib"].edition == ""


def test_paths_mean_what_they_mean_in_their_module():
    graph = _graph({
        "Cargo.toml": CARGO + "[dependencies]\nserde = \"1\"\n",
        "src/lib.rs": "pub mod a;\npub mod b;\n",
        "src/a.rs": "pub mod deep;\npub fn go() { self::deep::run(); }\n",
        "src/a/deep.rs": "use super::super::b::Item;\nuse serde::Serialize;\npub fn run() { let _ = Kind::First; }\n",
        "src/b.rs": "pub struct Item;\nmod tests { use super::Item; use crate::a::go; }\n",
    })
    assert _links(graph) == {
        ("src/lib.rs", "src/a.rs", "verified", "rust_mod"), ("src/lib.rs", "src/b.rs", "verified", "rust_mod"),
        ("src/a.rs", "src/a/deep.rs", "verified", "rust_mod"), ("src/a.rs", "src/a/deep.rs", "verified", "rust_module_item"),
        ("src/a/deep.rs", "src/b.rs", "verified", "rust_module_item"), ("src/b.rs", "src/a.rs", "verified", "rust_module_item"),
    }
    assert [(x["from"][5:], x["package"]) for x in graph["externals"]] == [("src/a/deep.rs", "serde")]


def test_a_missing_module_is_unresolved_and_an_unseen_name_is_inferred():
    graph = _graph({
        "Cargo.toml": CARGO,
        "src/lib.rs": "mod gone;\nmod made;\nuse made::Built;\nuse crate::nowhere::deeper::x;\n",
        "src/made.rs": "build!(Built);\n",
    })
    assert _links(graph) == {
        ("src/lib.rs", "", "unresolved", "module_not_found"), ("src/lib.rs", "src/made.rs", "verified", "rust_mod"),
        ("src/lib.rs", "src/made.rs", "inferred", "rust_module_unseen_item"),
    }


def test_a_macro_links_only_the_files_it_reaches():
    graph = _graph({
        "Cargo.toml": CARGO,
        "src/lib.rs": "#[macro_use]\nmod macros;\nmod closed;\nmod user;\nmacro_rules! top { () => {} }\n",
        "src/macros.rs": "macro_rules! shared { () => {} }\nfn f() { macro_rules! local { () => {} } }\n",
        "src/closed.rs": "macro_rules! writeln { () => {} }\n",
        "src/user.rs": "fn f() { shared!(); writeln!(); local!(); top!(); vec![1]; }\n",
    })
    macros = {link[:3] for link in _links(graph) if link[3] == "rust_macro_in_scope"}
    assert macros == {("src/user.rs", "src/macros.rs", "inferred"), ("src/user.rs", "src/lib.rs", "inferred")}


def test_a_loop_inside_a_crate_is_not_an_import_cycle():
    graph = _graph({
        "Cargo.toml": CARGO,
        "src/lib.rs": "mod a;\npub struct Root;\n",
        "src/a.rs": "use crate::Root;\n",
    })
    links = {link[:2] for link in _links(graph)}
    assert links == {("src/lib.rs", "src/a.rs"), ("src/a.rs", "src/lib.rs")}
    assert all(edge["same_crate"] for edge in graph["edges"])
    assert not any(hotspots._strict(edge) for edge in graph["edges"])
    assert "One observed static import cycle" not in _audit(graph["edges"], {})


def test_files_without_a_manifest_still_link():
    graph = _graph({"tool/main.rs": "mod helper;\nuse helper::go;\nuse regex::Regex;\n", "tool/helper.rs": "pub fn go() {}\n"})
    assert {link[:3] for link in _links(graph)} == {("tool/main.rs", "tool/helper.rs", "verified")}
    assert [x["package"] for x in graph["externals"]] == ["regex"]


def test_branches_are_counted_per_function_and_not_in_tests():
    text = ("fn pick<'a>(n: Option<u8>) -> u8 {\n"
            "    // if this were code\n"
            "    let Some(n) = n else { return 0 };\n"
            "    if n > 1 && n < 9 { return 1 }\n"
            "    match n { 0 => 1, 1 | 2 => 2, _ => 3 }\n"
            "}\n"
            "#[cfg(test)]\nmod tests { fn t() { if true {} } }\n")
    total, functions = hotspots.complexity(text, "rust")
    assert [name for name, _, _ in functions] == ["pick"]
    assert functions[0][2] == total > 3


def test_large_files_are_read_in_linear_time():
    text = "".join(f"fn f{i}<'a>(x: &'a [u8]) -> u8 {{ if x.is_empty() {{ m::go({i}) }} else {{ call!(x) }} }}\n" for i in range(6000))
    text += "(" * 4000 + "\n" + "#[" * 2000 + "'" * 2000
    started = time.perf_counter()
    extract("src/lib.rs", text)
    hotspots.complexity(text, "rust")
    assert time.perf_counter() - started < 10
