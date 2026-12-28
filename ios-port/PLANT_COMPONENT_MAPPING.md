# Original Plant Component Mapping

Evidence basis: IL2CPP dump from `pvz-runtime-disassembly-run9.zip`. This document separates recovered native declarations from port-side implementation. A matching name is not proof of behavioral parity.

## Runtime construction contract

Recovered `PlantDataAsset.CreateRunTimeData(PlantEntity)` order:

1. Construct and attach `AnimComponent`.
2. Iterate `entityComponents` in serialized list order and call the native component factory.
3. Iterate `conditionalComponents` in list order; evaluate each condition against the plant and attach its component only when true.
4. Native component factory creates a fresh object of the serialized concrete type, copies config via `JsonUtility.ToJson` / `FromJsonOverwrite`, then calls `GameEntity.AddEntityComponent`.
5. `AddEntityComponent` appends to the component list, updates the type cache, assigns owner, then invokes `InitComponent`.

The port's `TryAddRuntimeComponentFromTemplate` is only a MonoBehaviour template-cloning primitive. It is not a parser for native `SerializeReference` assets and does not itself reproduce this pipeline.

## Confirmed native-to-port field mapping

| Native type | Native serialized/config fields | Port implementation | Status / gaps |
|---|---|---|---|
| `HealthComponent` | private serialized `currentHealth` (FormerlySerializedAs `health`); `unbreakable` | `PVZHealthComponentRuntime` | Partial. Numeric health and unbreakable represented. Native MaxHealth is initialized at runtime; armor resolution exists. Confirm behavior parity separately. |
| `ArmorComponent` (abstract) | `maxHealth`, `bulletHitSounds`, `replaceBulletHitSound`, `damageRendererPath` | `PVZArmorComponentRuntime` | Partial. Health values represented; bullet sound configuration and damage-sprite binding/sound replacement are not fully represented. |
| `FirstArmorComponent` | inherited Armor fields; `coveredRendererPath` | `PVZFirstArmorComponentRuntime` | Partial. Covered renderer path exists; compare sound and inherited config. |
| `SecondArmorComponent` | inherited Armor fields; `holdingArmPaths`, `normalArmPaths` | `PVZSecondArmorComponentRuntime` | Partial. Renderer path behavior exists; compare inherited sound config and exact OnBroken semantics. |
| `DamageSpriteComponent` | `rendererPath`, `useEntityHealth`, `strictThresholds`, `intactSprite`, `stages[]` (ratio, sprite, native Particle, offset) | `PVZDamageSpriteComponentRuntime` | Partial. Port stage particle is only a generic Component placeholder; native Particle spawning/pooling is not implemented. |
| `HealWhileChewingComponent` | `healthPerSecond` | `PVZHealWhileChewingComponentRuntime` | Partial. Accumulator exists. Native call path and the counterintuitive Recover arithmetic must remain evidence-based. |

## AnimComponent and MovementComponent recovered behavior

Native declaration at TypeDefIndex 14271:

- private `Animator anim` at offset `0x18`;
- `Vector2 accumulatedRootMotionDelta` at offset `0x20`;
- constant shoot trigger name `"shoot"`.

Recovered method evidence:

