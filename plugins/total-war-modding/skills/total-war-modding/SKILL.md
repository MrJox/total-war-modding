---
name: total-war-modding
description: Index and entry point of the Total War modding toolkit - which skill to use for which symptom or task (packs and DB tables, Lua, campaign events, campaign AI, progression, battle tiles and terrain, weather, crashes and hangs, runtime engine patches, pack audits, save games, file formats, UI layouts, Assembly Kit automation), what is Attila-specific versus reusable for any Total War game, and how to adapt the toolkit to another game (Rome II, Thrones of Britannia, Warhammer, ...). Use first when starting any Total War modding task, when unsure which skill applies, or when asked to support a game other than Attila.
---

# Total War modding toolkit: where to start

This plugin began as the Total War: Attila / The Dawnless Days (TDD) toolkit and is the go-to set of skills, scripts and an RPFM MCP for agentic Total War modding. Everything verified so far was verified on **Attila 1.6** (`empire.retail.dll`, 32-bit, build 2026-04-02), so engine addresses, table names and file versions are Attila's. The method (how to find things out) carries to every Total War game.

Setup: `/total-war-modding:setup`, then `python "<attila-modding skill>/scripts/attila_env.py"` prints every resolved path.

## Pick a skill by symptom or task

| You want to... | Skill |
| --- | --- |
| Know where things are, how packs load and merge, run the shared scripts | `attila-modding` (base) |
| Edit, add, diff, validate a pack; DB tables, loc, TSV | `attila-rpfm` (RPFM MCP, works for any game) |
| Write or review campaign/battle Lua; engine rules that decide how bad a Lua mistake is | `attila-lua-scripting` |
| Incidents, dilemmas, missions that never fire, mis-fire or crash | `attila-cdir-events` |
| AI factions passive, not recruiting, not assaulting; AI personalities, budgets, TMS | `attila-campaign-ai` |
| Skills, followers, traditions, technologies, agents | `attila-progression-audit` |
| Settlement battle maps, walls, tile upgrades | `attila-tile-upgrades` |
| Tile map, height maps, catchment areas, weather and lighting, shaders | `attila-battle-terrain` |
| How a battle behaves (deployment, walls, towers, melee, auto-resolve, lighting) | `attila-battle-engine` |
| A crash, a freeze, or a dump (`.dmp`); tracing the running game | `attila-crash-dump` |
| Change an engine rule that data and Lua cannot (DLL patch in memory) | `attila-twdll` |
| Memory use, unused assets, patch verification, broken models | `attila-pack-audit` |
| Read or patch a save game or `startpos.esf` | `attila-esf` |
| Binary formats: RMV2 models, `.cs2.parsed` buildings, animations | `attila-file-formats` |
| Look up an engine type (struct, enum) | `attila-engine-header` |
| Compile buildings/units/tiles with the Assembly Kit from a script | `attila-bob-cli` |
| UI panels (layouts, components, render) | `attila-ui-layouts` |
| Add a campaign or a campaign key | `attila-modding/references/new-campaign-and-startpos.md` |

Quick routing for common reports:

- "Crashes when a battle loads, no crash report" → `attila-crash-dump` section 0 (stray movie-type pack in `data\`), then the known-signatures table.
- "Crash on loading a save after a patch" → a removed unit/building key: `attila-crash-dump` (`+ef750`), `attila-pack-audit` (patch verification).
- "End turn never finishes" → `attila-crash-dump/references/known-signatures.md` ("Hangs"), then `attila-campaign-ai` section 3 (zero upkeep).
- "Out of memory on AMD / loading screen after a battle" → `minidump.py --addrspace`, `attila-pack-audit` section 1.
- "Walls missing or wrong height" → `attila-tile-upgrades` and `attila-battle-terrain/references/tiles-bca-and-ambush.md`.
- "Pink or odd battle lighting" → `attila-battle-terrain/references/weather-climates-and-shaders.md`.
- "A faction's armies sit still for dozens of turns" → `attila-campaign-ai/references/ai-internals.md` section 1.

## What is Attila-specific, what is reusable

| Reusable for any Total War game | Attila-specific (re-derive for another game) |
| --- | --- |
| The RPFM MCP bridge, server autostart, setup and config (`scripts/`) and the `attila-rpfm` workflow (change the game key) | Table names and columns, key prefixes (`rom_` in TDD, `att_` vanilla), event/option keys |
| Pack format knowledge (PFH4/PFH5, pack types, first-listed order, Movie packs), DB merge rules, loc key formats | `empire.retail.dll` RVAs, struct offsets, signatures (`attila-twdll`, engine notes, crash signatures) |
| Method skills: crash-dump reading, address-space check, live tracing with a debugger, save-game ESF reading, patch verification, asset audits, evidence labelling | RMV2 v6 and `.cs2.parsed` v11/13 layouts (other games use other versions) |
| `attila-engine-header` approach (an IDA-exported header searched by name) | The shipped `Attila.h.xz` (build-specific) |
| `attila-ui-layouts`, `attila-esf` (CAAB ESF is, as far as checked, the save format of the Warscape-engine games), BOB patterns (Assembly Kit differs per game) | Campaign, AI and CDIR audits (table sets of the Attila campaign) |

## Adapting the toolkit to another Total War game

1. **RPFM:** `set_game` accepts `attila`, `rome_2`, `thrones_of_britannia`, `warhammer`, `warhammer_2`, `warhammer_3`, `three_kingdoms`, `troy`, `pharaoh`, `pharaoh_dynasties`, `shogun_2`, `shogun_2_complete_edition`, `napoleon`, `empire`, `arena`. Open a pack, `generate_dependencies_cache` once, and the whole `attila-rpfm` workflow applies. The schema file is `schema_<code>.ron` in RPFM's config (`schema_att.ron` for Attila).
2. **Paths:** `toolkit_config.py` auto-detects Attila (Steam app 325610, folder name "Total War Attila"); another game's folder can be forced with `ATTILA_DIR` (the name is historical: it is the game folder the scripts read) or `configure.py set attila_dir=<folder>`. Extend `ATTILA_APP_ID`/`ATTILA_FOLDER` in `scripts/toolkit_config.py` when adding detection for a second game.
3. **Engine work:** the method transfers, the addresses do not. Thrones of Britannia shares the Attila codebase (many functions are byte-identical, e.g. the capture-notify function), so an Attila finding is a good first guess there; confirm by signature. Run `pedis.py` against the other game's DLL, match strings and call structure, and write down RVAs with the DLL's PE timestamp (`attila-crash-dump` shows how to check a dump's DLL against the local one).
4. **Data audits:** copy a skill and replace the table names; the audit scripts read tables through `dbtables.py` and the RPFM schema, so a new game mainly needs its table list and key conventions. Verify every rule against vanilla rows before calling a value wrong (`attila-campaign-ai`: "Judging values").
5. **Add the game's findings as new skills or references** rather than editing the Attila ones, and mark each claim proven, inferred, or tested in the game.

## Working rules that have saved the most time

- **Evidence labels.** Say whether a finding is proven by disassembly/live trace, inferred, or tested in the game, and keep "not proven" visible. Several early theories (colonel armies, "later pack wins", a broken location struct) were wrong until a live trace or an in-game test showed otherwise.
- **Re-extract before quoting.** Packs change within hours; re-run `extract.py` and quote line numbers from the current extract.
- **Scope.** Check only the pack, table or asset the user named; mention other possibly affected packs in one line and offer to check.
- **Prove before building.** Prototype an engine or AI fix with a debugger override or an A/B run before writing the permanent patch.
- **Do not take focus from the user's game.** Test and screenshot automation should not steal the foreground window; end scripted editor runs cleanly.
- **Never ship a changed `empire.retail.dll`;** use in-memory patches (`attila-twdll`).

## Contributing skill changes back

When you create a new skill or update an existing one, send it to the shared repository as a pull request, **batched**: accumulate changes in `~/.claude/total-war-modding/pending-skill-changes.md`, open one PR per finished unit of work (several skills may share it), let minor wording fixes ride along with the next batch, and ask the user before opening it. Full rules, preparation steps and the quality bar (evidence labels, no private data, no game files): `AGENTS.md` in the plugin root.
