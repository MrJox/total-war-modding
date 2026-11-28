---
name: attila-pack-audit
description: Audit and shrink Total War Attila mod packs safely. Covers where memory goes (address space, textures, buildings, vegetation), how to check texture and DDS changes for fidelity, how to decide whether a building, model, texture or shader is actually used, how to verify a patch pack against its base packs before shipping, pack hygiene (load order, first-listed wins, Movie packs, RPFM reordering, case-duplicate files, locked packs) and the repair patterns for broken assets (T-pose agents, floating helmets, empty collision meshes, swapped colour channels). Includes a PFH pack index reader and a DDS decoder. Use when asked what is using memory, whether something can be removed or downscaled, whether a patch is safe to ship, why a model T-poses or floats, or why an override pack does not apply.
---

# Pack audits: memory, unused assets, patch verification, asset repair

Shared setup: `attila-modding`. Pack editing: `attila-rpfm`. Crashes caused by memory or bad assets: `attila-crash-dump`. Formats: `attila-file-formats`. Scripts (`scripts/`, stdlib + numpy for the decoder): `pfh.py` (`index(pack)` -> `(name, size, offset)` for PFH4/PFH5 packs without extracting; `dds_info(file, offset)`), `dxt.py` (`decode(bytes, level)` -> HxWx4 uint8 for DXT1/3/5 and uncompressed 32/24/8-bit, `header`, `levels`).

**Scope rule that costs the least time:** check only the pack, table or asset the user named. If other packs may be affected, say so in one line and offer to check; do not scan them unasked.

## 1. Where Attila's memory goes

Attila is a 32-bit process (4 GB when large-address-aware). Measurements from player dumps (TDD 1.1.x):

- At the crash the **GPU driver's write-combined memory** was 1.3-1.7 GB on AMD (NVIDIA maps far less) and the game heap 1.7-2.0 GB: under 100 MB free. Write-combine content, classified in 64 KB pages: ~860 MB compressed-texture-like, ~170 MB half-float (vertex buffers/render targets), ~70 MB RGBA8 (UI PNGs). Matching 16-byte samples against every `.dds` identified ~400 MB as unit textures (250-275 MB the mod's, 80-110 MB vanilla `man` textures reused by the mod's units) from many factions **at once**. Private memory matches no raw file data (runtime-built data, driver shader binaries, audio banks ~86 MB, music ~23 MB). Tools that replace the game heap (`dinput8.dll`) and ReShade make it worse but are not the cause.
- Textures: the mod's unit/character textures were 13,295 files / 9.2 GB, mostly 1024 px (6,471) and 2048 px (742), against vanilla 4,866 / 1.5 GB, mostly 512 px: **~4x memory per texture**. By map type (mod): normal 3.6 GB, diffuse 2.3, specular 1.3, gloss 1.0, mask 0.7. A 20-unit army: vanilla median 90 MB, mod 353 MB (mercenaries 1 GB). Settlement tile buildings 250 vs 315 MB; ground, grass and terrain textures equal; trees +315 MB (446 vanilla tree textures 1024 → 2048).
- **Parity targets** that fit: unit maps ≤ 512 px (army ~122 MB) and building maps ≤ 2048 px (tile ~217 MB), done by **stripping the top mip** (no re-encode). Deduplication saves only ~3 %.
- Player-side levers: texture quality (drops the top mip, 1/4 memory), unlimited video memory off, unit size. NVIDIA's "reduced quality" is the TextureManager budget check at `+17397c0` (`force_total_video_memory` or adapter memory, floor `0x80000`, minus allocated; steps of 0.8 via `+1739c00`).
- Confirm an out-of-memory crash with `minidump.py <dump> --addrspace` before touching any asset.

## 2. Checking texture and DDS work

- **Mip strip beats re-encode** (no loss). A re-encode that adds a sharpening filter is not wrong but is not parity either.
- Always check: aspect ratio unchanged; power-of-two scale (NPOT atlases are **normal** in vanilla: `barbarian_atlas` 1024x4048, `egyptian_atlas_a` 1024x2560, keep their sizes); format kept (DXT1 → DXT5 only when 1-bit alpha needs it, DXT5 → DXT1 loses soft alpha); full mip chain present (an NPOT atlas that lost all mips after downscaling is an error); header + mip sizes == file size; no R/B swap (a 1.1.0 file stored as uncompressed RGBA but read as BGRA showed up this way; the fix was done in DXT blocks).
- **Fidelity method:** compare the new top level with the old **top level box-downscaled**, on opaque pixels only. The old file's own mips are sometimes bad, and the RGB under DXT1 punch-through alpha is black. Normal maps keep X in alpha, so alpha "coverage" is meaningless for them. A decoded-compare median around 14 dB means **repainted**, not downscaled; ≥ 35 dB means a re-save.
- Vertex/UV facts for trees and grass (corrections to older specs): see `attila-file-formats` (RMV2 tree vertex 60 bytes, grass 28, billboard 12).

