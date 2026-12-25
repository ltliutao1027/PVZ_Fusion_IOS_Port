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


## HealthComponent component-backed armor adapter

The port-side runtime has replaced the incorrect numeric armor snapshots with references to `PVZFirstArmorComponentRuntime` and `PVZSecondArmorComponentRuntime`. Both derive from `PVZArmorComponentRuntime`, which holds independent maximum/current armor health and implements the recovered absorption arithmetic: only positive damage against positive armor health is absorbed; the absorbed amount is capped by current armor health; overflow is returned only when the caller enables it; and armor changes publish `Changed`. A depleted armor invokes the virtual broken hook and the port-side `Broken` event.

`PVZHealthComponentRuntime.RefreshArmor()` resolves both component references through the shared entity component registry. `TakeDamage` follows the recovered shield routing: Bypass skips second armor, Block forwards second-armor overflow into first armor, and HitBoth sends the original hit amount to first armor after processing second armor. Remaining damage is floored at zero health. Health changes publish `Changed`; the measured health loss is sent through `Damaged(float)` after the entity death/removal path, matching the observed broad dispatch order.

Concrete first/second armor break renderer transitions have since been added to the port adapters; their Unity runtime behavior is still unverified. DamageSprite now has a partial renderer/health/threshold adapter, but native threshold retention, notice dispatch, and particle playback are incomplete. Bullet-hit audio and full native initialization side effects remain outstanding. The legacy `Heal(float)` helper is separate from the recovered `RecoverNative(float)` arithmetic path. Unity Test Runner execution remains outstanding.


## HealthComponent native combat pass (Android ARM64)

Artifact `pvz-unity-assets-analysis` (run 51751193601, artifact 17836043225) was restored and the matching `dump.cs` and Android ARM64 `libil2cpp.so` were inspected together. This confirms the following native entry points for TypeDefIndex 14289:

- `HealthComponent.TakeDamage(float, ZombieDeathReason, ShieldDamageMode, bool)`: RVA `0x3F0A7BC`.
- `HealthComponent.RefreshArmor()`: RVA `0x3F0B11C`.
- `HealthComponent.Recover(float)`: RVA `0x3F11400`.
- `ArmorComponent.AbsorbDamage(float, bool)`: RVA `0x3F0B1B4`.

The declaration corrects an important modeling detail: `HealthComponent.FirstArmor` and `SecondArmor` are references to `FirstArmorComponent` and `SecondArmorComponent`, not numeric armor values. Each armor component inherits `ArmorComponent`, whose `maxHealth` is at offset `0x18`, `Health` at `0x38`, `Changed` delegate at `0x40`, and damage-sprite reference at `0x48`. The health component stores the two armor-component references at offsets `0x20` and `0x28`; its own health and max health are at `0x18` and `0x1C`, event delegates at `0x30` and `0x38`, and `unbreakable` at `0x40`.

The disassembled `TakeDamage` control flow establishes these rules:

- Non-positive damage is ignored. A missing entity, an already-dying entity, or `unbreakable` also exits without applying damage.
- The second armor component is considered unless the mode is `Bypass`. The first armor component is then considered when present.
- `Block` forwards the remaining amount from second armor into first armor. `HitBoth` sends the original amount to first armor even after second armor is processed, so both armor layers can take the full hit. `Bypass` skips second armor and proceeds to first armor.
- `ArmorComponent.AbsorbDamage` subtracts at most the armor's current health, publishes the armor's Changed delegate when armor health changes, updates its damage-sprite state, and returns unabsorbed damage only when the overflow argument is enabled; otherwise it returns zero after absorption.
- Remaining damage is applied to HealthComponent health with a zero floor. The method then updates zombie body visuals and, on the death path, dispatches `ZombieEntity.Die(deathReason)`. The method also contains a `Damaged(float)` delegate call whose argument is the measured health loss, not the original incoming hit.