- `InitComponent` RVA `0x3F0AB34` resolves an Animator from the owning entity's Unity object, stores it in `anim`, and registers notice type value `3`.
- `OnAnimMove(Vector2)` RVA `0x3F0ABE4` adds incoming movement delta to `accumulatedRootMotionDelta`.
- `OnFixedUpdate(float)` RVA `0x3F0ABF8` compares the squared magnitude of the accumulated delta with a native static threshold (loaded from `0xCF3800`), and only enters the movement path when the comparison passes. It resolves the entity's `MovementComponent`, calls `Move(Vector2)` (RVA `0x3F0ACF0`), then clears the accumulated delta by writing `Rigidbody2D.position` back to the entity's current transform position. This is root-motion-to-entity movement, not merely an animation trigger.
- `MovementComponent` is a concrete-independent abstract/base runtime component with serialized `Rigidbody2D rb`, `Vector2 velocity`, and `Vector2 acceleration`; `CanMove` is a runtime property. Its `Move(Vector2)` first checks `CanMove` and a non-null Rigidbody2D, then reads `rb.position`, adds the supplied delta, and writes the new position. The called methods are Unity `Rigidbody2D.get_position` (RVA `0x49CE940`) and `set_position` (RVA `0x49CE9D0`).
- `OnFixedUpdate` threshold comparison is `sqrMagnitude >= threshold`; preserve the native squared-distance threshold rather than interpreting it as a linear distance or guessing a unit.
- `HandleNotice(NoticeType)` RVA `0x3F0AB90` checks the stored Animator and calls its string-trigger overload with the static shoot-trigger string. The dump's `NoticeType` enum identifies value `3` as `StartShoot`, so this registration drives the `"shoot"` Animator trigger.

Implementation consequence: `PVZAnimComponentRuntime` is now an explicit adapter with Animator binding, a StartShoot notice entry point, and accumulated root-motion state. The entry point is not yet registered with the native entity event bus. It must be attached before serialized entity components, as required by `CreateRunTimeData`; the profile initializer enforces this ordering.

## AnimComponent port adapter status

A dedicated `PVZAnimComponentRuntime` adapter now represents the recovered behaviors that can be implemented without guessing missing native data:

- Resolves an Animator from the owning entity hierarchy during attachment.
- Exposes an explicit callback for accumulated `OnAnimMove(Vector2)` deltas.
- Handles native notice value `3` as `StartShoot` and invokes the exact `"shoot"` Animator trigger.
- Delegates root-motion displacement to the attached `PVZMovementComponentRuntime` after the configured squared-magnitude threshold is met, then clears the accumulator.

The native threshold loaded from static address `0xCF3800` is still unresolved. The adapter therefore has no fabricated default: `ConfigureRootMotionSquaredThreshold` must receive a verified value before root-motion dispatch is active. The current integration tests validate threshold gating and movement delegation with an injected threshold; they do not establish the original game's numeric threshold or full animation-notice dispatcher integration.

## MovementComponent recovered declaration and behavior

Native declaration at TypeDefIndex 14293:

- serialized `Rigidbody2D rb`;
- runtime `CanMove` property (backing field at offset `0x20`);
- serialized `Vector2 velocity` (offset `0x24`);
- serialized `Vector2 acceleration` (offset `0x2C`).

Recovered `Move(Vector2)` at RVA `0x3F0ACF0` returns without movement when `CanMove` is false or `rb` is null. Otherwise it reads `rb.position`, adds the supplied vector, and writes the result back to `rb.position`. The Rigidbody2D property accessors are `get_position` RVA `0x49CE940` and `set_position` RVA `0x49CE9D0`.

Recovered `OnFixedUpdate(float dt)` at RVA `0x3F1274C`:

- If `CanMove` is true, calculate `velocity = velocity + acceleration * dt`, store the new velocity, assign it to `Rigidbody2D.velocity`, then call `UpdateGridPosition()`.
- If `CanMove` is false, the native branch assigns a shared zero Vector2 to the Rigidbody2D velocity and does not integrate the stored velocity.
- `InitComponent` at RVA `0x3F119C4` resolves a Rigidbody2D from the owning entity, sets it kinematic, sets gravity scale to zero, and enables simulation. It also initializes its velocity state.
- `Move(Vector2)` remains a separate direct position operation: it gates on `CanMove` and a non-null body, then adds the supplied delta to `Rigidbody2D.position`.

