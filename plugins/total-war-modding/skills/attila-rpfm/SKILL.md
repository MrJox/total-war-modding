---
name: attila-rpfm
description: Create, inspect and edit Total War mod packs (.pack) with RPFM, through its MCP server (rpfm_server 5.x, tools of the `rpfm` MCP server; RPFM supports every Total War game since Empire, so this also applies to other games) or rpfm_cli. Written for Attila. Covers opening and saving packs, reading and editing DB tables and .loc files, adding Lua/XML/images/models, TSV round trips, vanilla and dependency lookups, searches, diagnostics, Lua tests, optimizing, live export and startpos building. Use whenever the task is "edit/extract/add/diff/validate something in a pack", "add a unit/building/event/loc line to my mod", or "make a new mod pack".
---

# Modding Total War packs with RPFM (Attila first)

Setup, paths and the shared scripts are in the `attila-modding` skill. Paths of RPFM and the game come from the toolkit config (`python <plugin>/scripts/configure.py` shows them; `/total-war-modding:setup` fixes them). For another Total War game change the game key (`set_game`) and read `total-war-modding` ("Adapting to another game").

**RPFM version.** This skill is for the **5.x server** (`rpfm_server` 5.3.2, 95 tools: `set_game`, `open_pack`, `table_rows`, `edit_table`, ...; reference `references/mcp-tools.md`, regenerate it with `scripts/gen_mcp_tools_doc.py`). Plugin versions before 2.0 documented RPFM 4.5 (155 tools, `set_game_selected`, `open_packfiles`, `decode_packed_file`); that reference is kept as `references/mcp-tools-rpfm-4x.md`. Check which one you have: `session_status` exists only on 5.x. The `rpfm_cli` that ships beside it can still be an older 4.5.x build (`rpfm_cli --version`).

| Job | Use |
| --- | --- |
| Edit/add/delete rows or files, search, validate, save a pack | **RPFM MCP** (`rpfm` server, tools `mcp__plugin_total-war-modding_rpfm__*`) |
| Bulk read of a whole pack or table into files for scripts and audits | `scripts/extract.py` / `scripts/rpfm.py` (wrap `rpfm_cli`, TSV output), see `attila-modding` |
| Edit loose files on disk, then pack them | `rpfm_cli pack add -t <schema>` (TSV becomes a binary table), see [references/cli.md](references/cli.md) |

If the `rpfm` tools are not in the tool list: run `python "<plugin>/scripts/rpfm_server.py" status`, then `/mcp` and reconnect `rpfm`. The plugin's bridge starts `rpfm_server` itself (127.0.0.1:45127, MCP at `/mcp`) and stops it when the last session ends. All clients share **one** session, kept while it has open packs or unfinished jobs (reset after 5 minutes idle with nothing open).

## Session start

1. `session_status`: shows the selected game, whether the schema and dependencies are loaded, and the open packs with their keys. After a pause with nothing open the session is reset.
2. `set_game {"game":"attila"}` loads the schema and the dependencies (vanilla files, Assembly Kit tables, parent packs); with a ready cache it finished in a few seconds (a job; if it reports `running`, `wait_for_job`). `rebuild_dependencies:false` skips the dependencies.
3. If `schema_loaded` is false: `update_schemas`. If `vanilla_loaded` is false: `generate_dependencies_cache` (needed once per game and after game updates; takes minutes; it is a job).
4. Slow tools (`set_game`, `generate_dependencies_cache`, `run_diagnostics`, `run_search`, `optimize_pack`, ...) are **jobs**: they wait up to 45 s and return the state; use `wait_for_job {"job":<id>}`. Other calls made meanwhile wait.

## Core rules