The restored `Recover(float)` entry point increases the health property through its setter, updates zombie body visuals, and continues into entity/notice and visual feedback paths. Those downstream calls are not yet mapped to named high-level effects, so no stronger claim is made here. `RefreshArmor()` resolves the first and second armor components from the owning entity and assigns the references; exact subscription/initialization side effects still require a complete call-path pass.

This is native-body evidence from the Android build, not an iOS binary or Unity runtime test. That earlier snapshot-model status is superseded by the component-backed armor adapter described above and the ownership synchronization fix below. Remaining fidelity gaps include complete native delegate/notice ordering, feedback side effects, and Unity runtime validation. No Unity compilation or NUnit/EditMode execution is claimed.


## Corrected native armor component declaration

The matching dump confirms `FirstArmorComponent : ArmorComponent` (TypeDefIndex 14288) and `SecondArmorComponent : ArmorComponent` (TypeDefIndex 14307). `ArmorComponent` is TypeDefIndex 14272; its `maxHealth` is at offset `0x18`, generated `Health` at `0x38`, `Changed` delegate at `0x40`, and `DamageSpriteComponent` reference at `0x48`. Its `InitComponent` sets Health from maxHealth, resolves the damage sprite component, and binds the matching damage-renderer path. The adapter initializes armor health from maxHealth and reproduces numeric absorption. First/second armor renderer break transitions are now represented by their concrete adapters; sound replacement and DamageSprite's full stage/particle behavior remain incomplete.


## Recover(float) arithmetic investigation

A second instruction-level pass over `HealthComponent.Recover(float)` (RVA `0x3F11400`) confirms the numeric setter expression in the Android ARM64 body: it loads current health and MaxHealth, multiplies MaxHealth by the `-0.1f` constant and the supplied value, adds that result to current health, then floors the result at zero before calling the Health setter. The method also updates zombie body visuals, dispatches an entity notice, and enters a particle/feedback path. The sign convention is counterintuitive for a method named Recover, and a positive input appears to reduce the numeric health value in this body. Do not translate this into the ordinary positive-heal helper without checking actual callers and serialized/runtime values. The adapter therefore keeps its capped `Heal(float)` as a clearly labeled port-side convenience method and does not claim native Recover parity.


## Armor component ownership synchronization

A lifecycle-order defect was found in the first component-backed adapter: Unity may attach HealthComponent before either armor component, and the entity registry invokes a component's `OnAttached` callback before inserting it into the ownership list. Resolving armor only during HealthComponent initialization therefore misses armor added later. `PVZGameEntityRuntimeHost` now re-resolves HealthComponent armor references after armor components enter or leave the registry, including bulk entity removal. A regression test covers health-first creation, subsequent armor attachment, damage absorption, and detachment cleanup. This is a port-side ownership consistency fix, not an additional claim about the original Unity component callback order.


## Concrete armor break visuals (Android ARM64 evidence)

Targeted native-body inspection recovered the concrete break transitions. `FirstArmorComponent.InitComponent` resolves its configured `coveredRendererPath` and sets the covered `SpriteRenderer.enabled` state according to whether armor health is already depleted; `OnBroken` enables that renderer. `SecondArmorComponent.OnBroken` calls its path-based renderer helper to disable every configured holding-arm renderer and enable every configured normal-arm renderer. The port adapters now expose these path fields and reproduce those renderer-enabled transitions against the entity transform hierarchy. The second-armor hit sound (native sound enum value 18) is deliberately not mapped until its audio contract is recovered. `DamageSpriteComponent.ApplyHealth` has a partial port-side renderer/threshold adapter, but native threshold retention, notice dispatch, and particle playback remain incomplete; no full parity is claimed.

## DamageSpriteComponent native behavior (Android ARM64 evidence)

The native `DamageSpriteComponent` is not a simple health-percentage sprite switch:

- `InitComponent()` is at RVA `0x3F0CB54`. It resolves `rendererPath` against the owning entity, obtains the `SpriteRenderer`, and branches on `useEntityHealth`. In entity-health mode it registers for `NoticeType.TakeDamage` (0) and `NoticeType.Recover` (1), then refreshes from the entity's HealthComponent. The non-entity-health path initializes the renderer from `intactSprite`.
- `RefreshFromEntityHealth()` is at RVA `0x3F0CCC0`. It reads the entity HealthComponent's current/max health and forwards both values to `ApplyHealth`.
- `ApplyHealth(float currentHealth, float maxHealth)` is at RVA `0x3F0B380`. It rejects non-positive max health, computes the health ratio, walks the ordered `stages` array, selects a threshold/sprite, updates `currentThreshold`, and assigns the selected sprite to the bound renderer.
- With `strictThresholds == true`, stage selection uses the strict ratio-versus-threshold comparison. The non-strict branch includes a time-based transition tolerance (reads a global timing value and a frame delta, with an 8x factor) and compares against the previous `currentThreshold`; therefore it has hysteresis/smoothing behavior rather than a plain stateless threshold test.
- A particle is considered only when the newly selected threshold is below the previous threshold (damage progression), and only if the selected stage has a particle and the entity has a Visual transform. The particle is instantiated using the stage's `particleOffset`; recovery does not follow that damage-particle branch.
- `HandleNotice(NoticeType)` is at RVA `0x3F0CD34` and routes the relevant notices back through the health refresh path.

The stage layout is `maxHealthRatio` (offset `0x0`), `sprite` (`0x8`), `particle` (`0x10`), and `particleOffset` (`0x18`). Component fields are `rendererPath` (`0x18`), `useEntityHealth` (`0x20`), `strictThresholds` (`0x21`), `intactSprite` (`0x28`), `stages` (`0x30`), `targetRenderer` (`0x38`), and `currentThreshold` (`0x40`).

This behavior has a partial iOS-port adapter, described below, rather than a complete native implementation. Renderer binding, health refresh, stage metadata, and the numeric non-strict tolerance are represented. Persistent threshold retention, exact stage-selection parity, native notice dispatch, and particle lifecycle/positioning are not yet reproduced. The evidence comes from the Android ARM64 binary and does not establish iOS runtime parity.

### DamageSprite runtime adapter boundary

The current port-side `PVZDamageSpriteComponentRuntime` now binds the configured renderer, subscribes to the entity HealthComponent (including late component attachment), refreshes its sprite from ordered stage thresholds, and applies the recovered non-strict tolerance formula. The stage data model now also retains the native `Particle` component reference and `particleOffset` as serialized metadata. It deliberately does not instantiate that reference yet: the native `Particle` lifecycle, board/row manager registration, coordinate conversion, and cleanup contract must be recovered before playback is implemented. No Unity `ParticleSystem` substitution is made. The current implementation remains a port-side adapter and is not claimed to reproduce the native threshold-retention or particle branch fully.

### DamageSprite initialization and threshold-selection details

The additional instruction-level pass confirms the initialization/notice contract:

- `InitComponent()` resolves the owning entity's `Visual` transform, resolves `rendererPath` beneath it, and stores the resulting `SpriteRenderer` in `targetRenderer`. A missing/invalid binding exits initialization rather than silently substituting another renderer.
- When `useEntityHealth` is enabled, it registers for the native `TakeDamage` and `Recover` notices, then immediately refreshes from the entity HealthComponent. When disabled, it assigns `intactSprite` directly to the resolved renderer.
- The native per-call candidate threshold starts at positive infinity (`0x7F800000`), while the persistent `currentThreshold` field begins at its default zero value. The candidate sentinel participates in the native stage-selection loop; the exact winner also depends on the previous-threshold retention branch and serialized traversal order. Do not reduce this to a simple “highest threshold” rule without reproducing that branch.
- `HandleNotice` unconditionally delegates to `RefreshFromEntityHealth`; it does not branch on the notice enum after dispatch.
- The non-strict transition tolerance is `max(max(abs(healthRatio), abs(stageThreshold)) * 0.000001f, Time.deltaTime * 8f)`; the comparison uses the absolute distance between the candidate stage threshold and the current health ratio. The previously selected threshold is retained while the ratio remains inside that tolerance. Strict mode bypasses this tolerance and uses the direct threshold comparison.
- The stage array is traversed in serialized order. The chosen stage's sprite is applied to `targetRenderer`; a damage particle is only spawned when the selected threshold moves downward from the previous threshold.