The port now dispatches fixed-step callbacks to attached runtime components in registration order and implements the recovered body setup and velocity integration. Native `UpdateGridPosition()` at RVA `0x3F12E6C` resolves the Rigidbody2D position, calls `GridManager.GetColumnFromX` (RVA `0x3EF85C4`) and `GetRowFromY` (RVA `0x3EF8668`), and writes the resulting coordinates into the owning `GameEntity.theColumn` / `theRow` fields (offsets `0x28` / `0x2C`). It also has a board-boundary branch involving `Board.ColumNum`, plant/zombie type checks, and `Board.TryLoseFromZombie` (RVA `0x3F02374`). The port now projects in-bounds positions through the already recovered `PVZGridSpatialLayout` when a board supplies it, both after `Move(Vector2)` and after the moving fixed-step branch. Out-of-board handling, including the zombie-loss path and board occupancy side effects, remains deliberately unimplemented until the full board adapter exists.

## Native component inventory

The dump identifies **27 concrete EntityComponent-derived types**, including subclasses inherited through the abstract `ArmorComponent` and `MovementComponent` intermediates. The abstract `EntityComponent`, `ArmorComponent`, and `MovementComponent` bases are not counted as concrete runtime types.

| Native concrete component | Port-side mapping status |
|---|---|
| AnimComponent | `PVZAnimComponentRuntime` | Partial adapter; threshold remains unresolved and notice dispatch is not yet connected to the native entity event bus. |
| ChomperComponent | Missing |
| DamageComponent | Missing |
| DamageSpriteComponent | Partial mapping exists |
| DropSunOnDamageComponent | Missing |
| DropSunOnExplosionComponent | Missing |
| EatComponent | Missing |
| EnermyDetectComponent | Missing |
| ExplodeOnChompComponent | Missing |
| ExplodeOnDamageComponent | Missing |
| ExplosionComponent | Missing |
| FirstArmorComponent | Partial mapping via `PVZFirstArmorComponentRuntime` |
| HealthComponent | Partial mapping exists |
| HealWhileChewingComponent | Partial mapping exists |
| LoonNutComponent | Missing; derives through MovementComponent |
| NewspaperRageComponent | Missing |
| PeaChomperComponent | Missing |
| PlantOnExplosionComponent | Missing |
| PoleVaultComponent | Missing |
| PotatoChomperComponent | Missing |
| PotatoMineComponent | Missing |
| ProduceComponent | Missing |
| ProximityFireRateComponent | Missing |
| SecondArmorComponent | Partial mapping via `PVZSecondArmorComponentRuntime` |
| ShootComponent | Missing |
| SuperChomperComponent | Missing |
| SuperShootingComponent | Missing |

## Conditional component evidence

Native declarations:

- `ConditionalPlantComponent` contains a SerializeReference `PlantComponentCondition condition` and SerializeReference `EntityComponent component`.
- `PlantComponentCondition` is abstract and exposes `IsMet(PlantEntity)`.
- The dump identifies `LevelCompletedCondition` with a serialized `Level level` field and `IsMet` at RVA `0x3EFEAD0`.

The `IsMet` body at RVA `0x3EFEAD0` obtains the level-progress context and calls `LevelManager.IsLevelCompleted(Level)` at RVA `0x3F47940`, passing the serialized `level`. This establishes delegation to the level manager's completion query; it does not establish an ordinal comparison such as current level >= configured level. The internals of `IsLevelCompleted` still need inspection before a port-side completion provider can claim behavioral parity.

## Asset/data blockers

- No original PlantDataAsset serialized assets are included in the disassembly archive.
- Concrete `SerializeReference` object payloads and real per-plant component configurations are therefore unavailable.
- Resource path strings found in the dump are not sufficient proof of `ResourcesManager.LoadPlant` path arguments.
- Do not invent PlantType component lists, prefab catalog entries, or default serialized values.

## ShootComponent native evidence and port status

`ShootComponent` remains **Missing** as a functional port-side adapter, but its native declaration and Android ARM64 method bodies have now been recovered. See [the focused ShootComponent evidence report](../docs/il2cpp-shoot-component-findings.md).

