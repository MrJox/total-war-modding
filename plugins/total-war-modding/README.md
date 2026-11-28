# Total War Modding Toolkit: a Claude Code plugin for agentic Total War modding

The go-to Claude plugin for Total War modding. It started as the Total War: Attila / The Dawnless Days (TDD) toolkit and keeps Attila's full skill set, engine notes and audits; the RPFM pack tooling works for every game RPFM supports, and the `total-war-modding` skill explains how to extend the rest to another game.

Skills, an RPFM MCP server (auto-started), a UI layout MCP and audit/analysis scripts for: packs, DB tables and loc, Lua, campaign events, campaign AI, progression, battle tiles and terrain, weather and lighting, crash dumps and live debugging, runtime engine patching (twdll), pack auditing, save games, file formats, the engine type header, Assembly Kit (BOB) automation and UI layouts.

> Previously published as `attila-toolkit` (marketplace `attila-modding`). See "Migrating" below.

## Install

```bash
claude plugin marketplace add MrJox/total-war-modding
claude plugin install total-war-modding@total-war-modding
# try it for one session from a clone:
claude plugin validate ./plugins/total-war-modding            # optional
claude --plugin-dir ./plugins/total-war-modding
```

Requirements: Python 3.9+ on `PATH` as `python` (standard library only for the setup and MCP bridge; `pip install capstone numpy luaparser` for the audit scripts, offered by the setup command), the game, and [RPFM](https://github.com/Frodo45127/rpfm/releases) with `rpfm_server`. The RPFM tool reference in `attila-rpfm` is for the **5.x server** (tested with 5.3.2); the 4.x tool set is kept as a legacy reference. Windows is the tested platform (the debugger-based tools are Windows only).

## Migrating from `attila-toolkit`

```bash
claude plugin uninstall attila-toolkit@attila-modding
claude plugin marketplace remove attila-modding
claude plugin marketplace add MrJox/total-war-modding
claude plugin install total-war-modding@total-war-modding
```

What changes: the plugin and marketplace name, the slash commands (`/total-war-modding:setup`, `/total-war-modding:rpfm-server`), the MCP tool prefix (`mcp__plugin_total-war-modding_rpfm__*`) and the state folder (`~/.claude/total-war-modding/`; a config left in `~/.claude/attila-toolkit/config.json` is still read). Skill names (`attila-*`) are unchanged. Plugin options you set in Claude Code (`/plugin`) must be entered again once.

## Configuration stage

When the plugin is enabled, Claude Code asks for these options (all optional; **blank means auto-detect**):

| Option | Meaning | Auto-detection |
| --- | --- | --- |
| Total War: ATTILA folder | folder with `Attila.exe` and `data` | Steam registry, `libraryfolders.vdf`, appmanifest 325610, RPFM's own `settings.json` |
| RPFM folder | folder with `rpfm_cli` / `rpfm_server` | `PATH`, Downloads, Desktop, Documents, Program Files, drive roots (newest version wins) |
| Work folder | short folder for extracts and reports | `%LOCALAPPDATA%\Temp\attila_work` |
| Mod packs to analyse | `;`-separated pack names the audits treat as your mod | the enabled `tdd_pack*.pack` |
| Start rpfm_server automatically | background server for the MCP | on |

A `SessionStart` hook re-applies the options, re-detects what is blank and tells Claude whether everything is ready. If RPFM or the game is not found, Claude is told to run **`/total-war-modding:setup`**, which shows what was found and from where, asks you for the missing paths, installs optional Python packages if you agree, and tests the RPFM MCP. You can also run it by hand:

```bash
python scripts/configure.py                                  # report
python scripts/configure.py set rpfm_dir="D:\Tools\rpfm"     # override
python scripts/configure.py unset rpfm_dir                   # back to auto-detect
```

Resolution order for every path: environment variable (`ATTILA_DIR`, `RPFM_DIR`, `RPFM_CLI`, `RPFM_SERVER`, `RPFM_SCHEMA`, `ATTILA_ASSEMBLY_KIT`, `ATTILA_WORK`, `ATTILA_TDD_PACKS`) > `~/.claude/total-war-modding/config.json` > auto-detection. The plugin contains no machine-specific path.

## RPFM MCP

`.mcp.json` declares an MCP server `rpfm` (tools appear as `mcp__plugin_total-war-modding_rpfm__*`). It is a small stdio bridge (`scripts/rpfm_bridge.py`) in front of `rpfm_server`'s streamable-HTTP MCP endpoint (`http://127.0.0.1:45127/mcp`, port fixed by RPFM). The bridge

- starts `rpfm_server` from the detected RPFM folder when nothing listens on the port,
- forwards every request, re-creates the MCP session if the server restarted,
- closes its session on exit (RPFM leaks memory from unclosed sessions), and stops the server when the last bridge exits, but only if the toolkit started it.

`/total-war-modding:rpfm-server [status|start|stop]` controls the server by hand. To use a server you run yourself, set autostart off; the bridge then only connects.

## Contents

Start with the `total-war-modding` skill: it routes a symptom or task to the right skill and explains what is Attila-specific.

| Skill | For |
| --- | --- |
| `total-war-modding` | Index: which skill for which job, Attila-specific vs reusable, adapting the toolkit to another Total War game, working rules |
| `attila-rpfm` | Create/edit/inspect packs through the RPFM 5.x MCP or `rpfm_cli`: DB tables, loc, Lua, files, search, diagnostics, startpos, shipping. Tool reference generated from the live server (`gen_mcp_tools_doc.py`) |
| `attila-modding` | Base: paths, pack loading and DB merge rules (first-listed pack wins), engine notes, shared scripts (extract packs to TSV, merged table loader, reference checks, DLL disassembler, minidump reader with `--addrspace`), adding a campaign |
| `attila-lua-scripting` | Campaign/battle Lua: load order, listener and save/load rules, engine facts (UI events, AI armies cannot be steered, never end turn from Lua), static checker (`lua_check.py`) |
| `attila-cdir-events` | Incidents, dilemmas, missions: audit, mission length formula, script-triggered events, diplomatic standing, MP conditions |
| `attila-campaign-ai` | AI personalities, task management, budget, construction, military generator audit, plus verified runtime mechanics (same-province recruit deadlock, assault estimates, zero-upkeep freeze, garrisons, movement scale) |
| `attila-progression-audit` | Skills, followers, army/navy traditions, technologies + AI research paths, agents (`audit_skills.py`, `audit_tech.py`, `audit_agents.py`) |
| `attila-tile-upgrades` | Settlement battle tiles by building level, walls |
| `attila-battle-terrain` | tile_map, LF height map, catchment areas (BCA) and Terry's edge rule, ambush tiles, climates and the weather variation DB, lighting, shader overrides, `dump_cbs.py`, `dxbc_patch.py` |
| `attila-battle-engine` | Deployment direction, AI attacker deployment, wall/tower collapse kill zones, melee break-off, skirmish, general HP, auto-resolve, lighting of dark units |
| `attila-crash-dump` | Find crash causes from `.dmp` files without WinDbg; live capture; known crash and hang signatures; frozen-game and live-tracing methods |
| `attila-twdll` | Runtime engine patching with twdll (custom campaign keys, gift region, mercenary pools, governors, unit-card HP, kill zone, AI recruit fix): workflow, API, verified patch points |
| `attila-pack-audit` | Memory budget, texture/DDS fidelity, "is it used?" methods, patch verification, pack hygiene, asset repair patterns; `pfh.py`, `dxt.py` |
| `attila-esf` | Read and patch save games and `startpos.esf`: factions, armies, regions, AI state; `esf_rekey.py`, `patch_alloc_region.py` |
| `attila-file-formats` | Specs: `.rigid_model_v2`, `.cs2.parsed` (with a byte-exact v13 reader/writer), `.cs2`, `.anim`, `.bone_inv_trans_mats` |
| `attila-bob-cli` | Run BOB.AssemblyKit.exe headless: command line, configuration XML, processors, rules.bob, success/failure detection, `bob_run.py` wrapper |
| `attila-ui-layouts` | Read, edit and render UI layouts through the `wce-ui` MCP |
| `attila-engine-header` | Query the engine's type header (`Attila.h.xz`, 330 000 types) |

Not included on purpose: the full disassembly of the game and the game's executable. The header (`header/Attila.h.xz`) is a type library only.

## Layout

```
.claude-plugin/plugin.json   manifest + userConfig (install-time questions)
.mcp.json                    rpfm MCP server (stdio bridge) and wce-ui MCP server
hooks/hooks.json             SessionStart: sync options, detect, report readiness
commands/                    /total-war-modding:setup, /total-war-modding:rpfm-server
scripts/                     toolkit_config.py (detection), configure.py, rpfm_server.py, rpfm_bridge.py
header/Attila.h.xz           engine type header
skills/                      the skills above (each with its scripts/ and references/)
```

## Other Total War games

RPFM supports Empire to Warhammer III, Pharaoh and Troy: `set_game` with the game key and the `attila-rpfm` workflow applies unchanged. Engine addresses, table names and file versions in the other skills are Attila's; Thrones of Britannia shares Attila's codebase, so Attila findings are a good first guess there. The checklist is in the `total-war-modding` skill ("Adapting the toolkit to another Total War game").

## Limits

- The audit scripts' "tdd" source is the configured mod packs; TDD-specific findings (`tdd-known-issues.md`, tile/wall notes) are snapshots from October-November 2026.
- Engine offsets are for `empire.retail.dll` 1.6.0 (PE timestamp 2026-04-02); re-verify after a patch.
- RPFM's Lua diagnostics and test harness were not verified against Attila's Lua API; RPFM's native `generate_startpos` produced unusable armies on TDD (see `attila-rpfm`).
- Findings carry evidence labels (proven, inferred, tested); several fixes in the skills were built but not yet played in the game, and say so.
