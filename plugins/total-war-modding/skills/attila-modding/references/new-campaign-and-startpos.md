# Adding a campaign: key whitelist, startpos, front end, custom battle

What it takes to ship a second campaign (for example a prologue) or a custom campaign key with Attila. Findings from the Dawnless Days "War of the Ring" prologue feasibility work (2026-11-22; the prologue pack was built but not played in game when this was written) and the campaign-key work. RVAs: 32-bit `empire.retail.dll` 2026-04-02, see `attila-twdll/references/engine-patch-points.md`.

## 1. The campaign key whitelist

- The engine treats only `main_attila(_map)`, `bel_attila(_map)` and `cha_attila(_map)` as owned content. **Any other campaign key is "content locked"**: purchase dialogs in single player, a refusal in multiplayer ("cannot join campaign as it is not owned by the local player"), and the MP quick-game map list keeps only the base-game flag. There is no DB lookup, so **no data-only fix exists** beyond naming the key one of those. A mod's *map* name can stay custom (TDD: campaign `main_attila_map`, map `rom_third_age_map`).
- Fix without shipping a DLL: the in-memory patch `world.AllowCustomCampaignKeys()` (`attila-twdll`), applied at the main menu. The disk patch (2 bytes at file offset `0x10052f1`) was the earlier route. In multiplayer **every client** needs the patch.
- A new key therefore needs the patch loaded at the main menu; twdll loaded only from campaign Lua until the frontend script was made to load it.

## 2. Startpos

- The game reads the compiled `campaigns/<key>/startpos.esf`. The `start_pos_*` DB tables are Assembly Kit inputs and **are not what is loaded**; check starting armies and factions on the compiled file (`attila-esf`, `esf_read.py`).
- **RPFM's `generate_startpos` (experimental) is not usable for a full campaign:** its output had armies with 0 units, it rejects mod victory objectives (`HOLD_ENTIRETY_OF_N_PROVINCES_INCLUDING`) and needs the main pack as a dependency for reference checks. A game-run build (the Assembly Kit pipeline) needs the game started by hand.
- **Re-key instead:** when the new campaign starts from an existing start, copy the compiled startpos and change only the campaign key (`attila-esf/scripts/esf_rekey.py`). Also re-key the **single-key DB rows** that name the campaign: `agent_actions` (6), `campaign_map_roads` (3), `character_skill_node_sets` (94), and `character_skill_nodes` (591; blank campaign but they reference the sets).
- Province membership, region lists and the CAI world come from the startpos and are stored in saves; changing the startpos does not change a running save.
- The season of a campaign start is not taken from `start_season`; see the calendar note in `attila-twdll/references/engine-patch-points.md`.

## 3. Front end and prologue

- The prologue button is greyed by a mod's `frontend_scripted.lua` line that disables it. A pack can re-enable it by overriding the vanilla `lua_scripts/frontend_prologue.lua` (listeners then run after the mod's) and replacing the vanilla `prologue_chapters` file under the same name.
- Prologue design facts: Control = recruit cost, tax, growth and drift but no replenishment effect; vanilla already has technology module bonuses and TDD's modules each have their own root focus; advisor voice-over attachment was not found (`audio_clip` is "n" everywhere); random events can be left out; a **movement restriction** has no script workaround (AI armies and characters cannot be steered from Lua, `attila-lua-scripting`), so it is a design pass in the data.
- Deliver a separate pack with only new rows (no merged copies of the main tables) and list it in the launcher.

## 4. Custom battle and multiplayer lists

- The custom-battle campaign dropdown comes from `campaign_map_playable_areas` rows with `is_available_in_custom_battle` (record byte `+0x74`); the lock check uses the row's map name and the label is at `+0x78`. A mod can ship the same-named table that repoints the "Grand Campaign" row at its own terrain (map name `main_attila_map`) and adds a row for its own map name (needs the key patch). The engine's default selection picks the map name `main_attila_map` regardless of the flag; `world.SetCustomBattleDefaultMap` retargets that.
- The multiplayer host-campaign list = `campaigns` rows with byte `+0x60` (probably "available for MP"), with a hard-coded fallback to main/bel/cha.
- Other hard-coded `main_attila_map` strings (custom-battle default, legacy location-list fallback, dev replay, minimap png) are in `attila-twdll/references/engine-patch-points.md`.
