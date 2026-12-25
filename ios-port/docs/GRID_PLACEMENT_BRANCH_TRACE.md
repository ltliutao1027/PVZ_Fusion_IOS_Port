# Detailed Grid Placement Branch Trace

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
- If the occupant is null, returns false.
- If repair is not allowed, returns false.
- If `CanRepair(occupant, incomingType)` returns true, writes the occupant to `repaired` and returns true.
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
