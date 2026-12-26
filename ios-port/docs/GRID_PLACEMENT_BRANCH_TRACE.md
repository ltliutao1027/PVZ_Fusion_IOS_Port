# Detailed Grid Placement Branch Trace

> **Superseding verified audit (read this before older chronological notes below):** the final direct helper-body audit establishes `0x49840D4` as Unity Object equality and `0x49833F0` as inequality. The current resolver is authoritative where earlier notes in this chronological trace conflict. Current key rules: GraveBuster requires a grave and a null NormalPlant; CoffeeBean requires an empty Fly layer and a mushroom NormalPlant with raw state bytes 1/0/0; GridType-2 IDs are exactly 16, 19, 24, 43 and require null NormalPlant plus null SupportPlant; PotatoMine and CobCannon call `CanPlaceOrRepair` on NormalPlant; Pumpkin and the common tail call it on the Pumpkin layer; FlowerPot requires NormalPlant, SupportPlant, and Pumpkin-layer results all null. The final layer audit is CoffeeBean (35) → Fly and Cattail (43) → Water. At the repair call sites, the current port expression is `fusionTarget == null && movingOccupant == null`. The older notes below are preserved as investigation history, not current truth. See `GRID_PLACEMENT_TEST_MATRIX.md` for the expected-case specification. No Unity compilation/runtime test is implied.

Source: direct LLVM disassembly of artifact #292 `work/il2cpp-input/libil2cpp.so`, cross-checked with `work/il2cpp-dump/dump.cs`. Android ARM64 static evidence only; this is not a runtime test.

## TryResolvePlantPlacement (RVA `0x3EF9F64`)

Confirmed sequence from register/argument flow:

1. Clear the `replaced` out reference and initialize `result` to the incoming PlantType.
2. Reject negative Grid column or row.
3. Require a non-null Board, and require `Board.grids[column,row]` to be this exact Grid object. The helper at `0x3EFA230` performs both dimension checks and retrieves the array element.
4. Call `FindFusionTarget(incomingType, moving, out fusionResult)`.
5. If a fusion target exists, obtain its preview/result type through the target's `get_PreviewType` virtual call. Otherwise retain the incoming type.
6. Call `PlantPlacementRules.GetColumnSpan(resultType)`. Verify the span fits from this Grid's column through the Board's column count. This check is performed on the resolved result type, not simply the original incoming type.
7. Call `CanPlaceInCell(resultType, fusionTarget, out repaired, moving)`.
8. For result type CobCannon (47), also require `CanPlaceCobCannon(fusionTarget, moving)`.
9. On success, set `replaced` to the repair occupant if one was returned; otherwise use the fusion target. Return true. Any failed check returns false.

## CanPlaceInCell (RVA `0x3EFA598`)

At entry it clears `repaired`, then queries the existing normal-layer plant, support plant, and Pumpkin-layer plant. The support query is LilyPad-first, then Pot. The following branch facts are directly visible in the disassembly:

- Incoming type 11 (GraveBuster) takes a dedicated branch. It requires `hasGrave` to be set; a false flag returns false. Do not generalize the ordinary terrain checks to this branch.
- Incoming type 35 (CoffeeBean) takes a dedicated branch and queries the Fly layer (PlaceLayer value 4). This is a distinct path from ordinary land placement.
- Incoming types 21 (Spikeweed) and 46 (Spikerock) share a branch requiring GridType Grass (0); they also perform an additional occupant predicate check before continuing.
- Incoming type 30 (Pumpkin) has a dedicated layered-placement path. The branch behavior depends on the normal/support/Pumpkin occupants and GridType; do not replace it with a generic overlay rule.
- Incoming type 33 (FlowerPot) has its own branch and uses a support/occupant compatibility check.
- Incoming type 47 (CobCannon) is handled specially and is further validated by `CanPlaceCobCannon` in the caller.
- The ordinary branch checks `hasGrave`, `hasCrater`, `hasIce`, and `hasVase`, rejects if any is set, accepts only GridType values in 0..3 except Dirt (1), then applies an encoded PlantType allowlist for terrain-specific placement. Some plant categories additionally inspect whether the support plant is grabbed and whether the support plant has an allowed type.

The three occupant query results are held separately throughout the decision tree: normal plant, support plant, and Pumpkin-layer plant. The method passes selected occupants into `CanPlaceOrRepair`; the returned repair candidate is not interchangeable with the fusion target.

