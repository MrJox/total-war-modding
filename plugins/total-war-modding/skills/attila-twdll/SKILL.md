---
name: attila-twdll
description: Change Total War Attila engine behaviour at run time from a mod, without replacing empire.retail.dll, using twdll (a Lua-loadable DLL that signature-scans the game and hooks or patches it in memory; the MrJox fork branch tdd-runtime). Covers what the fork already provides (custom campaign keys, gift region, custom-battle default map, mercenary pools, governor protection, unit-card hit points, ToB tower-collapse kill zone, AI recruit-in-army-region), how to prototype an engine fix with a debugger first, how to write and test a new hook, the loader pattern, build and release steps and the verified engine patch points. Use when a bug or feature cannot be done with data or Lua (hard-coded engine rules), when the user asks for a DLL patch, a memory patch or a twdll option, or when an engine behaviour must be changed for players without them swapping the game DLL.
---

# Runtime engine patching with twdll

Shared setup and disassembly tools: `attila-modding` (`pedis.py`), `attila-engine-header`, `attila-crash-dump` (`references/hangs-and-live-tracing.md` for the debugger techniques). The verified patch points and addresses are in `references/engine-patch-points.md`. **Everything here is for the 32-bit `empire.retail.dll` build 2026-04-02 (1.6.0)**; signatures survive small builds, RVAs do not.

## What twdll is

twdll is an open-source library (upstream: Bukowa/twdll, GPL) that a campaign or battle Lua script loads with `package.loadlib`. On load it scans the game's memory for byte signatures, then exposes Lua functions (`twdll.world.*`, `twdll.battle.*`) that install hooks or byte patches. The Dawnless Days ships the fork **MrJox/twdll**, branch `tdd-runtime`, with a loader script (`tdd_twdll_loader.lua`, `TDD_ENGINE` option table) that turns each fix on at the right moment. Credit and licence: the loader header and `text/credits.xml` ("External Tools") carry the upstream credit and the GPL/source note; keep them when you ship it.

Fork changes that matter for anyone extending it:

- Hooks are **reference-counted per Lua state**; the last state to close rolls them back (the upstream rule "undo everything on teardown" is kept). The module pins itself so the DLL stays mapped.
- An owner guard, `Local\twdll.owner.<pid>`, stops a second twdll copy from hooking the same process.
- `TWDLL_NAMESPACE` renames the Lua globals, the registry key and the log, so two mods can each ship their own copy (mapped centrally by a local `l_register` override, so the registration lines match upstream).
- Core functions: `GetApiVersion`, `GetNamespace`, `GetModulePath`, `CleanupOldFiles`. The API is resolved once per process; memchr-based scanners made the first load ~0.3 s with identical addresses for all signatures.
- Overhead measured outside the game: ~0.25 s the first time (DLL extraction), ~0.3 s signature scan at every game start, < 1 ms per campaign load (+~40 ms if hooks must be reinstalled). Shipping it grew pack 1 by 2.6 MB.

## What the fork provides (API version in brackets)

| Function | What it does | API |
| --- | --- | --- |
| `world.AllowCustomCampaignKeys()` | the engine locks any campaign key other than `main_attila(_map)`, `bel_attila(_map)`, `cha_attila(_map)` ("content locked", multiplayer refusal). One byte patch makes unknown keys count as base-game content. Applied at the **main menu**, not rolled back. Replaces the disk patch of the DLL | 3 |
| `world.AllowGiftRegion`, `GetGiftRegionState` | allow gifting a region to a non-horde / between the usual restricted pairs | 4 |
| `world.SetCustomBattleDefaultMap(name)` | repoints the hard-coded default custom-battle map (`main_attila_map`) so the custom-battle screen and minimap start on your campaign's map; not rolled back (the frontend Lua state closes right after the main-menu script, and the patched push is in the map loader that runs later) | 5 |
| `world.GetMercenaryPool` / `Add` / `Remove` / `SetMercenaryUnitCap` / `SetMercenaryUnitReplenishment` | read and edit the mercenary pools of regions and factions | 6 |
| `world.ProtectGovernorsOnRegionTrade` | governors survive a region trade (diplomacy trade-regions) | 7 |
| `battle.EnableUnitCardHitPoints` | the unit card's bar shows unit hit points while the number stays men | 8 |
| `battle.EnableToBCollapseKillZone([enabled])` | the Thrones of Britannia kill-zone behaviour when a tower or wall collapses (fewer men killed) | 9 |
| `world.EnableAiRecruitInArmyRegion([enabled=true])` | AI armies recruit where they stand when they are in the target province (fixes the stuck-recruit-order deadlock) | 10 |