Verified declaration facts include the `shoot` Transform, `ProximityFireRateComponent` reference, sound and bullet type fields, damage/speed/interval/timer values, manual-cooldown flag, and secondary-shot bullet/damage fields. The native method bodies establish two notice values (`4` and `17`) dispatch to separate animation-shot paths, and `OnUpdate` manages a timer before notifying the owning entity. The focused report records the method RVAs and the observed instruction-level behavior.

This is sufficient to begin a data-backed adapter design, but not to claim complete shooting parity. The native bullet-construction helper at RVA `0x3F18998`, exact notice enum names, proximity-rate semantics, serialized per-plant values, and runtime notice-bus integration still require verification. Do not invent default cooldowns, bullet types, target-selection rules, or sound configuration. Keep the component marked partial/missing until those dependencies are mapped and tested.

## Next implementation sequence

1. Recover exact field declarations for every concrete native component and build explicit DTOs/adapters.
2. Recover `LevelCompletedCondition.IsMet` instructions before implementing the condition.
3. Add an ordered assembler contract: Anim first, unconditional components in source order, then satisfied conditional components in source order.
4. Keep all configuration conversion explicit and reject unsupported native component types rather than silently skipping them.
5. Add tests for independent instance creation, ordering, unsupported-type failure, condition evaluation, and rollback.
6. Integrate the assembler into inactive Prefab staging only after real serialized config data and concrete adapters exist.


## Board-boundary branch: additional native evidence

The ARM64 body of `MovementComponent.UpdateGridPosition` (RVA `0x3F12E6C`) confirms that the in-bounds-only port projection is not yet behaviorally equivalent:

- Native code writes `GetColumnFromX` directly to `GameEntity.theColumn` (offset `0x28`) before later boundary logic; it does not first call a board-sized `ContainsGrid` predicate.
- It conditionally computes/writes `theRow` (offset `0x2C`) through `GetRowFromY`. The branch includes a runtime type check against the plant entity type, so row-update ordering matters.
- The subsequent branch reads the current column and Board column-count field (loaded from Board offset `0x5C`). Negative-column and right-edge paths are distinct.
- On the negative-column path, native code checks for `ZombieEntity`, calls `Board.TryLoseFromZombie(ZombieEntity)` (RVA `0x3F02374`), and branches on its boolean result. The right-edge path compares against the board column count and follows a separate cleanup/removal path.
- `TryLoseFromZombie` is not a simple immediate game-over setter: it checks board/game state and zombie state, changes a zombie state value, and invokes additional board/level/gameplay methods. It needs a board/gameplay adapter, not a generic `IsDead` or `GameOver` flag.

The current `PVZGridSpatialLayout.TryGetGridFromPosition` rejects out-of-range coordinates and `PVZGameEntityRuntimeHost.TryUpdateGridPosition` therefore leaves the previous cell unchanged. This is a deliberate safety boundary, but it is not native parity. Do not mark movement/grid synchronization complete until raw coordinate writes, plant/zombie-specific branch order, right-edge handling, and zombie-loss behavior have dedicated tests and a board adapter.

The disassembly package has method instructions but not the original binary data section needed to resolve the AnimComponent threshold loaded from static address `0xCF3800`. The threshold remains unknown; no numeric default should be inferred from the address alone.


## Boundary disassembly audit: instruction order and field-offset correction

A second instruction-by-instruction pass over `MovementComponent.UpdateGridPosition` (RVA `0x3F12E6C`) refines the earlier summary:

1. The method reads the current Rigidbody2D position and calls `GridManager.GetColumnFromX` (RVA `0x3EF85C4`).
2. It stores the returned column immediately into the owning GameEntity field at offset `0x28`. This happens before the later edge checks.
3. The row path is conditional. The native code compares the entity's runtime type against a cached type object before deciding whether to skip or execute the `GetRowFromY` call (RVA `0x3EF8668`); when executed, the returned row is stored at GameEntity offset `0x2C`.
4. The subsequent logic tests the newly stored column. A negative column enters a distinct path. For the matching zombie runtime type, it resolves the zombie's Board reference and calls `Board.TryLoseFromZombie` (RVA `0x3F02374`). A true return branches to the method's early return; otherwise execution proceeds to the entity-removal path.
5. The nonnegative path compares the column with a value obtained through a separate call/field path and may also branch to entity removal. The receiver and semantics of that comparison value must be resolved before implementing it as a board column count.