- **`pack` key**: `open_pack` returns the key (`key` field, a UUID or the path); every tool takes it as `pack`. Take it from `session_status`, never from memory. A new pack has no path until `save_pack` with a `path`.
- **Sources**: a file is `{"source": <source>, "path": "<path>"}` where source is `{"pack":"<key>"}`, `"game_files"` (vanilla), `"parent_files"` (packs your pack depends on) or `"assembly_kit"` (tables at `db/<table>/ak_data`). Reading tools take any source; writing tools take only your pack.
- **Paths inside a pack** use forward slashes, lower case: `db/<table>_tables/<file>`, `text/db/<file>.loc`, `script/...`, `campaigns/<campaign>/...`, `terrain/tiles/battle/...`. Tools taking plain path strings treat a path as a file if one exists there, else as a folder.
- **Names**: a mod file named like a vanilla file **replaces** it. To add rows to a vanilla table, create a new file with a unique name (`db/units_tables/zz_mymod_units`), never reuse vanilla's. TDD prefixes keys with `rom_`; keep rows unique by key.
- **Table version**: `create_file` with kind `db` uses the version the game files have; the game ships older versions than the schema's newest for some tables (Attila 1.6: `incidents_tables` 4 while the schema has 5). A wrong version makes the game skip or crash on the table.
- **Do not pull whole tables into the conversation.** `table_rows` with `columns`, `filters` (`equals`, `not_equals`, `contains`, `starts_with`, `ends_with`) and `limit`/`offset` returns small pages (100 rows by default, `total` always returned); `export_tsv` or `extract_files {"as_tsv":true}` writes to disk for Grep/Read. Oversized results are truncated by the toolkit bridge and the full text saved under `~/.claude/total-war-modding/large_results/`.
- Nothing is written to disk until `save_pack`; `close_pack` discards unsaved changes. Attila packs are `PFH4` without compression; keep the pack type `Mod` (`update_pack`). Mod packs only load when the launcher lists them in `used_mods.txt` (`attila-rpfm/references/attila-pack-layout.md`).

## Recipes (verified on Attila, RPFM 5.3.2)

**New pack with a new DB table** (verified end to end: `new_pack` → `create_file` → `edit_table` → `table_rows` → `save_pack`):

```text
new_pack            name="my_mod.pack"                              -> {"key": "...", "pack_type": "Mod", "path": null}
create_file         pack, path="db/names_tables/zz_mod", kind={"type":"db","table_name":"names_tables"}
table_info          file={"source":"game_files","path":"db/names_tables/names"}     # columns, keys, references, row count
edit_table          pack, path="db/names_tables/zz_mod",
                    edits=[{"op":"insert","copy_from":{"file":{"source":"game_files","path":"db/names_tables/names"},"index":0},"values":{"id":"zz_test_name"}}]
save_pack           pack, path="D:/.../data/my_mod.pack"
```

Edits are `insert` (optional `index`, `copy_from` = any row of any table with same-named columns, `values` by column name), `update` (`index`, `values`) and `delete` (`indexes`, as before this edit); they apply in order and **all or nothing**. Values are booleans, numbers or strings, converted to the column type. Row `index` is the position in the table (`table_rows` returns it).

**Start from vanilla rows and change a few** (ship only what you change): `copy_files {"source":"game_files","paths":["db/cai_personalities_tables/cai_personalities"],"pack":<key>}`, `rename_files` the copy to a unique name, then `edit_table` `delete` the rows you do not change. Or skip the copy and `insert` rows with `copy_from` into a new table.