Reverted on purpose: `battle.SetMeleeBreakoffDuration` (commit 74926cc, reverted in c3398b7). A 3 s break-off window made cavalry disengagement much worse in the game; the long window is what lets riders leave melee (`attila-battle-engine`).

## Loader and delivery

- The loader is Lua that the campaign (and a copy of vanilla `lua_scripts/battle_scripted.lua` for battles) requires; it calls `package.loadlib` on the extracted DLL and sets each option from the mod's `TDD_ENGINE` table. Campaign-only fixes are enabled in the campaign state, battle fixes in the battle state. The frontend state's log shows the main-menu calls (custom campaign key, custom-battle map) being applied and restored; whether `package.loadlib` works in the **battle** Lua state (needed for the unit-card and kill-zone options) was still open when this was written.
- Players get it inside the mod's normal pack. A variant pack with the loader and DLL swapped in (and the old slot-binaries file removed) lets players choose between loader versions.
- A frontend pack check that matches pack names exactly will report a renamed pack as missing; keep the check in step with the packs you ship.

## Add a fix: the workflow that worked

1. **Say the behaviour in engine terms.** Find the object and function with the header (`header.py struct NAME`), string xrefs (`pedis.py str <text>`, `callers`, `fn`) and, for hard cases, a decompiler (Ghidra headless on the DLL; a symbolised decompile of another build, if you have one, gives names but different addresses).
2. **Prototype with a debugger before writing any hook** (`attila-crash-dump`, `references/hangs-and-live-tracing.md`). Put a breakpoint at the call site and override the register or memory you want to change. If the game then behaves, you have the proof and the exact patch point. (The AI recruit fix: forcing the recruit region register at `+c13245`/`+c0d81b` unstuck the army the same turn, and the permanent hook is the same call redirected to a stub.)
3. **Write a unique wildcard signature** around the patch point (check it matches exactly once in the DLL and also matches an already-patched copy, as `AllowCustomCampaignKeys` does).
4. **Prefer a stub on one call over code inlined in a hot path.** Examples: redirect a call at `sig+0x10` to a stub that returns the old result unless a condition holds; patch one `imm8`; redirect an operand to a float stored in the DLL; jump to a small code cave for a 7-byte instruction.
5. **Roll back on the last state close** unless the patched code runs after the Lua state is gone (frontend patches); document every exception.
6. **Keep types local.** Put struct layouts in a header of the fork (`tw_types.h`: `TW_CaiRegionOwnerLink`, `TW_CaiResourceMobile`, `TW_CaiFactionProvince`, ...), taken from the engine header and verified on live objects.
7. **Add the Lua function, bump the API version, add a loader option** (off by default for anything untested), update the docs and the release manifest.
8. **Test A/B.** For AI logic run the same save with the fix ON and OFF over the same turns and compare (unit counts, forces, captured regions); the AI recruit fix was proven that way over 20 turns (Mordor 14→22 forces / 135→281 units ON, flat 14/144 OFF; other factions' multi-turn stalls disappeared too). A test DLL can be loaded with `package.loadlib` in a test mode, but `LoadGame` fails there because no campaign model is set.

## Build and release (Windows)

- Visual Studio 2022 MSVC 14.44 with NMake; the fork has a build script. **Commit first**: the build's version string comes from `HEAD`.
- A release is built with `--record` so `releases.json` lists the commit; a minimum API (`MIN_API`) in the blob builder rejects an older DLL; the test loader stub is moved to the new API and its checks (85 at API 10) must pass.
- Gotchas: `rpfm_cli` 4.3.14 `pack extract -f` extracts nothing (use `-F`); Python heredocs mangle `\n` and `\t` in C and README text, so edit those files with an editor tool.
- Test status: the first three fork commits (loader, ref-counted hooks, namespace; head 5168426) passed the author's in-game test; the campaign-key patch is the in-memory form of a disk patch that was confirmed in the game. Later options (gift region, custom-battle map, mercenary pools, governors, unit-card HP, ToB kill zone) were built and unit-checked; treat each as untested in the game until its note says otherwise. The AI recruit fix was proven by debugger override and by a 20-turn A/B run, not yet by a normal play session.

## Choosing between twdll, Lua and data

- If the rule is a data table value or a script-visible call, use data/Lua. If it is a hard-coded constant or branch (campaign-key whitelist, kill radius, recruit location choice, gift-region horde check), patch it with twdll.
- Anything that changes **multiplayer** simulation must be identical on all clients; a campaign-key patch needs every player to run it.
- Do not ship a changed `empire.retail.dll`; the in-memory patch survives Steam file verification and a game update only breaks the signature (detectable), not the install.