Important correction to the previous prose: the instruction `ldr w0, [x20, #0x5C]` is an offset from the runtime object held in register `x20`; it is not proof of `Board.columnNum` at offset `0x5C`. The IL2CPP declaration dump places `Board.columnNum` at offset `0x154`, while `GridManager` has a different field at offset `0x5C` (`yBottomThreshold`). Register provenance and the alternate call result must be resolved before assigning a semantic name to the loaded value. The earlier statement that the Board column count itself was loaded from Board offset `0x5C` is therefore withdrawn.

`Board.TryLoseFromZombie` (RVA `0x3F02374`) also has meaningful guards and side effects, not a simple boolean game-over toggle. The observed body checks a cached/global state, a Board boolean at offset `0x98`, a non-null zombie, the zombie threat predicate (RVA `0x3F20EA4`), and a zombie integer state at offset `0x38`. It then checks a Board state integer at offset `0x80`; on the matching branch it writes state value `5` and invokes further zombie, board, level/gameplay, and UI-related methods. The exact semantic names and full side-effect contract of those state fields/calls remain to be recovered. Do not encode these numeric states as port enums until their declarations and call targets are verified.

Implementation remains intentionally blocked on the complete Board/zombie adapter contract. In particular, do not use `PVZGridSpatialLayout.ContainsGrid` as a substitute for the native sequence: the native column write can precede boundary handling, and the row update is conditional. Add raw-coordinate projection and a dedicated board policy only after the type-check and comparison-value provenance are resolved.


### Resolved right-edge comparison getter

The branch at `UpdateGridPosition` RVA `0x3F12FDC` calls `Board.get_ColumNum()` (RVA `0x3EFFB58`) on the branch where the preceding predicate is true. The getter body loads the Board's object at offset `0x20` and dispatches the column-count query through that object. The alternate branch reads a 32-bit value at offset `0x5C` from its own receiver. Therefore:

- The native method name `Board.get_ColumNum` is confirmed for the primary comparison branch.
- The alternate receiver/field at offset `0x5C` is still not identified; it must not be described as `Board.columnNum`.
- The Board dump separately declares a public `columnNum` field at offset `0x154`; the getter's actual dispatch path means the port should call a board/config adapter rather than hard-code either offset.

This resolves the getter name but not the preceding predicate's meaning or the alternate branch's receiver type. Right-edge handling remains unimplemented until those are established.


## Follow-up: resolved boundary predicate and raw coordinate projection

The ARM64 call at `UpdateGridPosition` RVA `0x3F12FDC` targets UnityEngine.Object.op_Inequality (RVA `0x49833F0`), not an unknown Board predicate. It tests whether the entity's Board reference at `GameEntity + 0x20` is non-null:

- If Board is non-null, the method calls `Board.get_ColumNum()` (RVA `0x3EFFB58`).
- If Board is null, it uses the fallback integer at `GridManager + 0x5C`. The GridManager dump identifies offset `0x5C` as `yBottomThreshold`; despite the odd name/type path, this is the exact fallback operand observed in the native branch and should not be renamed to a column count without further proof.
- The resulting integer is compared with the entity's current column. Native `b.le` returns early when `column <= operand`; the removal branch is taken only when `column > operand`. Preserve this exact inclusive comparison.

The earlier uncertainty about the right-edge branch's predicate is resolved: it is a Unity object null check on the owning entity's Board reference. The null-Board fallback's semantic meaning remains uncertain.

