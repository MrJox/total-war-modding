# Engine patch points (32-bit `empire.retail.dll`, build 2026-04-02, 1.6.0)

All values are RVAs unless a row says "file offset". Verified by disassembly; behaviour claims say whether they were also seen live. Look up types with `attila-engine-header`; disassemble with `pedis.py`.

## Campaign key whitelist (content lock)

- `+1005e80` maps a campaign key to a content flag by exact, case-sensitive compares: `main_attila`/`main_attila_map` = 1, `bel_attila(_map)` = 0x20, `cha_attila(_map)` = 0x80, anything else 0. No DB lookup.
- `+1002030(key)` = "content locked": `+1002250(flag)` does `mask & flag` against a hard-coded map `{0x80 charlemagne.pack, 0x20 belisarius.pack, 4 blood.pack}` (static init `+84c20`); flag 0 is always locked, giving the content-locked and purchase dialogs (`+15a3729`...).
- Multiplayer: `+12f7760` (EmpireMultiplayer) refuses "cannot join campaign as it is not owned by the local player"; `+1304e30` (MP quick-game map lists) keeps only flag == 1.
- Patch: file offset `0x10052f1`, `33 C0` (xor eax,eax) to `EB 10` (jump to `mov eax,1`), i.e. unknown key counts as base game. Wildcard signature over the function tail, also matching an already-patched file. Every MP client needs it.
- Other hard-coded `main_attila_map` uses: custom-battle default map `+13c69b8` (null-safe), legacy fallback in the location-list reader `+512390`, dev CAMPAIGN_REPLAY `+cafd0`, minimap png `+15de0ae`.
- **Custom battle campaign dropdown** (`+15b40a0`): rows of `campaign_map_playable_areas` with `is_available_in_custom_battle` (record byte `+0x74`); the lock check uses record `+0x5c` = map name, label at `+0x78`. A mod that ships the same-named table can repoint the "Grand Campaign" row to its own terrain (map name `main_attila_map`) and add a row for its own map name (needs the key patch). The engine's default selection `+13c69b8` picks map name `main_attila_map` regardless of the flag; `world.SetCustomBattleDefaultMap` retargets it. The MP host-campaign list (`+1537693`) = `campaigns` rows with byte `+0x60`, with a hard-coded fallback to main/bel/cha.
- twdll loads only through campaign Lua `require` unless the frontend script loads it, so a disk patch was the only early option until the loader moved into the frontend script.

## Gift region

- Availability function `+c1abb0` (called from `+bfcc1b`) checks both directions: giver not a horde (`+0x25/+0x7b`), receiver a horde (`+0x30/+0x86`), plus a second horde test (`+0x3b/+0x91`).
- Region-list builder `+736b40` has a receiver-list filter at `+736bce` (`je` to `jmp`); callers `+c1ac09`, `+c1ac63`, `+1603e69`. The default patch set is the one tested with Cheat Engine; the reverse and `horde_givers` options are untested.
- Occupation-screen gift builder `+831c10` pushes `"bel_fact_byzantine_expedition"` (imm at `+833b33`) and `"bel_fact_byzantine_empire"` (`+833b70`) to `lookup_faction_by_key`; horde check `jne` at `+833bdb`; execution hands the region to the recipient the builder stored. Retargeting the two string immediates is feasible (single player only); not built.

## Governors and region transfer

- A governor is the general of the settlement's garrison army. Every ownership change runs `pre_change_hands` (`+8477d0`), which deletes the garrison army/navy and calls `CHARACTER::kill_instant` (`+7c79f0`, thiscall, arg death type) with `KILLED_IN_ACTION`. `kill_instant` turns any death into CONVALESCING (8) when `CHARACTER+0x54c` (immortal) is set. The mod's Lua `transfer_region_to_faction` already used this trick.
- twdll: `DIPLOMATIC_ACTION_TRADE_REGIONS::apply_action` (`+c173e0`) sets a depth counter; a `kill_instant` detour toggles the immortal byte only when its return address is inside `pre_change_hands` (size 0x91), then restores the old value. Other addresses: `handle_region_transfer` `+847870` (reasons 5 diplomacy via `on_diplomacy_traded` `+855870`, 0xb Lua payload `+855a60`, 0xc occupation gift), Lua `transfer_region_to_faction` wrapper `+746a80`.

## Mercenary pools

- Faction pool at `FACTION+0xebc` (`FACTION::save` `+6df700`; `faction_mercenary_pool_available_in_location` at `+b8f27b/+b8f303` returns it); province pool at `PROVINCE+0x60` (`PROVINCE::save` `+b695f0`); region to province link `REGION+0x350` (`+4` pointer, then deref). Pool units vector: `+0x10` capacity, `+0x14` size, `+0x18` elements; `MERCENARY_POOL_UNIT` is 0x2c bytes; owner back-pointer at pool `+0x1c`. Allocate units with `+be3e0(count)`, free with `+e98c0`; `MERCENARY_POOL::save` `+bc6ab0`.
- Pools are saved fully; turn start only does `base * mod + replenish`.

## Calendar and season