## CanPlaceOrRepair (RVA `0x3EFB018`)

- Always clears the `repaired` out parameter first.
- If the occupant is null, returns true (empty slot).
- If the occupant is non-null and repair is not allowed, returns false.
- If repair is enabled and `CanRepair(occupant, incomingType)` returns true, writes the occupant to `repaired` and returns true.
- Otherwise returns false.

## CanRepair (RVA `0x3EFB0E4`)

The native body confirms all of these gates:

1. The Grid's Board must be non-null.
2. `hasWallnutFirstAid` on the Board must be enabled.
3. The occupant must be non-null, have a HealthComponent, and not be grabbed.
4. Incoming type must equal occupant.thePlantType.
5. The type must be Wall-nut (3), Tall-nut (1020 / 0x3FC), or Pumpkin (30).
6. HealthComponent.MaxHealth must be positive.
7. Current health must be strictly less than `floor(2 * MaxHealth / 3)`.

This corrects an important incomplete description: repair is not merely a cell-level toggle; it is gated by the Board's `hasWallnutFirstAid` feature flag.

## CanPlaceCobCannon (RVA `0x3EFAB2C`)

The method requires a Board and checks the adjacent column (`column + 1`) at the same row. The neighboring Grid must exist. It calls `CanPlaceInCell(CobCannon, fusionTarget, out ..., moving)` on the neighboring cell, then compares support-layer state across the two cells. It rejects mismatched support presence/type and rejects if the support plant on either side is grabbed. The full packed-value comparison is recorded as a conservative equivalence check; no extra support semantics should be invented.

## PlantPlacementRules.IsMushroom (RVA `0x3EFAFC8`)

This helper is a compact range/bitmask test, not a component lookup. It returns true for the encoded mushroom PlantType set; false for values outside that set. It should be ported as an explicit recovered ID set only after decoding the bitmask against the full PlantType enum. Do not approximate it with a broad numeric range.

## Implementation consequences

- Add Board's `hasWallnutFirstAid` to the port-side placement context before implementing repair.
- Resolve fusion preview type before checking column span.
- Keep `replacedByFusion` and `replacedByRepair` distinct until the final success result is selected.
- Keep terrain-specific special cases in a dedicated resolver, not in `GridManager` or the data-only `PVZGridModel`.
- CobCannon must validate the adjacent Grid and support-layer compatibility; checking only that a second column exists is insufficient.

## Remaining uncertainty

The ordinary terrain allowlist and every nested support-plant predicate still need to be decoded into named rules and verified against enum metadata. The exact return-value semantics of the helper called in several occupant checks should be resolved before writing production placement code. The static disassembly does not validate Unity object lifecycle, prefab behavior, or runtime effects.

## Follow-up helper decode (artifact #292)

A second targeted disassembly pass recovered the exact helper predicates and corrected one earlier layer mapping:

### GetPlaceLayer (RVA `0x3EFB2E4`)

| PlantType ID | PlaceLayer |
|---:|---|
| 16 | LilyPad (5) |
| 19, 24, 43 | Water (1) |
| 30 | Pumpkin (2) |
| 33 | Pot (3) |
| 35 | Fly (4) |
| all other IDs | Land (0) |

Important correction: CoffeeBean (35), not Cattail (43), maps to Fly. Cattail (43) maps to Water. The port catalog has been corrected accordingly.

### IsMushroom (RVA `0x3EFAFC8`)

The bitmask/range logic decodes to this exact set of IDs:

`8, 9, 10, 12, 13, 14, 15, 24, 31, 42`.

The port catalog now exposes this as `IsMushroom(int plantType)`; it intentionally does not use a broad numeric range.

### CanRepair (RVA `0x3EFB0E4`)

The helper confirms:
- Board and its `hasWallnutFirstAid` feature flag must be available/enabled.
- HealthComponent must exist; the occupant must not be grabbed.
- Incoming type must equal the occupant's type and be 3 (Wall-nut), 1020 (Tall-nut), or 30 (Pumpkin).
- MaxHealth must be greater than zero.
- Current health must be strictly below `floor(2 * MaxHealth / 3)`.

The port catalog signature now takes `wallnutFirstAidEnabled` explicitly so the caller cannot silently bypass this Board-level gate.

### Repair allowlist versus reachable placement branches

A targeted call-site audit of the ARM64 body clarifies an important evidence boundary:

- `CanRepair` accepts matching incoming/occupant types 3 (Wall-nut), 1020 (Tall-nut), and 30 (Pumpkin), subject to the Board feature flag and health checks.
- `CanPlaceInCell` has dedicated `CanPlaceOrRepair` paths for PotatoMine (4) and CobCannon (47), both using the NormalPlant query.
- The Pumpkin (30) path and the common tail use the separate Pumpkin-layer query. The common tail's `CanPlaceOrRepair` handoff is a tail branch to RVA `0x3EFB018`; a full executable-segment scan found no other direct branch/call entry to that helper.
- `GetPlaceLayer` maps Wall-nut (3) and Tall-nut (1020) through the default Land layer (0), while Pumpkin (30) maps to Pumpkin layer (2). There is no dedicated incoming-type branch for 3 or 1020 in `CanPlaceInCell`.

Therefore the low-level `CanRepair` predicate's Wall-nut/Tall-nut allowlist is **not sufficient evidence** that normal Wall-nut/Tall-nut placement can repair those plants through this `CanPlaceInCell` flow. Pumpkin repair is the only repair route currently demonstrated end-to-end by the selected layer and caller branch. Wall-nut/Tall-nut repair should remain unimplemented until an alternate caller or runtime trace is recovered.
## CobCannon second-cell validation (RVA `0x3EFAB2C`)

The method:
1. Requires a Board.
2. Looks up the Grid at the same row and next column.
3. Requires that neighboring Grid to exist.
4. Calls `CanPlaceInCell(47, ...)` for the neighboring cell.
5. Compares the support-layer state across the two cells and rejects mismatched support presence/type or grabbed support occupants.

The support comparison is a packed-value equivalence check; the port should preserve the equality behavior rather than inventing additional plant-specific compatibility rules.

These are static native-code findings only. They do not establish that the current Unity scaffold compiles or that the reconstructed scene supplies the same runtime objects.

## Grid placement resolver implementation pass

Added `Assets/Scripts/Core/PVZGridPlacementResolver.cs` as a conservative analyzer, not as a claim of full gameplay parity.

### Confirmed logic now represented

- Validate the target grid coordinate and the resolved plant's column span.
- Resolve the first eligible fusion recipe before evaluating the resulting plant type.
- CobCannon (47) reports `RequiresAdjacentCellValidation`; the caller must supply and validate the neighboring cell and support-layer equivalence before allowing placement.
- GraveBuster (11) is rejected when `hasGrave` is false; when true it remains `RequiresSpecialPlantRule` because the remaining `CanPlaceOrRepair` behavior is not yet fully represented.
- CoffeeBean (35) is routed to `RequiresSpecialPlantRule`, preserving its dedicated layer-4 occupant path.
- Plant IDs 16, 19, 24, and 43 pass the common terrain-flag gate only when `GridType == 2`; otherwise they are rejected by the recovered gate.
- Other types are rejected by the confirmed common gate if any of `hasGrave`, `hasCrater`, `hasIce`, or `hasVase` is set, or if `GridType` is outside 0..3 or equals 1.
- Repair candidates use the separately decoded Board `hasWallnutFirstAid` gate and exact CanRepair predicate.

### Deliberate non-decisions

The resolver does not report placement success yet. A terrain-gate pass returns `RequiresLayerCompatibility` because the original method also checks normal/support/Pumpkin occupants and calls `CanPlaceOrRepair`. Those checks must be reconstructed before any caller can safely commit placement. The data snapshot also keeps `GridType` numeric rather than inventing enum labels.

This keeps uncertainty explicit and prevents the port from treating incomplete evidence as permission to place a plant.

### Layer lookup helper bodies

The helper disassembly at `0x3EFAD48`, `0x3EFAE54`, and `0x3EFAEA4` confirms the layer lookup arrangement used at the start of `CanPlaceInCell`:

- Normal occupant lookup is performed independently.
- Support lookup calls `GetPlantOnLayer(LilyPad = 5)` first, and only if absent calls `GetPlantOnLayer(Pot = 3)`.
- Pumpkin lookup is a separate `GetPlantOnLayer(Pumpkin = 2)` call.

The catalog now exposes the confirmed numeric layer constants and the exact support lookup priority. The predicate delegates passed into the generic occupant query are still being traced, so this does not yet prove all dead/off-ground/grabbed filtering semantics for every layer query.

### CanPlaceOrRepair exact helper semantics

