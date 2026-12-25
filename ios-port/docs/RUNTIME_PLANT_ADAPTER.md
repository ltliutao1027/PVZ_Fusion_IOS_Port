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
- Transaction EditMode cases cover fusion replacement, damaged Pumpkin replacement, CobCannon adjacent-cell acceptance/rejection and support mismatch, rejected placement, stale/replayed analysis, FlowerPot branch ordering, and cell mismatch. Lifecycle bridge cases cover registration, movement, idempotent removal, committed-record binding/transfer, exact-cell replacement validation, entity-host state synchronization, death/removal ordering, component attach/detach, health damage/healing/death propagation, and out-of-board rejection.

## Unity prefab lifecycle and entity event host

`PVZRuntimePlantLifecycleBridge` is a port-side `MonoBehaviour` intended to be attached to reconstructed plant prefabs. `PVZPlantEntityRuntimeHost` is the companion port-side event/state host; it is not the original `NewPVZ.PlantEntity`:

- `Initialize(adapter, plantType)` registers the object at its current `Transform.position`.
- `BindEntityLifecycle(host)` subscribes the bridge to the host's `Moved`, `Removed`, and `StateChanged` events, then immediately copies the current snapshot.
- `OnPlantMoved(Vector3)` is an event-compatible adapter for the recovered `PlantEntity.Moved` signature (`Action<Vector3>`); it reads the current transform rather than treating the event offset as an absolute position.
- `OnPlantRemoved(object)` accepts the recovered `PlantEntity.Removed` (`Action<PlantEntity>`) argument through the delegate's reference-type variance; the removed entity argument is not needed because the bridge owns its record.
- `RefreshPlacementState(...)` copies the live flags and HealthComponent values supplied by the reconstructed component owner.
- `NotifyRemoved()` and `OnDestroy()` unregister idempotently.
- `BindCommittedRecord(...)` binds a record already created by a successful fusion/repair/placement transaction, preventing duplicate registration on the replacement prefab; it rejects a replacement Transform that maps to a different cell.
- `TransferCommittedRecordTo(replacement)` first binds the committed record to the replacement bridge, then detaches the old bridge without unregistering the shared Board/Grid record. The old GameObject can subsequently be destroyed without its `OnDestroy` removing the replacement's record.

## Shared GameEntity and zombie host

- `PVZGameEntityRuntimeHost` centralizes the recovered shared entity concepts: row/column, dying/removal state, component ownership, and health snapshot publication. The original dump's Board reference and exact component method semantics still require further recovery before adding a concrete Board field or claiming parity.
- `PVZPlantEntityRuntimeHost` now layers the plant-specific movement/removal/state/death event contract over the shared host. Its death path preserves Removed-before-Died ordering.
- `PVZZombieEntityRuntimeHost` reuses the same component and death lifecycle. It is only a structural shell; zombie movement, attack, eating, armor, stun, and special death behavior are deliberately not invented.
- `PVZHealthComponentRuntime` can now attach to either plant or zombie hosts. Its damage/healing arithmetic is generic port scaffolding, not recovered original HealthComponent semantics.

## Reconstructed entity component ownership

- `PVZEntityComponentRuntime` is the port-side base for components owned by the reconstructed plant entity.
- `PVZPlantEntityRuntimeHost` maintains an ordered component list and exposes attach, detach, and typed lookup operations. Removal detaches components in reverse order before dispatching the Removed event.
- `PVZHealthComponentRuntime` is a generic health implementation that publishes current/max health to the entity snapshot, supports damage/healing/max-health changes, and calls the entity death path when health reaches zero.
- These health rules are scaffolding only. Original damage types, armor, invulnerability, healing restrictions, plant-specific death effects, and exact HealthComponent method parity have not yet been recovered.

The original dump declares `PlantEntity.Removed` as `Action<PlantEntity>` and `Moved` as `Action<Vector3>`. The companion host preserves those event shapes conceptually: `Moved` carries a Vector3 offset; `Removed` is dispatched at most once; `NotifyDeath()` dispatches Removed before Died, matching the recovered `OnDeath` → `NotifyRemoved` → `NoticeType.PlantDied` order. `OnDestroy()` also enters the same at-most-once removal path. `SetRuntimeState(...)` publishes sleep/waking/grabbed/off-ground flags, neutral raw state bytes, and optional health values to the bridge snapshot. These are reconstructed port-side contracts, not proof of full original `PlantEntity` behavior.

## Deliberate boundaries

- This transaction updates only the port-side data registry and placement snapshots. It does not instantiate/destroy Unity GameObjects or original PlantEntity components.
- The caller still owns incoming seed inventory, sun/cost deductions, animation, audio, actual original component integration, and any game-specific death effects beyond the recovered event order.
- The caller must supply current GridType/terrain flags and refresh entity state at appropriate lifecycle points.
- CobCannon validation is data-snapshot based: the adapter checks the adjacent cell and support equivalence itself. The caller still supplies the adjacent cell's GridType and terrain flags.
- Spatial coordinate rounding and edge behavior remain provisional pending native method parity.
- Unity compilation and Test Runner execution have not been performed. Static CI does not prove C# compilation or runtime parity.
