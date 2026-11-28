# Battle climates, weather selection, lighting and shader overrides

Verified in `empire.retail.dll` 2026-04-02 (decompile functions `+17d9f10`, `+1862300`, `+183c740`, `+183c690`) and on TDD data. Battle behaviour that depends on the lighting (dark units): `attila-battle-engine`.

## Climates are data

- Battle climate keys come from the DB table `climates_tables` (`climate_type`, `colour_index`, ...). The DLL hard-codes only an alias `ROME_EasternDesert` → `ROME_East_Desert` (used for the `climates_tables` lookup only) and `ROME_Destruct` as a default in destruction code.
- The battle's climate is the **tile database climate name** at the battle position: the placement record in `terrain.tile_list` has a climate byte (record `+10`), painted per tile on the map (TDD paints Rhun/Khand red = climate 5 = `ROME_EasternDesert`). How a battle's climate index is chosen from the campaign climate map (`colour_index`) is not fully traced.

## How weather is selected

- The weather query reads `warscape_asset_variation_db/warscape_asset_variation_db.bin` (FASTBIN0). **The game loads the `.bin`**, which carries its own copy of the meta lists; the `.xml` next to it is for tools. Keep both in step (a bin writer that reproduces the shipped bin byte for byte exists in the TDD project).
- Query = map, season, precipitation, time_of_day, climate_change_index, snow_attrition, battle_type and the climate string (battle `+0x150` is an index into a name table; "default" if none). The climate is sent **as is** (`ROME_EasternDesert`), not through the alias (`+18e6860` on battle `+0x150`).
- Each meta value gets bit `1 << (global index & 31)` across all lists in file order. A variation matches when `flags == 0` or `(flags & query) == query`. A value missing from the lists adds no bit (that category is unconstrained). Vanilla and TDD lists use 31 of 32 bits, so **exactly one more value fits** (bit 31); more needs dropping unused values (e.g. unused maps, **not** `ROME_EasternDesert`) and recomputing every flags value.
- Each variation names an `.environment` and `.lighting` pair (static ASCII XML; the engine cross-fades between them) and a weather definition (`<WEATHER definition_name>` → `weather_definitions` vfx).

## Pink or odd-lit battles = a gap in the variation DB (or no environment at all)

Symptoms: pink/orange sky with red clouds in a spring-night battle; pink steppe in winter.

1. Read the live render constants from a full dump (`scripts/dump_cbs.py <dump> "sky|sun|ambient|fog|colour_matrix"`), then compare them with the `.environment` files. In the pink night case sun colour `(5000,0,0)`, sun az 0 / el 45, fog `1000/1/0.5/0/0`, cloud colours 1,1,1, horizon = circumsolar = opposite = `(3.04,1.84,0.63)` matched **no** `.environment`: the engine's built-in default lighting, i.e. no environment applied. A cross-fade in progress (`time_in_sec` small) must be ruled out.
2. Suspect the variation DB returning no match: a query value that has no variation for that combination. Coverage grid = for every (map, climate, season, time, precipitation, snow_attrition) cell, is there a candidate?
3. Rhun case (TDD 1.1.1): a gap-fill script skipped `ROME_EasternDesert` on the false assumption that the game sends `ROME_East_Desert`. Gaps were 196 of 320 land conditions; with `snow_attrition_on` everything except rain was missing, snow precipitation was always missing, dry night and fog were missing at climate indexes 2-4. Vanilla never had weather for `ROME_EasternDesert` with snow attrition on or with snowfall either; snowfall is never rolled (`battle_climate_weather_descriptions` East_Desert snow probability 0). TDD's attrition map puts about 25 % of north Rhun in `att_att_snow_4`, so winter battles there went pink. **Fix:** fill every missing cell of `ROME_EasternDesert` (210 variations: snow and snow-attrition cells copy `ROME_Continental`'s candidates, the rest `ROME_Desert`'s), change no existing condition, ship only the `.bin` and `.xml` in a Mod-type pack that loads before the pack that holds the old DB (`!` prefix). For any future gap fill, include `ROME_EasternDesert`.
4. TDD weather files: pack 6 `weather/charlemagne/cont_*` are Thrones of Britannia `weather/vikings/` files (26 byte-identical, the rest small tweaks); the variation DB picks the `charlemagne` files for default/Continental/Mediterranean and `dawnless_days` for Atlantic (Mordor). Rain visuals for Mordor's `ROME_Atlantic` map to ash fall or `none`.

## Lighting files

- `.environment` holds sun, fog, cloud, ambient cube (`ambient_cube_*` faces), HDR block and the weather link. Units are lit by the ambient cube, so a dark side face = dark shadowed soldiers. Changing a file's ambient values needs a test through the variation DB path that picks the file.
- Tool for a full list of the files the DB can pick: parse the variation DB (`.xml`) for every `environment` path.

## Shader overrides (`.fxc`)

- **Shader files override only from a Movie-type pack.** A Mod-type pack that carries `.fxc`/`.glsl` files is ignored for them (the author's ToB-features pack never applied until the shaders were put into a Movie pack, `rpfm_cli pack set-file-type -f movie`, lowercase value). Players get the shaders pack through `data\` like any movie pack; a stray one there shadows the mod (`attila-crash-dump`, section 0).
- A CA `.fxc` is a CA header (magic `0x075BCD15`, defines, include list) followed by a DXBC container that runs to the end of the file (**no size field** in the CA header). `scripts/dxbc_patch.py` splits and rebuilds the container, recomputes the DXBC checksum (D3D's modified MD5) and rewrites constant-buffer source operands in SHEX/SHDR with immediates or remapped registers; it was verified on 400 originals and every patched shader passes WARP `CreateShader`. The shader manager's named cbuffer/variable objects are described in `attila-twdll/references/engine-patch-points.md`.
- **Audit a mod's shader overrides against the game's:** compare each override byte for byte with the game's own file; the TDD pack had 5452 files of which 1642 were byte-identical and 2488 differed only in CA-header include timestamps = 4130 redundant, the rest 1318 Thrones of Britannia shaders and 4 custom tree-billboard vertex shaders. Redundant files can be dropped (`_remove` suffix files in the user's build pipeline).
- **Thrones shaders in an Attila game:** they read engine values Attila never sets (read as 0): `g_rain_specular_*` (no rain sheen), `g_leaf_cull_distance` and billboard cull (features off). 118 `rigid*` building shaders lose Attila's rain-streak effect (Attila samples `s_fire_map` and `time_in_sec` when `weather_type == 1`). Textures bind by name, so slot shifts are fine; 7-9 Thrones-only shader names are never requested by Attila's DLL. Baking the missing values in with `dxbc_patch.py` (rain 0.25/0.29, terrain 0.15/0.36/0.04, leaf cull 2 m, billboard fade 15-30 m, billboard camera → `camera_VS_PS.camera_position`) is possible; the author saw **no visible difference**, and performance changes are negligible (~3 % instructions on rigid, -37 instructions on MSAA-only unit pixel shaders).
- Check in the game that a shader override applies: dump the live constants (`dump_cbs.py`) or look at the visual difference; do not trust the pack list.