## 3. Is it used? Methods that give the right answer

Build the reference set from the **game's own loading rules**, not from file names:

| Asset | Used if |
| --- | --- |
| Unit model | a unit's variant mesh definition (VMD) names it; unit → VMD → RMV2 → DDS. In a mod every VMD in the main pack is a root; VMDs of the model pack count only if reached transitively. VMD decal attributes omit the extension (resolve to `.texture_array` / `.dds`) |
| Building | the key appears in a tile's `building_list` (**u16 length + name, no terminator**; a regex token scan glues the next byte on; substring grep also gives false hits), a tile file, a prefab, a battle map, the campaign, UI or the siege DB |
| Vegetation | a tile's `*.tree_list(.bin)` names the model; ground groups are named in `tile_database.bin` (length-prefixed ascii); environments in `warscape_asset_variation_db.xml` |
| Shader | the engine requests it by name (a shader name no part of the DLL requests is dead) |

VMD-only references **miss** animation `.meta` props (bendy bows, flags), ship damage pieces and assets reached through vanilla DB rows: list these as "kept". Before removing anything:

1. Check the pack the **owner names** (a release pack, not the one currently in `used_mods.txt`).
2. Never remove a building folder that vanilla's `battlefield_buildings` / `models_building` names unless vanilla still ships both its `.rigid_model_v2` and `.cs2.parsed` (vanilla's DB lists many buildings with missing or partial files that a mod supplies). A `.cs2.parsed` holds no paths, only UTF-16 piece/destruct names: verify that an RMV2 exists for every `pieceNN_destructNN` it lists.
3. Keep the map-making block set (`30_30_10_45` ... `60_60_30`) and `bridge_wood_20m(_end)`.
4. Ask whether future, unplaced assets of the mod's own should be kept; imported copies from other games (Rome II, Thrones of Britannia) at vanilla paths and unused vanilla overrides are the removal candidates. Byte-origin checks need the other games installed (an uninstalled game ends them).
5. Remove in **stages**, with a backup before each, and finish with a check script (the TDD one ran 8 checks: kept bytes identical, entry order, no dangling DB rows and similar). Removing files can leave **dangling DB rows** (229 rows in 14 tables); clean them with the table swap below, and re-run RPFM diagnostics afterwards (`InvalidReference` count before vs after).
6. Typos that point at a nonexistent path ("used model, missing texture") are bugs to report, not removal candidates: list used VMDs with missing paths and look for the likely intended file (53 of 114 had one); 65 placeholder `test_*.dds` showed up the same way.

Unused-asset classes found in a mod pack: A = unused since the first release (5,366 files / 1.6 GB in one models pack), B = added later, maybe work in progress, C = cinematic (`_cine`) assets, "C_misplaced" = used models pointing at a path where the file sits in another folder (a bug). Vegetation: the mod's tree and grass textures under vanilla paths are repainted; a "revert to vanilla" list = byte-identical (272) + re-saved (30) + identical non-texture files (35). Ground groups absent from `tile_database.bin` (moorland, urban) and shadowed rome_atlantic ground textures are dead weight; detail-map names the engine never opens are too (it opens only `medium_detail_map_{normal,colour,snow_*,%s_*}` and `near_detail_map_*`).

## 4. Verify a patch pack before it ships over base packs

A patch is a pack listed **before** the base packs that overrides some of their files. Method used before TDD's patches:

1. List the patch and the base packs (`pfh.index`, or RPFM `list`); byte-compare every override against its base (md5).
2. For each overridden DB table do a **row-set diff ignoring surrogate ids**; for Lua, diff the files.
3. Run `refcheck.py`, `audit_cdir.py` and `lua_check.py` before and after, with two work trees (`ATTILA_WORK=wA` and `wB`).
4. Index every pack's file list (lowercase, `\` → `/`) and check **VMD attribute paths** and building/model texture references against it. Dangling VMD references and a re-introduced fixed bug (a script fix that the patch's file reverted) were found this way.
5. **A patch must never drop a key a save can contain**: removing a `main_units` row crashes every save with that unit in an army (`attila-crash-dump`, known signatures). Remove recruitment permissions instead.
6. A patch that overrides a table under the **same file name as the base pack** replaces the whole file; check what the base file held that the patch lacks.
7. Re-check on each new build of the patch; fixes regress (one Lua fix and one tooltip loc mismatch survived three patches unchanged).

## 5. Pack hygiene gotchas

- **First-listed wins** for same-named files across mod packs in the TDD setup (patch pack first in the list; a `!` name prefix sorts a pack first; a joiner fix pack "listed first" worked). The older toolkit note "later wins" was wrong for this mod and was repeated to the author by mistake. Verify with a one-file test before relying on either rule. Movie-type packs are different: they load unlisted. Shader files load only from a Movie pack.
- The launcher rewrites `used_mods.txt` at every game start from its own list; tick and order test packs in the launcher.
- A running Attila **locks** its packs (`os error 32` on write). RPFM `save` **reorders** pack entries; when entry order matters rebuild from the backup with only the tables swapped (TSV → `rpfm_cli` binary → replace that entry). `rpfm_cli` adds `dependencies_manager_v2.rpfm_reserved` on save (harmless). `pack extract -f` extracts nothing in 4.3.14: use `-F`.
- Case-duplicate files (`x.variantmeshdefinition` vs `x.VariantMeshDefinition`) in one pack: the load order flips between saves, so it is ambiguous which loads; resolve with the owner (4 of 16 pairs differed in content).
- Keep backups outside `data\` (a stray movie-type pack in `data\` loads unlisted, `attila-crash-dump` section 0); `data\archive\` is a safe parking place.

## 6. Repair patterns for broken assets

| Symptom | Cause found | Fix |
| --- | --- | --- |
| Campaign agent (dignitary, champion) stands in a T-pose | Their VMDs used battle-skeleton (`rome_man`) full-body skins; campaign agent animations are authored on `rome_man_game`, and every working agent is `rome_man_game`-dominated. Some champion ranks also referenced a nonexistent head | v1: point the VMDs at `rome_man_game` bodies (confirmed). v2: cut-down bodies lost legs, so patch the RMV2 **skeleton name** (128 bytes at file offset `0x0C`) of meshes that weight only bones 0-49: `rome_man_game` = bones 0-49 of `rome_man` with identical names and indices, so such battle meshes become campaign-valid |
| A helmet or weapon floats / has garbage UVs | Shader flag changed: static `RS_STANDARD_V5` (68) on a mesh with weighted 4-bone vertices (vertex format 4); 1.1.0 had the weighted flag 65 (`RS_WEIGHTED_V5`). A static shader reads weighted vertices without skinning | Restore the old mesh or set the u16 at each mesh start from 68 back to 65 (confirmed in game) |
| Weapon renders smaller and offset from the hand | Bound to `humanoid01d` instead of `humanoid01d_s14` (s14 = ×1.4 skeleton, bone-35 bind translation 1.917 vs 1.369); the new geometry was ~0.714× | Scale vertices ×1.4 and set the skeleton name to `_s14`, or drop the override |
| Siege crashes at a wall piece | `.cs2.parsed` destruct level with an empty collision3d (0 vertices) | Give it a collision mesh. The v13 file reader/writer in `attila-file-formats/scripts/cs2v13.py` round-trips byte-exactly; vanilla joiners use a different pivot, so copy the shape, not the coordinates |
| A building's colours look swapped | Uncompressed RGBA texture read as BGRA | Swap R/B (in DXT blocks if compressed) |
| 554 unreferenced `*_0.*` files in a pack | Leftovers with no vanilla equivalent and no reference | Remove (with backup; verified nothing referenced them) |

## 7. UI building icons (naming)

`ui/buildings/icons/rom_<faction prefix>_<building key without _major/_minor>`; city and town use full keys (`rom_lor_city_major_1`, `rom_lor_city_minor_1`); minor religion buildings `rom_lor_religion_N_minor`; uniques `rom_settlement_<x>` / `rom_unique_<x>`; faction rows for ruins go in a copy of the shared `rom_ruins_building_culture_variants`. Build icon packs from the **current** patch pack's tables (re-extract first).
