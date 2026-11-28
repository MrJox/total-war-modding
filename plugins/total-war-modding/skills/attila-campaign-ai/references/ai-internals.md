# Campaign AI internals (verified findings)

Engine: `empire.retail.dll` 2026-04-02 (32-bit RVAs). Evidence came from saves (`attila-esf`), full dumps and live traces (`attila-crash-dump/references/hangs-and-live-tracing.md`). Labels: **proven** (disassembly plus live), **inferred**, **unproven**.

## 1. Why an AI faction can stop recruiting and attacking

Symptom (TDD, Mordor in two campaigns): one small army "mustering" for 45-60 turns, no attacks, rich treasury.

**Proven mechanism (the same-province recruit deadlock):**

1. Military intentions are `CAI_RECRUIT_ADDITIONAL_FORCE` orders (vtable `+1b92a54`, execute = vtable slot 14 `+cf7fc0`) created by the recruit planner `+b9be40` (called from the TMS phase dispatcher `+b8d330`). An order runs only when its state byte `[obj+0x8c] & 0xf == 0`; state 1 is "wait" (set at `+cf8546` when the order believes units are pending) and is released when pending items complete or when the order's TMS allocation ends (slot 9 `+cd8f80`).
2. The recruit requirement (`+bedad0`) gets its **region** from the location search `+c0d4c0` -> `+c0d520`. It scores the faction's *provinces* by capacity and time and `+b8f410` converts the winning province to the **first faction-owned region of the province = the province capital**. Score (verified live): `0.75 * unit_strength / max_unit_strength + 0.0125 * (20 - T)` (constants at `+1b0efc0`, `+1b0f02c`, `+1b16218`), so the best-unit province wins by a wide margin and the time term is at most 0.25.
3. The **destination picker** `+b40cd0` is a path search over goals that are *settlements of the target region's province* (goal visitor `+c093f0`, compared by up to nine criteria in `+c10e20`; criterion 4 = "goal is a settlement" beats every field position before stance or path cost). It happily sends or keeps the army in any settlement of that province.
4. The **at-location check** `+d0df30` (type-4 location: `[mobile+0x10] == [loc+0x14]`) needs the **exact region**. An army garrisoned in a non-capital settlement of its recruit province therefore never "arrives", never enters the recruit map, never gets an ADD order, and the allocation (re-solved every turn, written at `+c13245`) keeps pointing at the capital.

Result: a permanent stall for that army while the province keeps winning the score. The condition (army in another region of its recruit target's province) occurs in **every** TDD save for many factions and in vanilla (a Roman army in Tyrus targeting Antiochia stalled one turn, then retargeted). It persists for 30+ turns only when the same province wins every turn (Mordor's Heartlands had the strongest units).

**Data cannot fix it** (province membership is stored in the save under WORLD/PROVINCE_MANAGER, CAMPAIGN_MAP_DATA/PROVINCES_DATA and CAI_PROVINCES; splitting a province in the startpos only moves the stall to the next nearest settlement; patching the allocation in a save is undone at the next AI turn). **Fix = engine patch** (`attila-twdll`: `world.EnableAiRecruitInArmyRegion`): when the army's region is owned by the faction and lies in the chosen province's region vector, recruit there. A/B over 20 turns (turns 33-53, passive human player): ON Mordor 14 → 22 forces, 135 → 281 units, took Osgiliath and Cair Andros; OFF flat at 14 forces / 144 units; multi-turn traps of Rohan, Dorwinion and Northern Rhovanion armies (5-8 turns, 10-14 unit armies) were gone too.

Other facts learned on the way:

- **Colonel-led forces are settlement garrisons**, one per owned region (a vanilla turn-1 save has 233). They never move and grow with building levels. Do not read "no general, never moves" as a bug. A faction's real field armies are the other forces. (An earlier claim here was wrong.)
- Lua `has_general()` is true for every force; `active_stance()` returns the **requested** stance, and the AI resets it at its turn start. The faction's turn-start Lua runs **before** the TMS phases; scripted `cm:move_to` / `cm:leave_garrison` on AI armies do nothing; `teleport_to` does not exist.
- Stance gate: a land army must be in MUSTER (5; horde 10, navy 9) for the order to run; muster refuses to be left while recruits are pending; "set camp" stance objects refuse while locked. Recruiting needs free slots = 20 - (queue + units), the generator count is `min(requested, capacity - used)` with capacity = effect bonus value `0xF` (+ `0x10` at home).
- Budget bookkeeping: `CAI_FACTION_BDI_POOL_FINANCE_MANAGER_BASIC` `values[13]` = budget amounts per category (index 1 = army = the TMS allocation budget), `values[15]` = last-spent turn per category. A faction whose army budget keeps growing while "last spent" stays at an early turn has stopped creating recruit orders.
- Allocation record `CAI_ALLOCATED_FORCE_INFORMATION_VECTOR` per force (0x3c bytes, loader `+cc3f00`): mobile id, two strength blocks, budgets (`+0x24`, `+0x28`), location id (`+0x2c`), allocation turn (`+0x30`), flags (`+0x34`).

## 2. Why the AI besieges but never assaults unwalled settlements