The negative-column path's runtime type check uses the cached ZombieEntity type. When the entity is a ZombieEntity, native code invokes `Board.TryLoseFromZombie`; a true result returns early, while false continues to entity removal. This method's guards include Board boolean offset `0x98`, zombie `IsThreat` (RVA `0x3F20EA4`), and zombie state at offset `0x38`. The Board state at offset `0x80` is set to `5` only on a later guarded branch. Those fields are not yet represented as named port state.

The port now exposes `PVZGridSpatialLayout.TryGetRawGridFromPosition`, which computes signed floor-based coordinates without applying board bounds, while retaining `TryGetGridFromPosition` as the in-bounds convenience API. Tests cover a negative column and a right-edge column. This is a projection primitive only: MovementComponent still does not publish raw out-of-board coordinates or execute Board removal/loss policy until a Board adapter is implemented.


## Board.TryLoseFromZombie: recovered semantic field names

A field-layout cross-check against the exact `NewPVZ.Board` and base `GameEntity` declarations resolves the important offsets used by `Board.TryLoseFromZombie` (RVA `0x3F02374`):

- `Board + 0x98` is `isExiting`; the method returns false when it is true.
- `ZombieEntity + 0x38` is the inherited `GameEntity.team` field. `Team.AI = 1`; the method requires this value.
- `ZombieEntity.get_IsThreat()` (RVA `0x3F20EA4`) returns false immediately when inherited `GameEntity.dying` at `+0x68` is true or `ZombieEntity.HasLostHead` at `+0xEE` is true. Otherwise it delegates to another helper at RVA `0x497FCE8`, whose full semantic contract is not yet resolved.
- `Board + 0x80` is `BoardStatus`: `InGame = 2`, `Defeat = 5`. When the prior guards pass and status is InGame, the method writes Defeat and executes additional board/UI/level side effects. If status is already Defeat, the final comparison also returns true. Other statuses return false.

Thus the observed return contract is: reject exiting boards, null/non-threatening/non-AI zombies; return true when the board is already in Defeat or when the guarded InGame-to-Defeat path succeeds; otherwise false. The transition path contains further null-guarded calls and side effects (including a board-level entity action, gameplay/UI callbacks, and a coroutine/tween path) and must not be replaced with a bare host `NotifyDeath` or a generic game-over flag.

The port now declares `PVZEntityTeam.Player = 0` and `PVZEntityTeam.AI = 1` on `PVZGameEntityRuntimeHost`, exposing the verified inherited team field for later Board policy integration. This is data parity only; `TryLoseFromZombie` and its side effects remain unimplemented.


## Board loss-policy adapter boundary

The port now declares `PVZBoardStatus` with the recovered native values and a `PVZBoardRuntimeHost.TryLoseFromZombie` policy adapter. It applies the verified guards in order: Board is not exiting; zombie exists; zombie is threatening; zombie team is AI; then an InGame board transitions to Defeat. An already-Defeat board returns true, while other statuses return false.

`ZombieEntity.get_IsThreat` (RVA `0x3F20EA4`) is now represented as two verified guards (`GameEntity.dying` and `ZombieEntity.HasLostHead`) followed by an injected `ThreatPredicate` for the still-unresolved native helper at RVA `0x497FCE8`. If no predicate is supplied, the port conservatively reports no threat.

The Board adapter emits `DefeatTransitionRequested` after writing Defeat. This is an explicit seam for the native board/UI/gameplay side effects; it does not claim those side effects have been implemented. EditMode coverage exercises exiting, team, threat, lost-head, InGame transition, already-Defeat, and other BoardStatus branches.


## Movement-to-Board boundary integration

`PVZGameEntityRuntimeHost.TryProcessRawGridPosition` consumes the raw signed grid projection. It publishes the column first, updates the row by default, and suppresses the row write only when the injected `RowUpdateSuppressedPredicate` matches. This mirrors the recovered control-flow shape while keeping the unresolved cached runtime type explicit.