**TSV round trip** (large edits in a spreadsheet or a script): `export_tsv {"file":<FileRef>,"destination":"<short dir>/x.tsv"}`, edit, `import_tsv {"pack","path","tsv_path"}` (keeps the table's GUID). TSV rules: tab-separated UTF-8, row 1 is `#<table>;<version>;<path in pack>` (copy from an export), booleans `true`/`false`, floats with `.`.

**Read vanilla data**: `table_rows` / `find_definition` / `column_values` (distinct values of a column, from packs and dependencies) / `reference_values` (valid values of a reference column with display text) / `list_files {"source":"game_files","path_prefix":"db/incidents_tables"}`; `extract_files {"source":"game_files","paths":[...],"destination":"<short dir>","as_tsv":true}` for files on disk. `unused_numbers` gives free ids for integer key columns.

**Loc files:** `create_file kind {"type":"loc"}` at `text/db/zz_mod.loc`, then `edit_table` (columns `key`, `text`, `tooltip`). `generate_missing_locs` adds empty entries for the localised columns of your tables; `row_locs` / `find_loc` / `loc_source` map rows to loc keys and back. Key formats: `attila-modding/references/packs-and-db.md`.

**Add files from disk** (Lua, XML, images, models, tiles): `add_files_from_disk {"pack","paths":["<file or folder>"],"folder":"campaigns/main_attila"}` or per-entry `pack_paths`. `write_file` replaces text (`contents`: `text`, `decoded` JSON or `raw` base64). `read_file {"file":<FileRef>,"format":"text|decoded|raw"}` reads scripts, XML and structured formats (variant meshes, models).

**References and renames:** `find_usages {"table_name","column","value"}` finds everything referencing a key; `rename_key` changes a key **and** the columns referencing it **and** the loc keys generated from it, in every table of the pack (use it instead of find-and-replace); `referencing_columns`, `find_definition`.

**Search:** `run_search {"pattern","sources":[...],"file_types":[...],"use_regex":true}` (job) then `list_search_matches` / `replace_search_matches`.

**Validate:** `run_diagnostics` (job; `ignored_types` like `OutdatedTable`), then `list_diagnostics {"levels":[...],"path_prefix":...}`. It finds missing references and duplicate keys (verified clean on Attila vs vanilla values; some vanilla-value errors disappear on a rerun). After fixing files pass `paths` to re-check only those. Compare the `InvalidReference` count before and after a change. Its Lua checks and `run_lua_tests` (an offline Lua harness with the game's script libraries) are built for newer Total War APIs; they were **not verified against Attila's Lua**, so use `attila-lua-scripting` for Attila Lua.

**Ship:** `optimize_pack` (options by name from `optimizer_options`: drops files and rows identical to vanilla; do **not** enable compression or encryption for Attila), `save_pack`, copy into the game's `data` folder or `live_export` (scripts and UI files only, to test without saving).

**Schema fixes:** `table_definition`, `table_patches`, `patch_column` (local description/key/reference patches), `missing_definitions` (tables with rows the schema cannot decode), `upgrade_table` (after a game update).

**Startpos (Attila only, experimental):** `startpos_campaigns`, `validate_startpos` (broken references, data that makes the build fail, hang or drop rows), `generate_startpos` (builds the startpos from the pack's `start_pos_*` tables **without the game**), `start_startpos` + `finish_startpos` (the Assembly Kit route with the game), `extract_startpos_tables`, `keep_startpos_campaign`, `compare_startpos_tables`. **Checked 2026-11-22 on TDD: `generate_startpos` produced armies with 0 units and rejects mod victory objectives such as `HOLD_ENTIRETY_OF_N_PROVINCES_INCLUDING`; it also needs the main pack as a pack dependency for reference checks.** For a campaign that equals an existing start, re-key the compiled startpos instead (`attila-esf`, `esf_rekey.py`; `attila-modding/references/new-campaign-and-startpos.md`).

## Pitfalls

- MAX_PATH (260) on Windows: extract and export to a **short** folder (`D:/w`); RPFM silently writes nothing past the limit.
- A running Attila **locks** pack files (`os error 32` on write). `save_pack` **reorders** pack entries; when entry order matters rebuild from a backup with only the changed tables swapped (`attila-pack-audit`, section 5). `rpfm_cli` adds `dependencies_manager_v2.rpfm_reserved` on save (harmless).
- `rpfm_cli` 4.x: `pack extract -f` extracted nothing (use `-F` for folders), `pack set-file-type -f movie` takes the lowercase type; both in `references/cli.md`. Shader files override only from a Movie-type pack.
- Packs opened with `open_pack` stay open in the shared session: save or `close_pack` before running game tests, and never edit a pack in RPFM's GUI and via MCP at the same time.
- A vanilla-named file in the mod pack replaces the vanilla file; delete or rename it if you only meant to add rows.
- If `rpfm_server` was restarted or idled out, the game selection and open packs are gone: repeat the session start.
- A new `effect_bundles_to_effects_junctions` table file once hung the game's data load (cause unknown): test such additions in isolation.
- Do not use `apply_update`, `update_schema_from_assembly_kit`, `set_definition`, `delete_definition`, `import_patches` unless the user asks; they change RPFM's global data or the schema.

## References

- [references/mcp-tools.md](references/mcp-tools.md): the 95 RPFM 5.x tools grouped by purpose with parameter shapes and the published resources (regenerate with `scripts/gen_mcp_tools_doc.py`).
- [references/mcp-tools-rpfm-4x.md](references/mcp-tools-rpfm-4x.md): the legacy 4.5 tool set (155 tools).
- [references/cli.md](references/cli.md): `rpfm_cli` commands for pack list/extract/add/delete/merge/diagnose and the loose-files workflow.
- [references/attila-pack-layout.md](references/attila-pack-layout.md): what goes where in an Attila mod pack, load order, `used_mods.txt`.