The unnamed native scalar was read directly from the Android ARM64 read-only data referenced by the method and is `0.000001f`; its symbolic field/configuration name remains unidentified. Particle instantiation also depends on the original `Particle` component and Visual transform behavior, so that part remains an explicit dependency rather than a guessed `ParticleSystem` substitute.

## Armor hit-sound evidence (Android ARM64)

The native `ArmorComponent.PlayBulletHitSound()` at RVA `0x3F0A998` reads the configured `bulletHitSounds` array, returns when the array is absent/empty, selects an entry through the native random-range helper, and sends that sound through the active audio manager at volume `0.5`. It does not itself establish that every armor damage event plays a sound; the caller/configuration path still needs to be followed before wiring it to every hit.

The second-armor break path calls its configured sound helper after the renderer swap. The referenced NewPVZ `SoundType` enum value `18` is `FirstWave` in this build. This numeric mapping is recorded as evidence only; no port-side sound playback has been added because the iOS audio manager/configuration mapping is not yet reconstructed.

## Recover and chewing component anomaly (Android ARM64)

The native `HealthComponent.Recover(float)` at RVA `0x3F11400` computes:

`nextHealth = currentHealth + MaxHealth * (-0.1f) * value`

It then passes the result through the Health setter (which floors at zero), refreshes zombie-body visuals, and emits the corresponding entity notice/feedback path. This is a **decrease**, not a conventional heal, for positive `value`.

`HealWhileChewingComponent.Recover(float elapsed)` at RVA `0x3F1170C` does not call Recover on every frame. It floors elapsed seconds, compares that integer with `processedSeconds`, advances the stored counter only when at least one new whole second has elapsed, and calls `HealthComponent.Recover(healthPerSecond * newlyProcessedSeconds)`. Since `healthPerSecond` is annotated `[Min(0)]`, ordinary positive configuration values feed the negative multiplier above and reduce health. The component name and field name therefore conflict with the observed native arithmetic. The iOS port must preserve the observed sign and whole-second accumulation if reproducing this component; it must not silently reinterpret it as healing. The separate port convenience method `Heal(float)` remains a compatibility helper and is not native Recover parity.

### Recover arithmetic and chewing accumulator: port implementation status

The iOS runtime now exposes `PVZHealthComponentRuntime.RecoverNative(float)`, implementing the recovered arithmetic `currentHealth + MaxHealth * -0.1f * value` with a zero floor. A new `PVZHealWhileChewingComponentRuntime` attaches to the owning entity, tracks completed whole seconds from accumulated elapsed time, and forwards only newly completed seconds multiplied by `healthPerSecond`. It deliberately preserves the counterintuitive native sign: positive values reduce health.

EditMode regression cases have been added for the percentage arithmetic, zero floor, whole-second boundaries, duplicate elapsed samples, and multi-second catch-up. They are source tests only until a Unity Editor/Test Runner actually executes them.

This is a focused arithmetic/timing port, not full native Recover parity yet: the native zombie-body visual refresh, exact entity notice/feedback dispatch, and any non-zombie visual side effects are not wired by `RecoverNative`. The convenience `Heal(float)` remains separate and must not be used as a substitute for this native path. DamageSprite's partial stage-rendering adapter is now present; the scalar has been identified, while native threshold retention and ParticleManager integration remain open.