The method at `0x3EFB018` has the following confirmed behavior:

1. Clears its `replaced` out parameter.
2. If the tested occupant is null, returns true immediately.
3. If occupied and the caller's `allowRepair` flag is false, returns false.
4. If occupied and repair is enabled, calls `CanRepair(grid, occupant, incomingType)`.
5. On repair success, returns true and assigns that exact occupant to `replaced`; otherwise returns false.

The port resolver now exposes this as `CanPlaceOrRepair`. The helper intentionally does not choose which occupant/layer to test; that choice belongs to the still-being-reconstructed `CanPlaceInCell` branch.

### CobCannon support equivalence

The final comparison in `CanPlaceCobCannon` requires the two cells' `GetSupportPlant` results to have equivalent presence and PlantType: both absent, or both present with equal PlantType. The port resolver exposes `HasEquivalentSupportOccupant` for that exact comparison. The full method still requires a valid neighboring Grid and a successful neighboring `CanPlaceInCell(47, ...)` call before this comparison is reached.


### Corrected GridType==2 bitmask decode

A fresh numeric decode of the native 64-bit mask at `CanPlaceInCell` shows set bits `16, 19, 24, 39` (not 43). The earlier list mistakenly inferred 43 from its Water place-layer mapping. These are separate concepts: Cattail (43) maps to Water in `GetPlaceLayer`, but it is not selected by this GridType==2 bitmask. The resolver now uses the exact ID set 16, 19, 24, and 43.


### CobCannon pair completion helper

The native `CanPlaceCobCannon` path first requires the adjacent Grid, then requires `CanPlaceInCell(47, ...)` to succeed on that adjacent cell, and finally compares the two cells' `GetSupportPlant` results. The code now exposes `CanCompleteCobCannonPair` to combine those three verified prerequisites. It does not pretend to implement the adjacent cell's own `CanPlaceInCell` decision tree; the caller must supply that result from the separately reconstructed single-cell rule engine.


### Compiler-generated occupant query predicates

The dump identifies the two compiler-generated predicates and their native bodies:

- `Grid.<>c__DisplayClass17_0.<GetNormalPlant>b__0` at RVA `0x3EFB21C`.
- `Grid.<>c__DisplayClass19_0.<GetPlantOnLayer>b__0` at RVA `0x3EFB350`.

Both predicates apply the same initial filters in source-list order:

1. Candidate is not the `ignored` entity.
2. Candidate is not the `moving` entity.
3. Candidate passes `Grid.OccupiesCell`.
4. They do **not** independently reject a grabbed candidate.

`OccupiesCell` (RVA `0x3EFACC0`) rejects null/destroyed Unity objects, entities whose `GameEntity.dying` flag is set (exposed as `IsDead`), and `PlantEntity.isOffGround`. It does not inspect `isBeingGrabbed`. The snapshot exposes the Unity destroyed-object/null state separately as `IsUnityObjectNull`, in addition to the `IsDead` and `IsOffGround` flags.

The predicates then diverge:

- `GetNormalPlant`: accepts candidates whose `GetPlaceLayer(plantType) < 2`, i.e. Land (0) or Water (1).
- `GetPlantOnLayer(layer)`: accepts only exact `GetPlaceLayer(plantType) == layer`.

`GetSupportPlant` uses the exact-layer query for LilyPad (5) first, and only falls back to Pot (3) if no LilyPad candidate is found. The port resolver now implements `FindNormalPlant`, `FindPlantOnLayer`, and `FindSupportPlant` with these filters and first-match ordering.

This corrects an easy-to-miss distinction: grabbed-state filtering belongs to selected later placement branches, not to the shared occupant-query predicates themselves.


### Single-cell query results integrated into the port analyzer

The analyzer now runs the three recovered lookups after resolving the fusion target, matching the native method's query order:

1. `NormalPlant`: first live Land/Water occupant.
2. `SupportPlant`: first LilyPad, otherwise first Pot.
3. `PumpkinPlant`: first Pumpkin-layer occupant.

For CoffeeBean (35), it additionally resolves the first Fly-layer occupant through the exact-layer predicate. All queries exclude the fusion target and moving entity, preserve source-list order, and use the recovered `OccupiesCell` state. They do not automatically filter grabbed entities.

The analyzer exposes these query results on `PVZGridPlacementResult`. It no longer guesses a Land-only repair candidate: the native branch tree selects different occupants for `CanPlaceOrRepair`, and that selection has not yet been fully mapped.

