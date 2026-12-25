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
- `PVZPlantEntityRuntimeHost` layers the plant-specific movement/removal/state/death event contract over the shared host. Its death path preserves Removed-before-Died ordering.
- `PVZZombieEntityRuntimeHost` reuses the shared component lifecycle and exposes a conservative snapshot of recovered `ZombieEntity` declarations: zombie type ID, `DamageCollider`, `IsAirborne`, `IgnoresGroundMines`, `deathFallbackDelay`, `HasLostArm`, `HasLostHead`, and `ZombieDeathReason`.
- `PVZZombieDeathReason` preserves the exact recovered values: `Normal=0`, `Ash=1`, and `InstantDisappear=2`. `NotifyZombieDeath` only records the reason and enters the port-side shared removal path; it does not claim to reproduce native `Die`, `OnDeath`, body-part effects, fallback scheduling, or `FinishDeath`.
- Native declaration evidence identifies `OnRegister`, `InitHealth`, `Die`, `OnDeath`, and `FinishDeath`; their bodies and call ordering still require targeted disassembly before behavior is implemented.
- `PVZHealthComponentRuntime` can now attach to either plant or zombie hosts. Its damage/healing arithmetic is generic port scaffolding, not recovered original HealthComponent semantics.

## Reconstructed entity component ownership

- `PVZEntityComponentRuntime` is the port-side base for components owned by the reconstructed plant entity.
- `PVZGameEntityRuntimeHost` maintains an ordered component list and exposes attach, detach, and typed lookup operations. Removal detaches components in reverse order before dispatching removal.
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


## ZombieEntity declaration evidence

The recovered Android ARM64 IL2CPP dump identifies `ZombieEntity : GameEntity` (TypeDefIndex 14326). Its declared state includes `theZombieType`, `DamageCollider`, `IsAirborne`, `IgnoresGroundMines`, `deathFallbackDelay`, `DeathReason`, `HasLostArm`, `HasLostHead`, and a private `HealthComponent` reference. Declared lifecycle/visual methods include `OnRegister`, `InitHealth`, `Die(ZombieDeathReason)`, `OnDeath`, and `FinishDeath`. The port host exposes only declaration-backed state. Method signatures alone do not establish their side effects, timing, or ordering.

The dump's `ZombieDeathReason` enum (TypeDefIndex 14327) has exactly three values: Normal=0, Ash=1, InstantDisappear=2. The EditMode source contains contract cases for those values and for the recovered state fields, but these tests have not been executed by Unity Test Runner.


## Native ZombieEntity and HealthComponent evidence (Android ARM64)

The restored `libil2cpp.so` and matching `dump.cs` provide declaration and native-body evidence for the next combat pass:

- `ZombieEntity.OnRegister` RVA `0x3F20EC4` obtains a `HealthComponent` through the inherited generic component lookup and stores it in the zombie's private health field. It also caches arm/head body-part renderers, accesses the body sorting group, calls `CacheBodyPartGround`, and then calls `UpdateBodyVisual` before completing the registration path. This is stronger than a signature-only inference, but exact Unity object side effects still require runtime validation.
- `ZombieEntity.InitHealth` RVA `0x3F2287C` checks the inherited `board` reference and calls through a Board-related object path when available. The exact target semantics are not yet named with confidence.
- `ZombieEntity.Die` RVA `0x3F22970` returns if the inherited dying byte at offset `0x68` is already set; otherwise it writes the supplied reason to offset `0x9C`, sets the dying byte, and performs an indirect virtual dispatch. The vtable target corresponds to the virtual `OnDeath` slot declared for this class. This establishes the reason/dying/virtual-dispatch sequence.
- `ZombieEntity.OnDeath` RVA `0x3F22994` has a substantial native body involving zombie state, health/armor-related references, body-part handling, and shared entity operations. It must be mapped instruction-by-instruction before translating armor, limb loss, board removal, or visual effects into C#.
- `ZombieEntity.FinishDeath` RVA `0x3F23130` checks the dying and death-destroy-queued state and marks the queued flag before continuing into an indirect runtime call. The exact delayed-destruction callback and scheduling contract remain to be recovered.

The matching `HealthComponent` declaration (TypeDefIndex 14289) includes private `currentHealth`, `MaxHealth`, `FirstArmor`, `SecondArmor`, `Damaged(Action<float>)`, `Changed(Action)`, and `unbreakable`. Its methods include `TakeDamage(float, ZombieDeathReason, ShieldDamageMode, bool)`, `Recover(float)`, and `RefreshArmor()`. `ShieldDamageMode` values are Block=0, Bypass=1, HitBoth=2. This proves that the generic port-side health arithmetic is not a faithful replacement: the next combat task must recover shield routing, armor depletion, event publication, and zombie-specific death propagation before connecting plant damage to this host.


## HealthComponent armor declaration adapter

The port-side health component now preserves the recovered `FirstArmor`, `SecondArmor`, and `unbreakable` state concepts, plus the exact `ShieldDamageMode` values `Block=0`, `Bypass=1`, and `HitBoth=2`. The declared `Damaged(Action<float>)` and `Changed(Action)` event shapes are exposed but intentionally not raised by generic damage methods: their exact invocation conditions and ordering have not yet been recovered. `SetArmorSnapshot` only stores validated snapshot data; it does not perform armor depletion, shield routing, or native damage semantics. A static contract test covers the fields and enum values. Unity Test Runner execution remains outstanding.