### DamageSprite tolerance disassembly refinement

The instruction-level comparison confirms that the ratio-scaled tolerance uses the literal data value `0.000001f` at native address `0x0CF3D78`. The effective tolerance is the larger of that scale multiplied by `max(abs(healthRatio), abs(stageThreshold))`, and `Time.deltaTime * 8f`. The local candidate threshold sentinel is positive infinity (`0x7F800000`); the persistent `currentThreshold` field is separate and is not initialized to negative infinity by this method. This removes the previously open numeric-constant question, although the symbolic name of the global scalar is still unknown.

### DamageSprite runtime implementation status

A first port-side runtime implementation now exists in `PVZDamageSpriteComponentRuntime`. It binds a configured renderer beneath an explicit Visual root, subscribes to the owning HealthComponent's Changed event, refreshes from current/max health, applies the ordered threshold selection, and implements the recovered non-strict tolerance using `max(max(abs(ratio), abs(threshold)) * 0.000001f, Time.deltaTime * 8f)`. Strict mode uses the direct ratio comparison. When no stage qualifies, this adapter uses `intactSprite` as its safe fallback; this fallback remains a port decision and is not yet proven equivalent to the native null/default candidate path.

The native particle contract is now clearer from the ARM64 call sequence and metadata: each `DamageSpriteStage.particle` is a `NewPVZ.Particle` MonoBehaviour reference (not a Unity `ParticleSystem`), and the damage path obtains `ParticleType` from that component, transforms `particleOffset` through the entity Visual transform, and calls `ParticleManager.CreateParticle(Board, ParticleType, int theRow, Vector3 position)`. `ParticleManager` is a singleton and uses board-scoped particle pools. The port adapter deliberately does not spawn a generic prefab or ParticleSystem: Board ownership/row integration and the ParticleManager pool contract must be reconstructed first.

The new renderer/threshold EditMode regression test and static source-contract checks are present, but no Unity Test Runner or C# compilation has been executed. The DamageSprite runtime is therefore a partial adapter, not a claim of full native visual/particle parity.

### ParticleManager recovery investigation

The IL2CPP gameplay-system inventory now discovers every dumped type whose name contains `Particle`, `Effect`, `Board`, or `Row`, in addition to the curated gameplay types. It also emits a dedicated `particle_pool_lifecycle` method-name group for pool/recycle/release/return/clear and board-row candidates. This is an evidence-discovery aid only: type/member declarations and name matches do not establish runtime call order or ownership.

Before implementing particle playback, recover and record all of the following from the original binary: the concrete particle prefab/type representation; the manager's creation and reuse entry points; the board/row association and coordinate conversion; the lifetime/update owner; and release/cleanup behavior on row removal, board teardown, and entity destruction. Keep the current `Component Particle` stage reference as metadata until that contract is established. Do not instantiate a generic Unity `ParticleSystem` as a substitute.

The IL2CPP dump summarizer now preserves complete declaration blocks for every dumped type whose name matches Particle/Effect/Board/Row (up to the report's bounded per-type limit), including fields, method signatures, and RVA/offset comments. It also expands keyword hits for particle/effect/row. This is intended to make the next IL2CPP structure analysis artifact sufficient for targeted manager/pool review without manually unpacking the full dump archive. The extracted declarations still need to be cross-checked against ARM64 method bodies before inferring lifecycle or ownership.

The IL2CPP structure-analysis workflow now runs the focused gameplay-system map against the Android ARM64 dump after generating the compact dump summary, and includes the map JSON in the uploaded report artifact. This connects the Particle/Effect/Board/Row declaration extraction to the actual manual-dispatch analysis workflow; it does not automatically execute that workflow on ordinary commits. The next evidence checkpoint is the artifact from a successful manual IL2CPP structure-analysis run.