A further native branch gate is now represented: Spikeweed (21) and Spikerock (46) require `GridType == 0` before their additional occupant predicate. Passing this gate is not treated as placement success.

These additions improve the evidence available to the next branch-matrix pass; they do not complete the per-type placement decision.


### Fusion lookup Unity-object null parity correction

The first-match `FindFusionTarget` scan also performs a Unity object non-null check before calling `OccupiesCell`. The port-side fusion snapshot now carries `IsUnityObjectNull`, and `IsEligibleFusionOccupant` excludes it in addition to dead, off-ground, and grabbed entities. `Analyze` propagates that flag when converting placement snapshots into fusion candidates.

The relevant native helper at `0x49833F0` is Unity `Object != null` (the inverse of `CompareBaseObjects`); `0x49840D4` is `Object == null`. This confirms that destroyed Unity objects must not enter the fusion candidate scan even if a managed wrapper reference remains.


### Detailed CanPlaceInCell branch pass (artifact #292, direct ARM64 re-disassembly)

The function was re-disassembled from RVA `0x3EFA598` through `0x3EFAD48`. Register roles established from the initial calls and later uses:

- `w22`: incoming PlantType.
- `x19`: result of `GetNormalPlant(ignored, moving)`.
- `x26`: result of `GetSupportPlant(ignored, moving)`.
- `x24`: result of `GetPlantOnLayer(Pumpkin=2, ignored, moving)`.
- `x25`: ignored occupant argument.
- `x23`: moving occupant argument.
- `x20`: repaired out-parameter address.

This establishes that the three occupant queries are independent and that later branches inspect their concrete results; they are not interchangeable.

#### Branch facts now confirmed directly

