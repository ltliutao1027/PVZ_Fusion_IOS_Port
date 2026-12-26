# Plant Placement Decision Tree — Evidence and Remaining Work

This note separates confirmed native behavior from unresolved branches. It is a research boundary, not a claim that the complete original placement algorithm has been implemented.

## Confirmed call relationships

- `Grid.CanPlace(PlantType)` delegates to `TryResolvePlantPlacement` with no moving plant and returns its boolean result.
- `TryResolvePlantPlacement` validates Board/grid identity, resolves the first fusion target, checks the resolved type's column span, calls `CanPlaceInCell`, and additionally calls `CanPlaceCobCannon` for type 47.
- `FindFusionTarget` scans the cell's plant list in order, skips the moving entity, requires a live occupying entity, rejects grabbed candidates, and returns the first recipe match.
- `OccupiesCell` rejects null/destroyed Unity objects, dying entities, and off-ground plants. It does not itself reject grabbed plants.
- `GetNormalPlant` selects the first occupying Land/Water-layer entity after excluding the ignored and moving entities.
- `GetSupportPlant` checks LilyPad first, then Pot.
- `GetPlantOnLayer` matches the exact layer returned by `PlantPlacementRules.GetPlaceLayer`, after excluding ignored/moving/non-occupying entities.
- `CanPlaceOrRepair` returns true for an empty tested slot. For an occupied slot it can return true only when repair is enabled and `CanRepair` succeeds; it then writes that exact occupant to the repaired out parameter.
- `CanRepair` requires Board.hasWallnutFirstAid, a HealthComponent, a non-grabbed occupant, equal incoming/occupant type, type 3 (Wall-nut), 1020 (Tall-nut), or 30 (Pumpkin), positive MaxHealth, and CurrentHealth < floor(2 * MaxHealth / 3).
- CobCannon (47) has a two-column span and requires a neighboring Grid, a successful neighboring `CanPlaceInCell(47,...)`, and equivalent support-plant presence/type across the two cells. The native path also rejects grabbed support plants.

## Confirmed layer mapping

| Plant type ID | Name | PlaceLayer |
|---:|---|---|
| 16 | LilyPad | LilyPad (5) |
| 19 | TangleKelp | Water (1) |
| 24 | SeaShroom | Water (1) |
| 30 | Pumpkin | Pumpkin (2) |
| 33 | FlowerPot | Pot (3) |
| 35 | CoffeeBean | Fly (4) |
| 43 | Cattail | Water (1) |
| Other observed values | — | Land (0) |

Important: CoffeeBean (35), not Cattail (43), maps to Fly. Cattail is Water. The separate GridType==2 bitmask branch selects exact IDs 16, 19, 24, and 43; this is not the same thing as the PlaceLayer mapping.

## Confirmed terrain/type gates in CanPlaceInCell

- Grid fields: `hasGrave`, `hasCrater`, `hasIce`, `hasVase`, and `gridType`.
- The common branch rejects any of the four terrain flags, GridType outside 0..3, or GridType==1.
- A distinct native bitmask branch selects PlantType IDs 16, 19, 24, and 43; after the terrain-flag checks it requires GridType==2.
- Spikeweed (21) and Spikerock (46) have a dedicated gate requiring GridType==0 after the common terrain gate.
- GraveBuster (11), CoffeeBean (35), PotatoMine (4), Pumpkin (30), FlowerPot (33), and CobCannon (47) have explicit type-specific branches. Their complete occupancy/repair outcomes must be interpreted from each branch's call and return flow; a type comparison alone is not enough to infer permission.

## Current port implementation boundary

`PVZGridPlacementResolver` currently resolves fusion, the recovered first-match occupant queries, confirmed terrain gates, and explicit unresolved statuses. It exposes normal/support/Pumpkin/Fly query results and the repair helper, but it deliberately does not return placement success for unresolved layer branches.

The following are still not proven completely:
- The exact per-type selection of NormalPlant, SupportPlant, PumpkinPlant, and FlyLayerPlant passed to `CanPlaceOrRepair`.
- The complete compatibility matrix for Land, Water, LilyPad, Pot, Pumpkin, and Fly occupants.
- The exact PotatoMine, GraveBuster, CoffeeBean, Pumpkin, and FlowerPot branch return conditions.
- The complete interaction of fusion target and repair target for every branch.
- Whether all recovered conditions match runtime behavior in the reconstructed Unity scene.

