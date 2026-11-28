# Settlement tiles, catchment areas (BCA), walls and ambush tiles

Measured on Attila 1.6 and the TDD map `rom_third_age_map` (2032 x 1441 tile_map pixels, 256 world units per pixel). The mechanics hold for any campaign map; numbers marked TDD are that mod's.

## Which tile a settlement battle loads

1. The campaign position maps to a **tile_map pixel**; the painted colour names the tile set, and for a settlement the painted **size** (`minor`, `small`, `medium`) is the first key into `tile_upgrades.xml` (`attila-tile-upgrades`).
2. The tile used is chosen by the **owner's** subculture/culture and the main building level (N = ceil(level × 0.5) for a major, ceil(level × 0.33) for a minor). The wall **effect** comes from the **building**, and buildings are not converted on capture. A battle can therefore pair a tile of one culture with equipment sized for another's walls (8 m vs 15 m).
3. Which BCA the battle belongs to decides the catchment (`settlement_standard`, `settlement_unfortified`, `land_ambush`). A settlement with no BCA of its own **borrows the nearest one**, together with that BCA's repainted tile.

### Reading the map

- `terrain.tile_list` (packed in the battles pack): `u32` count at `0x4d`, then records of a `u16`-length string (the tile path) followed by `u32` + 19-byte placement records: `u16 x`, `u16 y` at `+0/+2`, the climate byte at `+10` (climate 5 = `ROME_EasternDesert`, painted red for Rhun/Khand in TDD), `u16` string index at `+15`. A quick "is the repaint in?" check: count `\small` settlement paths (7 in the unrepainted TDD list).
- The raw map (`tile_map.png` of the Assembly Kit) and the packed list can differ; check the **packed** one, since that is what the game reads.
- World coordinates of a BCA: TDD `x = (px_c - 1016) * 256`, `z = (720 - py_c) * 256` (px_c = block top-left + 4; settlement blocks are painted 8 x 8 px = 2048 units = the BCA size; a BCA also has a 2560-unit "Catchment Region" child). A battle's normalised position × tile_map size gives the pixel. A tile's own coordinates are `tile.ted` minus 1024 on x and z (scale 1); y adds an offset per tile (+134.5 for Cair Andros).

### What was painted in TDD (and why walls disagreed with tiles)

- Vanilla paints provincial capitals `small` (catchment `settlement_standard` only) and minors `minor` (`standard` + `unfortified`). TDD's raw map painted 31 of 32 generic majors `minor` with both catchments, plus 12 unique majors.
- Decision of 2026-10-04: majors `small` (L1-L2 small, L3-L4 medium; major L1 walled 8 m), 12 uniques repainted, minors in shared provinces stay `minor`; conquered variants L3-L4 = 8 m, normal Minas Tirith/Umbar/Minas Ithil L3-L4 = 15 m. v1.1.0 shipped **without** the repaint (players saw walled capitals with no battle walls); the repainted map was applied afterwards (patch 1.1.1: Haeronost `easterling_city_a` and Minas Morgul `orc_city_b` became `small`).
- Consequence found 2026-11-15: major L3 and L4 **both** select `level2` (medium) once majors are `small`, so they can no longer differ. Measured wall heights (cs2.parsed bbox maxY): sassanid_fort 16.8, gondor_fort 16.8, isengard walls 16, sassanid_fort_small_wall 9.1, barbarian_fort 9.1. Only Dunedain, Easterling and Southron **medium** tiles are 15 m; dwarf/elf/orc/northmen/wildmen medium tiles are 8 m; `dunedain_port_a\small` also has 23 gondor_fort pieces (Pelargir, Lond Galen). Wall effects: gon/est/har major 15 m only at L4 (before the fix), `_conquered` variants 8 m at every level.
- Mismatch conditions: owner subculture in {dunedain, easterlings, southrons} at L3 (15 m tile, 8 m effect), or holding a non-gon/est/har building at L3-L4 (Gondor in Minas Morgul, Harad in Arcarothron); the reverse when another culture holds a gon/est/har L4 building.
- Fix chosen (DB only, no Lua owner rule): override the whole `rom_wall_effects_building_effects_junctions` table so gon/est/har major_3_city is 15 m too. Rule for any future fix: **L3 and L4 must give the same wall height per owner; cross-culture captures need an owner-based rule (a Lua bundle or tile rows), not a building-based one.**
- Audit method: save → region × chain building × owner subculture → tile (via `terrain.tile_list` and `tile_upgrades.xml`) → wall height, compared with the effect; a stored `PENDING_BATTLE` in a save tells which battle a player hit.

