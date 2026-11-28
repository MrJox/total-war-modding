---
name: attila-battle-terrain
description: Facts about Total War Attila battle-map and campaign-map terrain data - the battle tile_map and tile sets, the LF height map (lf_heights.tif units and special values), settlement tile sizes painted in tile_map, catchment areas (BCA) and the Terry generator's edge rule, ambush tiles, battle climates and the weather variation database (pink-weather gaps), environment/lighting file formats, shader overrides (Movie packs only) and how to read live render state from a dump. Use when editing or generating battle terrain, bedding water and rivers into the LF height map, checking which settlement tile a map paints or why a settlement has no tile, regenerating BCAs, fixing odd or pink battle weather, building weather/lighting tools, or reading live render constants.
---

# Battle terrain, height maps and weather

Measured on Attila 1.6 and the TDD map `rom_third_age_map`; the general rules apply to any campaign map, TDD-specific numbers are marked. Tile selection by building level is in `attila-tile-upgrades`; engine behaviour in battle in `attila-battle-engine`.

| Topic | Where |
| --- | --- |
| Which tile a settlement loads, painted sizes, wall heights vs owner, BCA generation and the 32 px edge rule, ambush tiles, unwalled presets | `references/tiles-bca-and-ambush.md` |
| Climates, the variation DB (`warscape_asset_variation_db.bin`), pink-weather diagnosis and gap fill, lighting files, shader overrides, Thrones shaders | `references/weather-climates-and-shaders.md` |
| Live shader constants from a full dump | `scripts/dump_cbs.py` |
| Patch constant-buffer reads in a `.fxc` shader | `scripts/dxbc_patch.py` |

## Tile map and tile sets

- `tile_map.png` (per campaign map) assigns a battle tile set to each campaign-map pixel. Colours = tile-set colours from the terrain tool's `_settings.xml` (`TILE_SETS`) or per-tile/variation colours from `TILES/*.xml`. Rivers and roads are painted 2 px wide; a bridge is a 2x2 road cutting a river. The game reads the **packed** `terrain.tile_list`, not the raw PNG.
- The tile **size** painted for a settlement (`minor`, `small`, `medium`) is the first key of `tile_upgrades.xml` rows (`src` includes the size folder). Vanilla `main_attila`: provincial capitals ("majors") painted `small` (catchment `settlement_standard` only), other settlements `minor` (`settlement_standard` + `settlement_unfortified`). Always read the painted size from the packed map before reasoning about walls or tiles from the XML and DB alone.
- A settlement without catchment areas cannot get a proper settlement tile and borrows the nearest one (TDD: Gobel Annabon and Brassion, which sit too close to the south edge for Terry's border rule). Details, the repaint history and the wall-height pairing: `references/tiles-bca-and-ambush.md`.
- Wall heights by piece family (measured bbox maxY): `*_small_wall_*` and `barbarian_fort_*` about 9 m (8 m class), gondor/sassanid/eastern `_fort_` about 16.8 m (15 m class). Wall *effects* (`garrison_walls_8m` / `_15m`) only decide which siege equipment the attacking AI builds; walls in battle come from the tile.

## LF height map (`lf_heights.tif`)

- LF is 4x the resolution of `tile_map`, aligned at 0,0; `uint16`. Metres = `raw * lf_height / 65535 - vertical_offset`, with `lf_height=3000` and `vertical_offset=20` in `_tile_database/_settings.xml` (verify per project). So raw 478 = beach brush 1.88144, raw 440 = port brush 0.141909, sea plane = raw 436.9.
- `lf_sea_heights.tif` is near-constant in both vanilla and TDD; the sea-floor shelf lives in `lf_heights.tif`.
- Vanilla does **not** keep rivers downhill at LF scale (about 25 % of steps go uphill), so "rivers always flow downhill" is a stricter rule than vanilla follows; apply it only if you want to.
- Lakes painted with sea tiles do not sit at the absolute sea values (TDD Long Lake: raw ~14100): treat them as lakes. Swamps and marshes also need flat bedding (water planes).
- Work on copies; never overwrite the original `.tif`/`tile_map.png` (they are the authoritative inputs).

## Environment, lighting and weather files

- `.environment` and `.lighting` are static ASCII XML with no keyframes; the engine cross-fades between them. `vfx/*.xml` particle files are UTF-16 LE with BOM. A weather editor can therefore round-trip them byte-identically as loose XML (read/write packs only through RPFM).
- **Which file a battle uses is decided by the weather variation database** (climate, season, time of day, precipitation, snow attrition, map, battle type). Gaps in it give the engine's default lighting (pink/orange sky); see `references/weather-climates-and-shaders.md`. The climate is a **data** key (`climates_tables`), not hard-coded.
- `.fxc` shaders: a CA header (magic `0x075BCD15`, defines, include list) followed by DXBC with RDEF reflection data. `RS_STANDARD_V5` is the material of about 80 % of building meshes, so it is the first one worth supporting in a viewer. **A shader override loads only from a Movie-type pack.**
- **RenderDoc crashes Attila** (battle and campaign) mid-capture; do not plan around it. For live values (shader constants, loaded data) take a full dump from Task Manager (Details, `Attila.exe`, Create dump file) and read it with `scripts/dump_cbs.py <dump> "<name regex>"` (needs `minidump.py` from `attila-modding/scripts`); `--by-name` also works on another game's 32-bit DLL (Thrones of Britannia).
