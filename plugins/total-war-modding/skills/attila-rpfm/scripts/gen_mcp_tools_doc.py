"""Regenerate references/mcp-tools.md from a live rpfm_server (RPFM 5.x MCP, 'version 2' API).

    python gen_mcp_tools_doc.py [out.md] [--port 45127] [--json tools.json]

The server must be running (the plugin's `rpfm` MCP server starts it; or `python <plugin>/scripts/rpfm_server.py start`).
The tool list is read with a plain streamable-HTTP MCP client (initialize, tools/list, resources/list) and written as
markdown grouped by purpose. Run it again after updating RPFM so the reference matches the tools Claude really sees.
Standard library only.
"""
import argparse
import json
import os
import sys
import time
import urllib.request

GROUPS = [
    ("Session, game and schema", ["set_game", "session_status", "update_schemas", "generate_dependencies_cache",
        "rebuild_dependencies", "schema_tables", "table_definition", "raw_definitions", "table_patches", "patch_column",
        "remove_patches", "set_definition", "delete_definition", "import_patches", "update_schema_from_assembly_kit",
        "missing_definitions", "check_update", "apply_update", "dependency_tables"]),
    ("Open, create, save and configure packs", ["new_pack", "open_pack", "open_vanilla_packs", "save_pack", "close_pack",
        "close_all_packs", "pack_info", "update_pack", "pack_settings", "update_pack_settings", "init_mymod",
        "optimize_pack", "optimizer_options"]),
    ("Files in packs and sources", ["list_files", "read_file", "write_file", "create_file", "add_files_from_disk",
        "copy_files", "duplicate_files", "rename_files", "delete_files", "extract_files", "add_note", "list_notes",
        "delete_note", "live_export", "pack_map", "set_video_format"]),
    ("DB and Loc tables", ["table_info", "table_rows", "edit_table", "export_tsv", "import_tsv", "merge_tables",
        "upgrade_table", "unused_numbers", "column_values", "reference_values", "referencing_columns", "find_definition",
        "find_usages", "rename_key", "add_key_deletes"]),
    ("Localisation", ["find_loc", "loc_source", "row_locs", "generate_missing_locs", "generate_vanilla_texts",
        "list_translations"]),
    ("Search, diagnostics and Lua tests", ["run_search", "list_search_matches", "replace_search_matches", "run_diagnostics",
        "list_diagnostics", "ignore_diagnostics", "run_lua_tests"]),
    ("Startpos (Attila)", ["startpos_campaigns", "generate_startpos", "validate_startpos", "start_startpos",
        "finish_startpos", "keep_startpos_campaign", "extract_startpos_tables", "compare_startpos_tables"]),
    ("Animations and models", ["anims_by_skeleton", "update_anim_ids", "list_animpack", "add_to_animpack",
        "delete_from_animpack", "extract_from_animpack", "export_gltf", "patch_siege_ai"]),
    ("Jobs", ["job_status", "wait_for_job", "cancel_job"]),
]


def post(url, body, sid=None):
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if sid:
        h["Mcp-Session-Id"] = sid
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read().decode("utf-8", "replace")
        sid = r.headers.get("Mcp-Session-Id") or sid
    if "data:" in raw:
        datas = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")]
        raw = datas[-1] if datas else "{}"
    return (json.loads(raw) if raw.strip() else {}), sid


def fetch(port):
    url = "http://127.0.0.1:%d/mcp" % port
    init, sid = post(url, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "doc-gen", "version": "1"}}})
    post(url, {"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    tools, cursor, n = [], None, 2
    while True:
        r, _ = post(url, {"jsonrpc": "2.0", "id": n, "method": "tools/list", "params": {"cursor": cursor} if cursor else {}}, sid)
        tools += r["result"]["tools"]
        cursor = r["result"].get("nextCursor")
        n += 1
        if not cursor:
            break
    res = {}
    try:
        res, _ = post(url, {"jsonrpc": "2.0", "id": n, "method": "resources/list", "params": {}}, sid)
        res = res.get("result", {})
    except Exception:
        pass
    try:  # close the session: RPFM leaks memory from unclosed sessions
        urllib.request.urlopen(urllib.request.Request(url, headers={"Mcp-Session-Id": sid}, method="DELETE"), timeout=10)
    except Exception:
        pass
    return init.get("result", {}), tools, res


def ptype(sch, defs):
    if not isinstance(sch, dict):
        return "any"
    if "$ref" in sch:
        return sch["$ref"].split("/")[-1]
    if "anyOf" in sch or "oneOf" in sch:
        parts = [ptype(s, defs) for s in sch.get("anyOf") or sch.get("oneOf")]
        parts = [p for p in dict.fromkeys(parts) if p != "null"]
        return "|".join(parts) or "any"
    t = sch.get("type")
    if isinstance(t, list):
        t = "|".join(x for x in t if x != "null")
    if t == "array":
        return "[%s]" % ptype(sch.get("items", {}), defs)
    if "const" in sch:
        return repr(sch["const"])
    return t or "any"


def row(t):
    sch = t.get("inputSchema", {})
    defs = sch.get("$defs", {})
    req = set(sch.get("required", []))
    ps = []
    for k, v in sch.get("properties", {}).items():
        ps.append(("**%s**" % k if k in req else k) + " (%s)" % ptype(v, defs))
    desc = " ".join((t.get("description") or "").split()).replace("|", "\\|")
    return "| `%s` | %s | %s |" % (t["name"], ", ".join(ps) or "-", desc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "mcp-tools.md"))
    ap.add_argument("--port", type=int, default=45127)
    ap.add_argument("--json")
    a = ap.parse_args()
    info, tools, res = fetch(a.port)
    if a.json:
        json.dump({"server": info.get("serverInfo"), "tools": tools, "resources": res}, open(a.json, "w", encoding="utf-8"), indent=1)
    by = {t["name"]: t for t in tools}
    lines = ["# RPFM MCP tools (%s %s, %d tools)\n" % (info.get("serverInfo", {}).get("name"), info.get("serverInfo", {}).get("version"), len(tools)),
             "Generated by `scripts/gen_mcp_tools_doc.py` from `tools/list` of a live server on %s. **Bold** parameters are required. "
             "Tool names carry the prefix `mcp__plugin_total-war-modding_rpfm__` in Claude Code. Types: `FileRef` = `{\"source\": <FileSource>, \"path\": \"<path in source>\"}`; "
             "`FileSource` = `{\"pack\": \"<pack key>\"}` or one of the strings `game_files`, `parent_files`, `assembly_kit` (Assembly Kit tables are at `db/<table>/ak_data`).\n"
             % time.strftime("%Y-%m-%d")]
    seen = set()
    for title, names in GROUPS:
        present = [n for n in names if n in by]
        if not present:
            continue
        lines += ["\n## " + title + "\n", "| Tool | Parameters | What it does |", "| --- | --- | --- |"]
        for n in present:
            lines.append(row(by[n]))
            seen.add(n)
    rest = [n for n in sorted(by) if n not in seen]
    if rest:
        lines += ["\n## Other (not grouped yet)\n", "| Tool | Parameters | What it does |", "| --- | --- | --- |"]
        lines += [row(by[n]) for n in rest]
    if res.get("resources"):
        lines += ["\n## Resources (`resources/list`, `resources/read`)\n"]
        for r in res["resources"]:
            lines.append("- `%s`: %s" % (r["uri"], r.get("description", "")))
    out = os.path.abspath(a.out)
    open(out, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print("wrote", out, len(tools), "tools" + ("; ungrouped: " + ", ".join(rest) if rest else ""))


if __name__ == "__main__":
    sys.exit(main())