## Catchment areas (BCA) and the Terry generator

- Terry (the Assembly Kit's terrain metadata editor, `TWeak_TerrainMetadataEditor`) generates BCAs from the painted map using `editor_working_data/Terry/bca_generation_spec.xml`. A BCA entity in the `.terry` file: `BCA nnnnn` with `ECRectangle` (2048), `ECTransform` position, `ECLandscapeAbove`, `ECTileAlignment`, `ECBattleCatchmentArea catchment_type=settlement_standard|settlement_unfortified|land_ambush`, `ECProcedural`, plus the child `Catchment Region` (2560).
- **Edge margin rule (proven by disassembly):** the spec's `map_border_for_outfield` (default **32 px**) rejects a tile instance whose centre (top-left + tile size / 2) is closer than the border to any map edge, **for every BCA type**. In TDD every BCA has |z| ≤ 176128 = half map height × 256 - 8320. Two Harad minors (Gobel Annabon block top-left (1713, 1413), Brassion (1406, 1415)) sit about 9-11 px too far south (limit: top-left py ≤ 1404), so they have **no catchment**, borrow another settlement's, and in 1.1.1 hit the AI deployment divide-by-zero (`attila-crash-dump`). A border ≤ 21 would admit both. Other globals in the spec: `deployment_min_area`, `deployment_split_width`, `deployment_coarseness`, `delete_invalid`.
- **Generating removes the old BCAs first**, so hand-added BCAs are wiped by the next Generate. Options: hand-add BCA pairs to the `.terry` as the last step, or repaint the 8 x 8 block north and let Terry generate. The battle tile_map is exactly the campaign extent (campaign lookup tga 2400 x 1702 = 1.1811 × 2032 x 1441), so padding the battle map alone is not an option. `culture_map.png` can be stale (1437 px high).
- **~30 `settlement_unfortified` BCAs on `small` tiles** appeared in 1.1.2 (1.1.0 had one). An unwalled preset or an unwalled assault can then load a walled `small` tile; majors carry `att_effect_settlement_walls_8m_hidden` at all levels (including ruined), so the campaign rarely asks for unwalled battles there; minors without their own catchment are the residual risk. A real data fix: regenerate without unfortified BCAs on small tiles, or move presets onto `minor` tiles.
- **Custom-battle presets** (`campaign_battle_presets`, e.g. `preset_city_unwalled_generic_orc_b`) hold coordinates on the map (`coord_y` from the top); after any repaint or BCA regeneration re-check the tile under every preset (moving a preset onto the `orc_city_b\minor` tile fixed the crash in game).

## Ambush tiles

- The `land_ambush` infield in `bca_generation_spec.xml` lists tile folders (4x4 and 8x8). Every vanilla tile in it ships `deployment_areas.xml` with a `DAC_AMBUSH` area for ALLIANCE 0 and 1 (additive/subtractive boundaries, coordinates 32.5..479.5 for 4x4, ..991.5 for 8x8) plus `ai_hint_polyline_marker.markers`.
- Custom tiles added to the infield without that file crash ambush battles (`+6668f4`, `attila-crash-dump`). The generator does not validate infield tiles for deployment data. **The AK raw copy of a vanilla `deployment_areas.xml` can be an empty hash table (75 bytes) while the shipped one has areas, so copy from the shipped game pack, not the AK raw folder.**
- Fix: author the areas in TEd and rebuild with BOB, or remove the tiles from the infield list and regenerate BCAs.

## Tool notes

- `TEd.AssemblyKit.exe` is 32-bit. A deterministic driver access violation opening `dunedain_city_cair_andros` is still open (`attila-crash-dump`, TEd row). Dumps: `%LOCALAPPDATA%\CrashDumps\TEd.AssemblyKit.exe.<pid>.dmp`, readable with `minidump.py`.
- A missing texture inside TEd's log (`TEXTURE ERROR: Missing Texture file '...'`) falls back to `no_texture_srgb.dds`; it is noise unless the format conversion warning follows.
- Building usage in a tile: parse each `building_list` entry as **u16 length + name with no terminator** (a regex token scan glues the next record's first byte on: `vik_totem_01` reads as `vik_totem_01u`); substring matching is also wrong (`moria_gate_a` vs `moria_gate_a_door_01`). See `attila-pack-audit`.
