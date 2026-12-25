# Runtime plant adapter and placement transactions

PVZRuntimePlantAdapter joins the spatial layout, Board/Grid registry, and placement resolver, then applies accepted decisions to the port-side registry.

## Analysis and commit sequence

1. Convert world position to a cell using the currently provisional axis-aligned spatial projection.
2. Build an ordered occupant snapshot from the Board registry and supply scene-owned GridType/terrain flags.
3. Analyze the incoming plant with the recovered placement resolver.
4. Commit only an accepted result. The analysis records its source cell and adapter revision; commit rejects a different cell, a stale/cross-adapter snapshot, or a replayed analysis.
5. If the analysis selected a fusion target or repair target, unregister that exact stable handle and register a new handle with the resolved plant type. If the new registration fails, restore the old handle and record.
6. CobCannon analysis remains pending until `TryValidateCobCannonPair` checks the next column's `CanPlaceInCell(47)` branch and compares the selected LilyPad/Pot support occupants. Commit requires the successful validation flag stored on that exact analysis; the commit API has no caller-supplied approval boolean.

## Implemented transaction behavior

- Recipe-backed fusion replaces the selected target identity with the resolved plant type.
- A recovered Pumpkin-layer repair target is replaced by a fresh record of the incoming/resolved type. Wallnut/Tallnut repair call-site parity remains under investigation even though their IDs appear in the low-level CanRepair predicate.
- Ordinary accepted placement registers a new record.
- Rejected analysis cannot mutate the Board registry.
- A successful analysis can be committed only once and only while its adapter revision remains current.
- Commit must use the exact cell that was analyzed.
- Transaction EditMode cases cover fusion replacement, damaged Pumpkin replacement, CobCannon adjacent-cell acceptance/rejection and support mismatch, rejected placement, stale/replayed analysis, FlowerPot branch ordering, and cell mismatch. Lifecycle bridge cases cover registration, movement, idempotent removal, committed-record binding/transfer, exact-cell replacement validation, and out-of-board rejection.

## Unity prefab lifecycle hook

`PVZRuntimePlantLifecycleBridge` is a port-side `MonoBehaviour` intended to be attached to reconstructed plant prefabs:

- `Initialize(adapter, plantType)` registers the object at its current `Transform.position`.
- `OnPlantMoved(Vector3)` is an event-compatible adapter for the recovered `PlantEntity.Moved` signature (`Action<Vector3>`); it reads the current transform rather than treating the event offset as an absolute position.
- `OnPlantRemoved(object)` accepts the recovered `PlantEntity.Removed` (`Action<PlantEntity>`) argument through the delegate's reference-type variance; the removed entity argument is not needed because the bridge owns its record.
- `RefreshPlacementState(...)` copies the live flags and HealthComponent values supplied by the reconstructed component owner.
- `NotifyRemoved()` and `OnDestroy()` unregister idempotently.
- `BindCommittedRecord(...)` binds a record already created by a successful fusion/repair/placement transaction, preventing duplicate registration on the replacement prefab; it rejects a replacement Transform that maps to a different cell.
- `TransferCommittedRecordTo(replacement)` first binds the committed record to the replacement bridge, then detaches the old bridge without unregistering the shared Board/Grid record. The old GameObject can subsequently be destroyed without its `OnDestroy` removing the replacement's record.

The original dump declares `PlantEntity.Removed` as `Action<PlantEntity>` and `Moved` as `Action<Vector3>`. `OnDeath` and `OnDestroy` both unregister the entity from Board/Grid before flowing through `NotifyRemoved`; `NotifyMoved` invokes the Moved delegate. Because the original `PlantEntity` source/assembly is unavailable in this project, actual event subscription remains the responsibility of the reconstructed spawner/entity wrapper (for example, subscribe with a lambda that calls `bridge.NotifyRemoved()`). The bridge deliberately does not invent an original `PlantEntity` type.

## Deliberate boundaries

- This transaction updates only the port-side data registry and placement snapshots. It does not instantiate/destroy Unity GameObjects or original PlantEntity components.
- The caller still owns incoming seed inventory, sun/cost deductions, animation, audio, and wiring the original Moved/Removed events into the bridge.
- The caller must supply current GridType/terrain flags and refresh entity state at appropriate lifecycle points.
- CobCannon validation is data-snapshot based: the adapter checks the adjacent cell and support equivalence itself. The caller still supplies the adjacent cell's GridType and terrain flags.
- Spatial coordinate rounding and edge behavior remain provisional pending native method parity.
- Unity compilation and Test Runner execution have not been performed. Static CI does not prove C# compilation or runtime parity.