The static scaffold validator is not a C# compiler. No Unity compilation or gameplay parity test has been completed.

## Next native-analysis sequence

1. Reconstruct each basic block of `CanPlaceInCell` with branch target, tested occupant, helper arguments, out-parameter writes, and return polarity.
2. Decode each helper predicate used by those blocks, rather than inferring behavior from plant names.
3. Convert the recovered branch table into focused tests before allowing the resolver to report success.
4. Integrate the single-cell decision with CobCannon's adjacent-cell call.
5. Run one consolidated static workflow check; Unity compilation remains a separate macOS/Unity requirement.


## Additional confirmed special-branch outcomes (artifact #292)

A second direct pass over the complete `CanPlaceInCell` control flow confirms:

- **GraveBuster (11):** after the `hasGrave` gate, the branch returns the `GetNormalPlant` result. Therefore the grave flag alone is insufficient; a non-null NormalPlant is also required.
- **Spikeweed (21) / Spikerock (46):** require `GridType == 0` and reject when `GetSupportPlant` is non-null. The Grass gate alone is insufficient.
- **CoffeeBean (35):** reads the Fly-layer occupant and evaluates its PlantType plus state fields. Its exact accepted type/state predicate remains unresolved and is intentionally not implemented.
- **LilyPad support and Pumpkin-layer state:** the native branch separately inspects support type 16 and Pumpkin-query occupant type/state, including grabbed-state bits. These checks are not yet translated into a complete compatibility matrix.

The port analyzer now implements the confirmed GraveBuster and Spikeweed/Spikerock rejection gates. It still does not infer successful placement for the unresolved ordinary/layer branches.


## CoffeeBean branch and support-register correction

A direct register trace of `CanPlaceInCell` resolves the CoffeeBean path:

- The Fly-layer occupant is fetched separately and must be a non-null Unity object.
- The NormalPlant must also exist and pass `IsMushroom`: IDs `8, 9, 10, 12, 13, 14, 15, 24, 31, 42`.
- The NormalPlant's raw bytes at offsets `0x80`, `0x81`, and `0x82` must be `1, 0, 0`, respectively.
- The native branch returns the NormalPlant reference after those gates.

The port now models these bytes with neutral names `NativeState80/81/82`. Their domain meanings remain unresolved, so no semantic labels are assigned.

Correction to an earlier trace note: the PlantType checks for 16 (LilyPad) and 33 (FlowerPot), and their non-grabbed predicates, are applied to the **SupportPlant** register result, not the Pumpkin-layer query result. Those booleans are consumed later by type/GridType-specific branches; they do not independently authorize placement.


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


## Further recovered branch gates

- PotatoMine (4) is explicitly rejected when the selected SupportPlant is a usable LilyPad (16, raw state byte `0x82 == 0`). This negative gate is now implemented in the resolver.
- Pumpkin (30) on GridType 2 without a usable LilyPad requires a NormalPlant of type 43 (Cattail). On GridType 3, the same route additionally requires a usable FlowerPot support (33).
- FlowerPot (33)'s dedicated route rejects if either NormalPlant or SupportPlant is present.
- Pumpkin (30) rejects a NormalPlant of type 47 (CobCannon).
- CobCannon (47) rejects a non-null Pumpkin-layer occupant before its adjacent-cell validation.

The final `CanPlaceOrRepair` argument selection is branch-specific and remains pending. These gates are not a complete placement allow decision.


### Important null-check polarity correction (native direct call)

A final review of the GraveBuster epilogue confirms that RVA `0x3EFA664` tail-branches to Unity `Object == null` (helper `0x49840D4`) with the `GetNormalPlant` result in `x0`. Therefore the true rule is:

- `hasGrave == false` → reject.
- `hasGrave == true` and `NormalPlant != null` → reject.
- `hasGrave == true` and `NormalPlant == null` → accept.

This reverses the earlier written interpretation that required a NormalPlant. The resolver and validator status have been corrected to `RejectedExistingNormalPlant`. The old opposite wording in earlier history is superseded by this direct helper-target trace.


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