For negative columns, a zombie attached to a Board is offered to `Board.TryLoseFromZombie`; a true result preserves the zombie and returns early. A false result, a non-zombie, or a missing Board proceeds to entity removal. For the right edge, removal occurs only when column is greater than the configured Board boundary. A missing-Board fallback is used only when explicitly supplied; the native fallback operand remains unresolved.

Movement invokes this raw-coordinate path after direct Move and fixed-step synchronization. Boundary tests now cover default row projection, injected row suppression, non-threat zombie removal, exiting-Board rejection, already-defeated Board preservation, threat-AI defeat transition, non-zombie left removal, inclusive right-boundary comparison, and explicit null-Board fallback. The exact cached row-suppression type and null-Board fallback source remain open reverse-engineering items.


## Direct Movement boundary path correction

The direct `PVZMovementComponentRuntime.TryMove` path now invokes `TryProcessRawGridPosition`, matching the fixed-step path. Previously, direct Move still called the valid-cell-only `TryUpdateGridPosition`, which rejected negative columns before the Board policy could run. A regression test now drives a direct move across the left boundary and asserts that the raw column is published and the non-zombie entity is removed by policy.


## ShootComponent: recovered fields and native firing paths

The IL2CPP dump and ARM64 disassembly artifact from native-analysis run 16 now provide direct evidence for the original `ShootComponent` (TypeDefIndex 14308). Its instance layout is:

- `shoot` (`Transform`, +0x18): firing transform; `get_Shoot` at RVA `0x3F1841C` returns this field.
- `proximity` (`ProximityFireRateComponent`, +0x20).
- `shootSound` (`SoundType`, +0x28).
- `bulletType` (`BulletType`, +0x2C).
- `shootDamage` (float, +0x30).
- `speedMultiplier` (float, +0x34).
- `shootInterval` (float, +0x38).
- `shootTimer` (float, +0x3C).
- `bulletSpeed` (float, +0x40).
- `manualCooldown` (bool, +0x44).
- `bulletType2` (`BulletType`, +0x48).
- `damageMultiplier` (float, +0x4C).

Recovered method RVAs: `InitComponent` `0x3F18464`; `OnUpdate` `0x3F18548`; `HandleNotice` `0x3F185DC`; `AnimShoot` `0x3F185F8`; `AnimShoot2` `0x3F187C4`; constructor `0x3F18C24`.

The native control-flow evidence establishes:

- `InitComponent` registers notice values 4 and 17 through the base component notice-registration path.
- `HandleNotice` dispatches notice 4 to `AnimShoot`, notice 17 to `AnimShoot2`, and returns for other values.
- `OnUpdate` skips timer work when `manualCooldown` is true. Otherwise it uses the proximity component's fire-rate value when available, or the component's speed multiplier fallback, to decrement `shootTimer`. When the timer reaches/passes zero it clamps/reloads the timer and emits notice value 2 through the native entity notice path.
- `AnimShoot` reads `bulletType`; `AnimShoot2` reads `bulletType2`. Both obtain the board/row and firing position from the owning entity/context and call `EntityManager.CreateBullet(Board, BulletType, int, Vector3)` at RVA `0x3F18998`.
- After successful bullet creation, the two paths assign damage using `shootDamage` or `shootDamage * damageMultiplier`, then apply speed-related values from `bulletSpeed` and the referenced board/game configuration. The two paths are similar but not interchangeable because their bullet-type and damage handling differ.
- The constructor's observed defaults include `shootSound = 6`, `shootInterval = 1.5`, `bulletSpeed = 6.0`, and `damageMultiplier = 1.0`. These are native constructor defaults, not a substitute for plant-specific serialized component configuration.

This evidence is sufficient to design a field/configuration model and separate notice-to-projectile paths. It is not yet sufficient to claim complete parity: the exact semantic names and full behavior of all indirect helpers, target selection, sound playback, projectile lifetime/collision, and plant-specific serialized values still require separate tracing. Do not hardcode generic target selection or infer every plant's firing configuration from constructor defaults.