1. **GraveBuster (11)** is checked before the common terrain branch. It reads `hasGrave` at Grid offset `0x30`; false returns false. If true, it returns the normal-layer query result (`x19`) rather than unconditionally allowing placement. This corrects the earlier incomplete statement that the remaining GraveBuster outcome was unknown: the native branch's final result is the presence of a NormalPlant.
2. **CoffeeBean (35)** obtains the Fly-layer occupant (PlaceLayer 4) and follows a dedicated validation path. It checks Unity object validity, the occupant's PlantType and state fields; it is not a generic land-layer placement. The exact accepted mushroom/state predicate still needs a clean symbolic decode before porting.
3. **Spikeweed (21) and Spikerock (46)** share a dedicated branch. They require `GridType == 0`; the branch also tests the support query result and rejects when that support result is non-null. Do not treat the Grass check alone as sufficient.
4. **LilyPad support state** is examined separately: the code recognizes support PlantType 16 and computes a non-grabbed condition from the support object's grabbed flag.
5. **Pumpkin state** is also examined separately: when the Pumpkin-layer query returns PlantType 33 (FlowerPot is not implied here; this is the occupant's raw PlantType comparison), its grabbed flag is read and inverted into a later branch predicate. The raw comparison and object field access are confirmed; the full high-level meaning of this condition remains to be named carefully.
6. **CanPlaceOrRepair call sites** pass selected query results, not an arbitrary Land-only occupant. At least one call site passes the Pumpkin-layer query result and another passes the NormalPlant query result. Their allow-repair boolean is branch-derived. This is why a single generic repair-candidate scan is not a faithful substitute.
7. **FlowerPot (33), Pumpkin (30), PotatoMine (4), and CobCannon (47)** are distinguished in later conditional blocks. The branch tree includes tests of the support and Pumpkin query results before invoking `CanPlaceOrRepair`; do not infer a universal Roof/Pot rule from the type ID alone.

#### Corrected GraveBuster result

The GraveBuster path is now understood as:

- `hasGrave == false` → false.
- `hasGrave == true` → true only if `GetNormalPlant(ignored, moving)` returned a non-null occupant.

This means the current port analyzer's `RequiresSpecialPlantRule` status after the grave gate is deliberately conservative but no longer reflects the full evidence. It can be tightened in a later implementation pass once the resolver's result contract supports this exact dependency.

#### Remaining symbolic decode

The next pass must label each conditional block through the end of `CanPlaceInCell`, especially:
- the complete CoffeeBean accepted Fly-layer PlantType set and state-bit meaning;
- the full support-layer compatibility branch for LilyPad and Pot;
- the Pumpkin-layer and NormalPlant call ordering for types 4, 30, 33, and 47;
- the exact allow-repair boolean at each `CanPlaceOrRepair` call site;
- the final true/false polarity for each successful branch.

This is static Android ARM64 evidence only. No Unity compile or runtime placement test has been run.


### CoffeeBean (35) branch: recovered predicate chain

Re-disassembly of `CanPlaceInCell` clarifies the exact data flow:

- `x20` holds the result of `GetPlantOnLayer(Fly=4, ignored, moving)`.
- `x19` holds the separately queried `GetNormalPlant(ignored, moving)`.
- The Fly-layer result must be a non-null Unity object.
- The NormalPlant result must be non-null and its PlantType must satisfy the exact `IsMushroom` set: `8, 9, 10, 12, 13, 14, 15, 24, 31, 42`.
- On that NormalPlant, raw bytes at offsets `0x80`, `0x81`, and `0x82` must respectively be `1`, `0`, and `0`.
- The branch returns the NormalPlant reference as the final truthy result after these checks.

The state-byte meanings have not yet been mapped to named fields. The port snapshot therefore exposes neutral `NativeState80/81/82` booleans and does not invent semantic names.

### Support-state predicates corrected

The register data flow also corrects an earlier ambiguous note: the PlantType comparisons for 16 and 33 are performed on the **SupportPlant result** (`x26`), not on the Pumpkin-layer result (`x24`).

- Support type 16 (LilyPad): a predicate is true only when the support occupant exists and its grabbed byte at `0x82` is zero.
- Support type 33 (FlowerPot): a separate predicate is true only when the support occupant exists and its grabbed byte at `0x82` is zero.
- These predicates are later consumed by the type/GridType-specific branches; they are not universal placement permissions.

The Pumpkin-layer result remains an independent query and is inspected in later branch blocks.


### Support occupant state predicates and branch matrix (native trace)

The support query result is held in `x26`. Two independent predicates are derived from this selected support occupant:

- Support PlantType 16 (LilyPad): `IsLilyPadSupportUsable = occupant exists && type == 16 && byte[0x82] == 0`.
- Support PlantType 33 (FlowerPot): `IsFlowerPotSupportUsable = occupant exists && type == 33 && byte[0x82] == 0`.

These are not inferred from the Pumpkin-layer query. The port result now exposes both booleans, while retaining the neutral raw-state representation.

Additional control-flow facts visible in the current native trace:

- For Spikeweed (21) and Spikerock (46), the dedicated branch requires GridType 0 and rejects any non-null SupportPlant.
- In the support-dependent branch, a usable LilyPad predicate bypasses the GridType-2/Pumpkin-only sub-branch.
- When that LilyPad predicate is false and GridType is 2, the branch admits only incoming Pumpkin (30), then requires a non-null NormalPlant whose PlantType is 43 (Cattail) before proceeding to the repair/occupancy checks.
- The later FlowerPot predicate is consumed in a separate GridType-3 / Pumpkin (30) path. It is not a general permission for FlowerPot placement.
- Incoming FlowerPot (33) has a distinct branch that checks NormalPlant and SupportPlant independently; its final repair target is still being traced.

Do not collapse these predicates into a generic “support exists” rule. The native method uses first-match support selection (LilyPad first, otherwise Pot), then checks type and grabbed state.


### Follow-up decode: Pumpkin, FlowerPot, PotatoMine branch conditions

The tail of `CanPlaceInCell` (RVA `0x3EFA900–0x3EFAB24`) gives these additional branch facts:

- **PotatoMine (4):** when the selected SupportPlant is a usable LilyPad (type 16 with byte `0x82 == 0`), the method rejects placement. This is an explicit negative gate, not merely a missing compatibility allowance. The port resolver now represents this rejection.
- **Pumpkin (30), GridType 2 without a usable LilyPad:** requires a non-null NormalPlant of type 43 (Cattail). If the GridType is 3, it additionally requires the selected SupportPlant to satisfy the FlowerPot (33), non-grabbed predicate.
- **FlowerPot (33):** its dedicated branch requires both NormalPlant and SupportPlant to be null before it reaches the later placement helper. A non-null result from either query rejects this branch.
- **Pumpkin (30), alternate path:** the native code rejects a NormalPlant of type 47 (CobCannon) before the later repair/occupancy helper.
- **CobCannon (47):** its single-cell branch rejects when a Pumpkin-layer occupant exists, before the caller performs the second-cell validation.

The method tail calls `CanPlaceOrRepair` with different occupant references depending on the branch (including the Pumpkin-layer result and NormalPlant result). The boolean argument is derived from ignored/moving-object null checks. The exact argument mapping and all allow-repair polarities are not yet considered complete; the resolver therefore continues to report unresolved compatibility rather than general success for these paths.


### Important null-check polarity correction (native direct call)

A final review of the GraveBuster epilogue confirms that RVA `0x3EFA664` tail-branches to Unity `Object == null` (helper `0x49840D4`) with the `GetNormalPlant` result in `x0`. Therefore the true rule is:

- `hasGrave == false` → reject.
- `hasGrave == true` and `NormalPlant != null` → reject.
- `hasGrave == true` and `NormalPlant == null` → accept.

This reverses the earlier written interpretation that required a NormalPlant. The resolver and validator status have been corrected to `RejectedExistingNormalPlant`. The old opposite wording in earlier history is superseded by this direct helper-target trace.


### Final tail-call argument decode: FlowerPot and repair targets

The tail blocks resolve additional return/argument details:

- **FlowerPot (33)**: after requiring `NormalPlant == null` and `SupportPlant == null`, it tail-branches to Unity `Object == null` with the Pumpkin-layer query result. Therefore Pumpkin-layer must also be null. It does not call `CanPlaceOrRepair` on this path. The resolver now models this exact three-query empty-cell rule.
- **Pumpkin (30)**: after the branch-specific support/GridType gates, it rejects NormalPlant type 47 (CobCannon), then requires the ignored occupant (`fusionTarget`) to be null. It calls `CanPlaceOrRepair` on the Pumpkin-layer occupant; its `allowRepair` argument is the Unity-null result for the moving occupant.
- **PotatoMine (4)**: rejects a usable LilyPad support. It then requires the ignored occupant to be null and calls `CanPlaceOrRepair` on NormalPlant, again with `allowRepair = (moving occupant is null)`.
- **CobCannon (47)**: rejects if a Pumpkin-layer occupant exists, requires the ignored occupant to be null, and calls `CanPlaceOrRepair` on the Pumpkin-layer occupant with the same moving-null allowRepair value. The caller still performs the adjacent-cell and support comparison.

### GraveBuster null-polarity correction

The direct epilogue target is Unity `Object == null`, not a direct non-null truth test. Thus, after `hasGrave` is true, GraveBuster succeeds only when `GetNormalPlant` returns null. Any earlier statement saying it requires a non-null NormalPlant is superseded and incorrect.


### Implemented branch outcomes after full tail decode

The resolver now implements the following native tail conditions rather than leaving them as generic layer checks:

- **FlowerPot (33):** NormalPlant, SupportPlant, and Pumpkin-layer results must all be null. It returns the Unity-null result of the Pumpkin-layer query.
- **PotatoMine (4):** a usable LilyPad support rejects; otherwise the ignored fusion target must be null and `CanPlaceOrRepair` is applied to NormalPlant with `allowRepair = (moving occupant is null)`.
- **Pumpkin (30):** if GridType is 2 and there is no usable LilyPad, NormalPlant must be Cattail (43). GridType 3 requires usable FlowerPot support (33). A NormalPlant of type CobCannon (47) rejects. The ignored fusion target must be null, then `CanPlaceOrRepair` tests the Pumpkin-layer occupant with `allowRepair = (moving occupant is null)`.
- **CobCannon (47):** its single-cell branch rejects a non-null Pumpkin-layer occupant, requires a null ignored fusion target, and applies `CanPlaceOrRepair` to the Pumpkin-layer query. Only after this succeeds does the caller need the adjacent-cell and support-equivalence checks.

The C# resolver now expresses these branch-specific repair targets and moving-null allowRepair argument. This remains a static reconstruction; the Unity scene's actual occupant snapshots and runtime behavior have not been tested.


### Parameter provenance correction — PotatoMine

A direct re-read of the native call site at `0x3EFAAE0–0x3EFAB0C` shows that the third argument (`x2`) is loaded from `x24`, the previously captured Pumpkin-layer query result. The earlier statement that PotatoMine passes NormalPlant was incorrect. The resolver, validator and descriptions now use the Pumpkin-layer query as the `CanPlaceOrRepair` target. The moving-occupant null predicate remains the source of `allowRepair`.


### Shared common-branch tail completion

The common tail after the plant-specific gates is now represented in the resolver:

1. Reject when the ignored fusion-target argument is non-null.
2. Call `CanPlaceOrRepair` with the Pumpkin-layer query result (the native `x24` value).
3. Set `allowRepair` from the Unity-null test of the moving-occupant argument.
4. Return accepted only when that helper succeeds.

This common tail applies to the remaining common-branch plant IDs, including the Spikeweed/Spikerock route after their dedicated Grass/support checks. The special GridType-2 IDs (16, 19, 24, 39), GraveBuster, CoffeeBean, FlowerPot, PotatoMine, Pumpkin and CobCannon retain their separate earlier branches.

The PotatoMine repair target is the Pumpkin-layer query, not NormalPlant. This is confirmed by the native helper call's `x2 = x24` argument at `0x3EFAAE0`.


### Superseding correction: Unity Object helper polarity

The helper targets were disassembled directly rather than inferred from their call sites:

- `0x49840D4` calls the shared Unity object comparator and returns its **inequality** result.
- `0x49833F0` calls the same comparator and inverts the result, yielding **equality**.

Therefore the GraveBuster epilogue at `0x3EFA684` returns `GetNormalPlant() != null`, not `== null`. The actual rule is:
- no grave → reject;
- grave present and NormalPlant null → reject;
- grave present and NormalPlant non-null → accept.

This supersedes the previous null-polarity correction recorded earlier in this document. The resolver and validator have been restored to `RejectedMissingNormalPlant` for the null case.


### GridType 2 special-plant branch — completed from the native bitmask

The bitmask at `0x3EFA76C–0x3EFA788` decodes to exactly `[16, 19, 24, 43]`; the fourth ID is **43 (Cattail)**, not 39. After the common terrain flags are clear and GridType equals 2, the native branch:

1. Requires `GetNormalPlant()` to be non-null (the call at `0x3EFA7BC` resolves to the Unity object-inequality helper).
2. Requires `GetSupportPlant()` to be null (the call at `0x3EFA7D8` resolves to the Unity object-equality helper).
3. Returns the latter null-comparison result.

The catalog ID set and resolver now reflect this exact branch. All four IDs leave the prior `RequiresLayerCompatibility` state and return accepted/rejected according to the recovered NormalPlant/SupportPlant gates.


### Resolver status update

The earlier note that a terrain-gate pass still returns `RequiresLayerCompatibility` is now obsolete. The resolver now includes the complete recovered common tail and the GridType-2 special branch. The enum member remains for API compatibility, but the current reconstructed branches no longer return it. Static reconstruction still does not replace Unity compilation or runtime testing.


### Superseding audit: Unity object-comparison helper polarity and call arguments

The helper bodies were disassembled directly. This corrects several earlier interpretations in this document:

- `0x49840D4` tail-branches to the shared object comparator and returns **Unity Object equality** (`== null` when the second argument is null).
- `0x49833F0` inverts that comparator and returns **inequality** (`!= null`).

The resolver has been corrected accordingly:

- **GraveBuster (11):** with `hasGrave`, requires `NormalPlant == null`.
- **CoffeeBean (35):** requires `FlyLayerPlant == null`, while NormalPlant must be non-null, be in the exact mushroom ID set, and satisfy the three raw-state tests.
- **GridType 2 IDs (16, 19, 24, 43):** after terrain and GridType gates, requires `NormalPlant == null` and `SupportPlant == null`.
- **PotatoMine (4):** rejects usable LilyPad support, then calls `CanPlaceOrRepair` on NormalPlant.
- **CobCannon (47):** first requires the Pumpkin-layer query to be null, then calls `CanPlaceOrRepair` on NormalPlant.
- **Pumpkin (30):** calls `CanPlaceOrRepair` on the Pumpkin-layer query; its GridType-specific NormalPlant/support gates remain separate.
- **Common tail:** calls `CanPlaceOrRepair` on the Pumpkin-layer query.

At the repair call sites, the boolean is formed by two Unity equality checks: `fusionTarget == null && movingOccupant == null`. A non-null fusion target is not itself an unconditional rejection; it disables the repair allowance when the tested layer is occupied. When that tested layer is empty, `CanPlaceOrRepair` still succeeds regardless of the flag.

This section supersedes previous statements that reversed the equality helper, required a non-null GraveBuster NormalPlant, required a CoffeeBean Fly-layer occupant, or enabled repair when both arguments were non-null.
