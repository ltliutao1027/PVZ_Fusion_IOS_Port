# Runtime plant adapter and placement transactions

PVZRuntimePlantAdapter joins the spatial layout, Board/Grid registry, and placement resolver, then applies accepted decisions to the port-side registry.

## Analysis and commit sequence

1. Convert world position to a cell using the currently provisional axis-aligned spatial projection.
2. Build an ordered occupant snapshot from the Board registry and supply scene-owned GridType/terrain flags.
3. Analyze the incoming plant with the recovered placement resolver.
4. Commit only an accepted result. The analysis records its source cell and adapter revision; commit rejects a different cell, a stale/cross-adapter snapshot, or a replayed analysis.
5. If the analysis selected a fusion target or repair target, unregister that exact stable handle and register a new handle with the resolved plant type. If the new registration fails, restore the old handle and record.
6. CobCannon analysis remains pending until `TryValidateCobCannonPair` checks the next column's `CanPlaceInCell(47)` branch and compares the selected LilyPad/Pot support occupants. Commit requires the successful validation flag stored on that exact analysis; a caller-supplied bool alone cannot bypass the check.

## Implemented transaction behavior

- Recipe-backed fusion replaces the selected target identity with the resolved plant type.
- A recovered Pumpkin-layer repair target is replaced by a fresh record of the incoming/resolved type. Wallnut/Tallnut repair call-site parity remains under investigation even though their IDs appear in the low-level CanRepair predicate.
- Ordinary accepted placement registers a new record.
- Rejected analysis cannot mutate the Board registry.
- A successful analysis can be committed only once and only while its adapter revision remains current.
- Commit must use the exact cell that was analyzed.
- Transaction EditMode cases cover fusion replacement, damaged Pumpkin replacement, CobCannon gating, rejected placement, stale/replayed analysis, FlowerPot branch ordering, and cell mismatch.

## Deliberate boundaries

- This transaction updates only the port-side data registry and placement snapshots. It does not instantiate/destroy Unity GameObjects or original PlantEntity components.
- The caller still owns incoming seed inventory, sun/cost deductions, animation, audio, and original Unity event ordering.
- The caller must supply current GridType/terrain flags and refresh entity state at appropriate lifecycle points.
- CobCannon validation is data-snapshot based: the adapter checks the adjacent cell and support equivalence itself. The caller still supplies the adjacent cell's GridType and terrain flags.
- Spatial coordinate rounding and edge behavior remain provisional pending native method parity.
- Unity compilation and Test Runner execution have not been performed. Static CI does not prove C# compilation or runtime parity.