- For 12- and 24-turn calendars the engine season comes from the **month index** (0-2 spring, 3-5 summer, 6-8 autumn, 9-11 winter; month = week / 4, 48 weeks), but the round/month names (`random_localisation_strings` `round_id_*`) label index 0 "January", so the text runs two months behind the season. A startpos's `start_season` is ignored by the engine. Fix without code: a loc override (`text/db/!<mod>_calendar.loc`) that relabels the strings so index 0 is March; for a winter start rebuild the startpos with `start_week_of_year` 46.

## Battle: unit card, health banner

- Unit card bar value: `BattleLandUnitCardStyle::update_information_changed` (`+1616130`, signature `UPDATE_CARD_INFO_SIG`) sets `info+8 percent_men_left = ui_unit+0xdc m_num_men / ui_unit+0xc0 m_num_men_initial`. Only `update_land_info` (`+1616320`) reads it: bar width, colour state (> 0.7 / > 0.4) and the tooltip `health_bar_Tooltip_610067` plus "%d%%". Card to `BATTLE_UI_UNIT` at `+0xac`; `BATTLE_UI_UNIT+0xc4` = men at battle start, `+0xcc` engines initial, `+0x138` `UNIT*`.
- Game HP helpers (thiscall, out cur, out max): `UNIT::calculate_men_hit_points` `+164210`, `calculate_engine_hit_points` `+163d60`; `BATTLE_UI_UNIT::actual` `+519950`. Entity HP at `+0x710`, full at `+0x70c`.
- Vanilla `BattleHealthBar::OnUpdatePulse` (`+15dd770`, floating banner `ui/battle ui/unit_id`, `bar_health`) already does men + engine HP but the layout sets `use_hit_points=false`. It guards UI reads with `BATTLE_UI::s_ui` (`+28c1a38`) `+0x118` env; skip if `env+0x64428` (multi-thread) and `env+0x640a8 == 1`. Upstream twdll's `EnableSmeHealthBars` hooks both but only for 1-man units and without the thread guard.
- The fork's formula: living men hp/full × living/full size + engine hp; mounts excluded.

## Battle: kill zone, capture towers, break-off, skirmish, general HP

See `attila-battle-engine` for the behaviour; addresses:

| What | RVA / notes |
| --- | --- |
| `kill_all_entities_within_killzone` | `+683170`, single caller `+697d2a` in `BUILDING_PIECE::set_destruction_level` (`+697ae0`, called from `take_hit` `+69c870`). Wall-radius compare operand: signature at `+6833cc`, operand `+0x15`, float `10.0` shared in `.rdata` `+1b04060` (compare `+6833de`). Ground radius 16.5 in a single-use float at `+1b530c0` (compare `+683477`); 90 % chance float `+1b1e534`; kill = `ENTITY_COMPOSITE` ctor `+332570` + `kill` `+36d820` (call `+68354c`). Outline index load at `+6831d3` (7 bytes) |
| ToB version of the same | ToB `+681e70`: wall radius 10.0 → 7.0 and the outline index uses `destruction_level_index - 1` (clamped ≥ 0). twdll patches the compare operand to its own 7.0f and redirects the index load to a code cave `movzx ecx,[ebx+0x159]; sub ecx,1; adc ecx,0; jmp back` |
| capture → tower collapse | `CAPTURE_LOCATION_BASE::notify_linked_buildings_owner_changed` `+184be0` (flag `+0x3e`, tower category `0x13` = `BBCT_FORT_TOWER`, `set_max_destruction_level` `+698020`); ToB has the same function byte-identical at `+18e850` |
| break-off penalty | `UNIT_ENEMY_MELEE_NEIGHBOURS::attempt_melee_breakoff` `+160f80` (`mov [ecx+8], 0x96`, immediate at `+7`); `determine_attack_mode` `+170210` |
| skirmish | `UNIT_INTERRUPT::can_skirmish` `+165740`; `je` at `+165767` returns false when behaviour 7 is off |
| general bonus HP | `GENERAL::GENERAL` `add eax, 0x32` at `+333b5b` (imm8), signature `8B 40 40 83 C0 ? 01 87 10 07 00 00 01 87 0C 07 00 00` (unique) |

## AI recruit location (campaign)

See `attila-campaign-ai` (`references/ai-internals.md`) for the mechanism. The hook: the call at `+c0d81b` (signature `AI_RECRUIT_REGION_PICK_SIG`, unique at `+c0d80b`, call at sig `+0x10`) is redirected to a stub: if the army's CAI region (`[mobile+0x10]`) is owned by its faction (region `+4` to owner link `+4`) and is in the chosen faction-province's region vector (`TW_CaiFactionProvince +0xa0`, all province regions), return it; otherwise keep the province capital.

## Shaders / render state (read-only facts)

- Shader manager = `*(*(dll + 0x2a21d18) + 0x71558)` (fn `+178c460`); named cbuffer object `+0x28` → name; named variable object `+0x08` → name, `+0x0c` → owning cbuffer, `+0x14` → the variable's slot in the cbuffer's CPU copy. See `attila-battle-terrain` (`dump_cbs.py`).
- ToB's leaf/billboard values come through generic shader-variable plumbing (shader objects at `mgr+0xb6310/+0xbb400`, vtable `+0x11d94cb4`); not traced.