- Cause found in a save: `CAI_VARIABLE_UNFORTIFIED_SETTLEMENT_FORTIFICATION_BONUS` (from `rom_cai_variables_overides` for the campaign) is a **flat amount added to the defence estimate of every unwalled settlement** (an empty settlement is valued exactly at the flat value: 400000 normal; vanilla `cai_variables` uses 500000). TDD's per-difficulty overrides ranged 100k (diff -3) to 500k (diff 1). TDD single armies are valued ~300k-900k, so the odds never become good enough. Walled settlements have no flat bonus (garrison x 5 in TDD / x 8 vanilla, minus 1.75 per siege engine in TDD / 1.5 vanilla; whether it is subtracted is not verified), so the AI attacks those more readily. The engine's assault threshold ratio was not traced.
- **Rating scale** to judge any constant: vanilla `main_attila` saves, ~137k-150k per unit, field armies median 1.7-2.1 M, unwalled garrisons median 0.51-0.56 M, empty settlement 500000. TDD saves: ~58k-63k per unit, armies 0.87-1.06 M, unwalled garrisons 0.46-0.51 M. TDD units rate about 2.4x lower while garrisons stay similar. A bonus that keeps vanilla's bonus-per-unit ratio is the TDD value halved (not tested in game).
- A mod file with a **different file name but the same key** as vanilla's overrides vanilla's row; check the save for which value is live (the finance manager's caps list read TDD's `(0, 100000, 2000, 1000, 1500, 1500)` for every live TDD faction and vanilla's `(0, 10000, 5000, 1000, 3000, 1)` in the vanilla save).
- Siege equipment needs both an "enabled" effect on the army and an "allowed" effect from the walls (`effect_bonus_value_siege_item_junctions`), so armies at unwalled settlements always show an empty queue; that is normal. A faction whose trait bundles lack a ladder-enabling effect (`rom_effect_siege_engine_enable_siege_ladder_*_generic`) with the vanilla ladder handicap set to 0 can build only towers and rams.
- Save fields to read it: `CAI_BDI_POOL/CAI_BDI_POOL_BELIEFS[]/CAI_GARRISONABLE_MILITARY_STRENGTH_ANALYSIS` = `[cai settlement id, estimated defence, ...]` (the id is found in `CAI_WORLD_REGIONS[]/CAI_REGION`, which carries the region key); `CAI_RESOURCE_MOBILE_MILITARY_STRENGTH_ANALYSIS` = `[id, current strength, ?, ..., full strength at [9]]` (link it through the `CAI_BDI_COMPONENT` in the same `CAI_WORLD_RESOURCE_MOBILES[]` item; `CAI_RESOURCE_MOBILE` `values[11]` = force id); `MILITARY_FORCE/SIEGE` `values` = `[settlement id, turns besieged, ?, garrison residence id]`; `GARRISON_RESIDENCE` `values[2]` = settlement id, `values[6]` = garrison force id.

## 3. Upkeep reaching zero freezes the end turn

The CAI allocator loops forever when the lowest land unit upkeep is 0 and upkeep remains unspent (`attila-crash-dump/references/known-signatures.md`, "Hangs"). Audit rule: for every AI-recruitable land unit, base upkeep × (1 + the sum of **every modifier that can apply together**) must stay positive. Count: trait junction rows (a trait applied through both the generic `recruitment_mod_*`/`upkeep_cost_mod_*` junctions **and** `effect_bonus_value_unit_record_junctions` is counted twice), the AI difficulty handicap rows (Hard = 1 and Legendary carry the same -10/-15 total), rival bonus bundles, technologies, and **per-building effects that stack per owned building** (`att_effect_force_army_campaign_upkeep_cost_infantry` -1/-2/-3 per building: six buildings = -15 %). Additive model: each bonus-value junction counts separately; the engine sums them.

## 4. Garrisons and strongholds

- **Garrison rule (verified on a save):** a settlement's garrison = every unit of every group linked to the building level in `building_level_armed_citizenry_junctions`, filtered by the **owner's** military group (`units_to_groupings_military_permissions`). If a level lists only its own cultures' groups, a captured foreign building gives no garrison until it is converted. After conversion the owner holds the level with its `building_culture_variants` row.
- Fix pattern (only for factions that lack a garrison on a level carrying their culture variant): add the group links for that culture. Do not give garrisons to unconverted captured buildings unless the design wants it. Verify with a save: REGION/SETTLEMENT/GARRISON_RESIDENCE values, force id joined to the faction's `ARMY_ARRAY` forces. When extracting packs for a patch-vs-main comparison, extract each pack **separately**: `extract.py` merges all packs in one folder with later packs overwriting, but the game's first-listed pack wins.

## 5. Campaign movement scale

- Movement is `campaign_action_points` (per unit type) against `campaign_ground_types` costs and effects that are percentages of AP. TDD's land units have 1700 (infantry) / 2000 (cavalry) against vanilla 2880 / 3240, while ground costs are mostly vanilla (river 2160 → 1580, own wasteland and brownlands entries, beach transitions 3200/2400 → 1800/1800, roads 70/60/50). Relative to AP a river crossing costs 93 % of an infantry turn (vanilla 75 %) and disembarking 106 % (vanilla 83 %). Ships (3750-4500) and agents' `move_points` kept vanilla values, so they are relatively 1.7-2x faster. Start movement-balance questions from the **AP ratio**, not the raw costs.

## 6. Diplomacy the AI reacts to

- `DIPLOMATIC_STANDING` incident payloads (`AMOUNT` -3..3) map to CAI events 0x34..0x39 (DILEMMA_PENALTY_* / DILEMMA_BONUS_SMALL 0x37 / MEDIUM 0x38 / LARGE 0x39) through `+904fa0 -> +b77340 -> +b89790`. Vanilla has **no** `cai_personality_diplomatic_event_values` rows for them, so the payload is a no-op unless the mod adds rows (TDD added DILEMMA_BONUS_LARGE = 150 with falloff 60/100/150 for liberation gratitude). Details and the Lua side: `attila-cdir-events`.
- `force_diplomacy` option names come from the DLL list next to "soft military access" (`military alliance`, `defensive alliance`, ...); `alliance` is not one, so calls with it are no-ops. Attila Lua has no call that sets a faction's attitude.

## 7. Auto-resolve and other AI-adjacent numbers

See `attila-battle-engine` (auto-resolver). Fame-based army caps: TDD's fame `army_cap` was 6 while Mordor held 13 land forces; whether garrison forces count toward the cap is unverified.
