# ShootComponent native evidence findings

## Evidence source and confidence

- Source: original Android ARM64 `libil2cpp.so` and matching `global-metadata.dat` extracted from release `v0.1`.
- Workflow: focused gameplay and plant runtime IL2CPP disassembly, run 15; successful.
- Artifact: `pvz-gameplay-plant-runtime-native-disassembly`.
- Evidence files: `work/il2cpp-dump/dump.cs`, `camera-pointer-native-disassembly.txt`, and the generated combat-core inventory.
- Addresses below are Android ARM64 RVAs. They are evidence for the original Android build, not iOS native addresses.

## Native type and exact fields

Declaration: `NewPVZ.ShootComponent : EntityComponent`, TypeDefIndex `14308`.

| Field | Native type | Offset |
|---|---|---:|
| `shoot` | `Transform` | `0x18` |
| `proximity` | `ProximityFireRateComponent` | `0x20` |
| `shootSound` | `SoundType` | `0x28` |
| `bulletType` | `BulletType` | `0x2C` |
| `shootDamage` | `float` | `0x30` |
| `speedMultiplier` | `float` | `0x34` |
| `shootInterval` | `float` | `0x38` |
| `shootTimer` | `float` | `0x3C` |
| `bulletSpeed` | `float` | `0x40` |
| `manualCooldown` | `bool` | `0x44` |
| `bulletType2` | `BulletType` | `0x48` |
| `damageMultiplier` | `float` | `0x4C` |

The offsets and field types come directly from the IL2CPP declaration dump. They do not supply per-plant serialized values.

## Native method inventory

| Method | RVA |
|---|---:|
| `get_Shoot()` | `0x3F1841C` |
| `get_Name()` | `0x3F18424` |
| `InitComponent()` | `0x3F18464` |
| `OnUpdate(float dt)` | `0x3F18548` |
| `HandleNotice(NoticeType)` | `0x3F185DC` |
| `AnimShoot()` | `0x3F185F8` |
| `AnimShoot2()` | `0x3F187C4` |
| constructor | `0x3F18C24` |

## Behavior directly visible in ARM64 instructions

### Initialization

`InitComponent` registers two notice values, `4` and `17`, through the inherited component/entity registration path. It resolves and stores a Transform in `shoot`, resolves a `ProximityFireRateComponent` into `proximity`, copies a float from the proximity component into `speedMultiplier`, and initializes `shootTimer`. The initialization path branches on `manualCooldown`; the non-manual path reads a static float and calls a native helper before scaling by `shootInterval`.

The static float's gameplay meaning and the exact helper semantics are not named by the declaration dump. Do not replace them with a guessed constant or guessed random range.

### Update and cooldown

`OnUpdate(dt)` returns early when `manualCooldown` is true. Otherwise it chooses a rate input based on whether `proximity` is present, subtracts a rate-scaled `dt` from `shootTimer`, and tests the result against zero. When the timer reaches its trigger branch, the code restores/adjusts the timer using `shootInterval` and the proximity state, then invokes the owning entity's notice method with raw notice value `2`.

The raw value `2` is an instruction-level observation; its symbolic enum name is not established here. The exact semantics of the proximity component method at RVA `0x3F17C04` still need a dedicated disassembly pass.

### Notice dispatch

`HandleNotice` compares its argument with raw value `17` and branches to `AnimShoot2`; it compares with raw value `4` and branches to `AnimShoot`. Other values return without action.

This is direct evidence for the two dispatch values and separate shot paths. The symbolic `NoticeType` enum names should be recovered before exposing named public API constants in the port.

### Primary and secondary shot paths

Both `AnimShoot` and `AnimShoot2` use the stored `shoot` Transform and check required references before proceeding. They call a shared native helper at RVA `0x3F18998`, passing a transform-related value and shot configuration values. The primary path reads `bulletType` (`0x2C`) and `shootDamage` (`0x30`); the secondary path reads `bulletType2` (`0x48`) and `shootDamage` multiplied by `damageMultiplier` (`0x4C`). The resulting projectile receives the calculated damage and a speed value derived from `bulletSpeed` (`0x40`) and component/entity data.

The shared helper's full body has not yet been decoded, so the exact projectile factory, target acquisition, spawn transform, and all side effects are not claimed as recovered.

## Related declared types

The combat-core inventory also recovered `Shooter` with `Tick`, `FixedUpdate`, `OnShoot`, `PublicShoot1`, `AnimShoot`, `AnimShoot2`, `Shoot1`, `Shoot2`, `GetBulletType`, and `GetBulletMoveWay`. `Bullet` exposes movement, collision, hit, throw, damage, and target-related methods. Signature references between these types are not proof that `ShootComponent` calls `Shooter`; keep the two mechanisms distinct until call-site evidence connects them.

## Port implementation constraints

1. Preserve every recovered field as explicitly configured data; do not invent serialized defaults.
2. Model raw notice values separately until enum names are proven.
3. Keep primary and secondary shot paths separate; the secondary damage multiplier is explicitly evidenced.
4. Do not claim cooldown parity until `ProximityFireRateComponent` and the helper at `0x3F17C04` are analyzed.
5. Do not claim projectile creation parity until helper RVA `0x3F18998` is disassembled and its dependencies are mapped.
6. The port entity host now exposes variable-step `OnUpdate(dt)` and raw notice dispatch, with component-scoped subscriptions, stable snapshots, and detach-safe iteration. This is a port-side contract; native event-bridge parity remains a separate task.
7. The original serialized PlantDataAsset component configurations are still unavailable; actual values for each plant remain unknown.

## Next evidence and implementation steps

1. Extend focused disassembly to include helper RVAs `0x3F18998` and `0x3F17C04`, plus the relevant `ProximityFireRateComponent` methods.
2. Recover symbolic names for notice values `2`, `4`, and `17` from the enum dump.
3. Recover the bullet creation and spawn dependency chain before writing the port-side projectile adapter.
4. Trace the remaining helper calls in `GetCooldownRate` and recover the target-selection and interpolation data flow before implementing its runtime adapter.
5. Implement `PVZShootComponentRuntime` only after the above contracts and serialized configuration source are explicit.


## Follow-up: symbolic notice values and proximity-rate dependency

The matching metadata dump resolves the raw notice values used above. The exact `NewPVZ.NoticeType` enum (TypeDefIndex 14320) declares:

| Value | Symbol |
|---:|---|
| 2 | `ReadyToShoot` |
| 3 | `StartShoot` |
| 4 | `AnimShoot` |
| 17 | `AnimShoot2` |

Therefore the timer path in `ShootComponent.OnUpdate` sends `ReadyToShoot` (2); it does not directly call either projectile path. The component separately registers for `AnimShoot` (4) and `AnimShoot2` (17), which are delivered later through the native notice system. The animation/notice bridge between ReadyToShoot and the two animation notices must be preserved rather than collapsing all three values into one event.

The matching dump also gives the exact `ProximityFireRateComponent` (TypeDefIndex 14306) data layout:

| Field | Type | Offset |
|---|---|---:|
| `accelerationStartCells` | float | `0x18` |
| `fullSpeedCells` | float | `0x1C` |
| `fastestInterval` | float | `0x20` |
| `mine` | PotatoMineComponent | `0x28` |
| `target` | ZombieEntity | `0x30` |

Its `GetCooldownRate(float baseInterval)` implementation at RVA `0x3F17C04` performs a substantial target scan and distance/rate calculation. It examines candidate zombies, filters by board/row and threat-related predicates, and maintains a selected target; it is not a simple fixed multiplier. The precise interpolation semantics and every guard still require a dedicated focused pass before implementing this as a pure formula.

The native factory declaration is confirmed as:

`EntityManager.CreateBullet(Board board, BulletType bulletType, int theRow, Vector3 position) -> BulletEntity` (RVA `0x3F18998`).

This establishes the API and return type. Its body allocates/configures a pooled bullet, assigns board/position/row-related state, registers it with the board/entity lifecycle, and has multiple early exits. Do not treat this as a bare Instantiate call. Projectile pool acquisition/release, component attachment, and the complete post-create initialization chain remain separate implementation tasks.

## Corrected implementation boundary

The previous summary phrase that the two shot paths simply assign speed from `bulletSpeed` and board configuration was too broad. The instructions show several intermediate helpers, null checks, and virtual calls; only the direct field reads and explicit data flow should be encoded until those helpers are mapped. Keep `shootSound`, sound playback, target acquisition, and projectile speed behavior behind explicit unresolved interfaces rather than guessing them.

Before implementing the ShootComponent adapter, the port entity host needs both variable-step `OnUpdate(dt)` dispatch and notice dispatch, because it currently exposes only fixed-step dispatch. These must use a stable component snapshot and skip detached/removed components, matching the existing fixed-step safety pattern.


## Follow-up: focused ARM64 control-flow pass for GetCooldownRate

A direct disassembly of RVA `0x3F17C04` was performed against the matching original `libil2cpp.so` (ARM64). This pass narrows the candidate scan and rate calculation, but intentionally does not assign semantic names to unresolved helper calls.

### Candidate scan and guards

- The method initializes a floating-point comparison sentinel to positive infinity before entering the candidate iteration path.
- The iteration path walks a collection of candidate entity references and checks each candidate for null before reading its runtime class metadata.
- A runtime type/class compatibility check is performed before the candidate is considered further.
- A candidate state byte at object offset `0x68` is checked; nonzero candidates are skipped.
- A virtual/helper predicate is called on the candidate; a false result skips it.
- UnityEngine.Object equality/inequality is used to require the candidate's `board` reference to match the mine-side board reference; a different board skips the candidate.
- The candidate is a `GameEntity`/`ZombieEntity`: `GameEntity.team` is at `0x38`, `theRow` is at `0x2C`, and `dying` is at `0x68` in the declaration dump. The native branch skips candidates whose team matches the mine-side entity, and skips candidates whose row differs; therefore the surviving candidate must be on the opposing team and in the same row. The `dying` byte must be zero. This confirms a same-row/opposing-team filter, not a column comparison.
- A further candidate accessor is called and its floating-point result is compared against the current input/selection value. Only candidates passing the range comparisons are retained in the temporary selection collection.

### Spatial and rate calculation path

- The candidate scan uses Unity `Behaviour.get_isActiveAndEnabled` (RVA `0x497FCE8`), `Component.get_transform` (`0x4980798`), and `Transform.get_position` (`0x498CC50`). The board helper RVA `0x3EF8908` is identified in `dump.cs` as `Board.GetBoundsFromGrid(int theColumn, int theRow) -> Bounds` (not `GetPositionFromGrid`). It is called with the owning entity's column and row and an output buffer for the returned Bounds struct.
- The final arithmetic reads the three serialized proximity fields from offsets `0x18`, `0x1C`, and `0x20`, performs subtraction/division, clamps a normalized intermediate into the inclusive range [0, 1], applies lower/upper bounds to the fastest-interval operand, blends two interval operands, and returns the base interval divided by that blended interval.
- The final instruction sequence therefore confirms a bounded interpolation and reciprocal interval ratio, not a direct constant multiplier. The semantic identity of the vector component feeding the interpolation and the precise helper outputs remain unresolved; no port formula should be shipped until those are mapped.

### Implementation boundary after this pass

The scan now proves the candidate policy: active/enabled, not dying, same board, opposing team, and same row. The remaining uncertainty is the exact spatial quantity used by the interpolation and the relationship between the selected target and the mine-side coordinate. The next native pass should follow the Board.GetBoundsFromGrid result through the Bounds struct arithmetic and confirm the precise interpolation input and boundary behavior.


## Follow-up: InitComponent and ReadyToShoot notice behavior

The focused disassembly also covers `InitComponent` (RVA `0x3F17B98`) and `HandleNotice` (RVA `0x3F18070`):

- `InitComponent` resolves the owning entity's `PotatoMineComponent` and stores it in the private `mine` field at `0x28`, then registers this component for raw notice value `2` (`ReadyToShoot`).
- `HandleNotice` reads the cached `target` reference at `0x30`. It first invokes the native target/mine predicate helper at `0x49833F0`; if the predicate indicates the target is no longer eligible, it returns without emitting the firing notice.
- It then rejects a null target, a target whose `dying` byte (`GameEntity` offset `0x68`) is set, or a target whose Unity `Behaviour.isActiveAndEnabled` check (`0x497FCE8`) is false.
- Only after those checks does it call the owning entity's `Notice` method with raw value `3`, which the matching `NoticeType` declaration identifies as `StartShoot`.

This establishes the event chain more precisely: `ShootComponent` cooldown expiry emits `ReadyToShoot` (2); `ProximityFireRateComponent` receives that notice, validates its cached target against the mine and target lifecycle state, and emits `StartShoot` (3). A separate animation bridge is responsible for the later `AnimShoot` (4) or `AnimShoot2` (17) notices. Do not make `ReadyToShoot` directly instantiate a projectile.

The helper at RVA `0x3EF8908` was initially mislabeled in this document as `Board.GetPositionFromGrid`. The matching declaration dump identifies it as `Board.GetBoundsFromGrid(int theColumn, int theRow) -> Bounds`; the call passes the owner entity's `theColumn` and `theRow`. The earlier label is corrected above. The actual interpolation input is therefore derived from a grid-cell Bounds result, but the exact selected Bounds component and resulting distance interpretation still need to be followed through the ARM64 value flow.


## Follow-up: identify Unity object comparison helpers and Bounds output

The helper RVAs used by `GetCooldownRate` were cross-referenced against the matching UnityEngine declarations in `dump.cs` and directly disassembled:

- `0x49833F0` is `UnityEngine.Object.op_Inequality(Object x, Object y)`. In the candidate loop, the call compares the candidate's `board` reference (`ZombieEntity` inherits `GameEntity.board` at offset `0x20`) with the owning mine-side entity's board. A true inequality result skips the candidate. This is an explicit same-Board requirement.
- `0x49840D4` is `UnityEngine.Object.op_Equality(Object x, Object y)`. The initial call checks the owner-side Board reference against null; a null Board takes the early return path. The later pair of calls checks the selected target and mine-side object references before proceeding to the spatial calculation.
- `0x3EF8908` is `Board.GetBoundsFromGrid(int theColumn, int theRow) -> Bounds`. The call passes the owning entity's `theColumn` and `theRow`; it does not call `GetPositionFromGrid`.
- `0x4980798` and `0x498CC50` resolve to `Component.get_transform` and `Transform.get_position`, respectively. The candidate's world-space position is read after the same-row and opposing-team tests.

The returned `Bounds` is written through the ARM64 structure-return buffer. `GetCooldownRate` reads the float at return-structure byte offset `0x0C` (the Bounds `extents.x` member) and doubles it before using it in the interpolation arithmetic. This confirms that the grid-cell horizontal half-extent participates in the calculation. It does not, by itself, settle the meaning of the remaining floating-point register feeding the normalized interpolation; that register's complete provenance must be traced before publishing a final formula.

### Corrected certainty boundary

The following are now directly established: candidate is a live/enabled `ZombieEntity`, not dying, on the same Board, on the opposing Team, and in the same row; candidate world position is read; owner cell Bounds are retrieved; Bounds `extents.x` is used in the subsequent rate calculation. The exact target-list source/order, the meaning of the scalar compared with candidate world X, and the final interpolation numerator remain open. Do not label the chosen target as nearest or assume Euclidean distance until those are proven.


## Follow-up: forward-facing candidate filter in GetCooldownRate

A second instruction-by-instruction pass over RVA `0x3F17C04` confirms an additional candidate constraint in the scan loop:

- The owner-side world position is obtained from its Transform before candidate iteration. Its X component is retained in a callee-saved SIMD register.
- Each candidate that passes the board/team/row/lifecycle filters has its Transform and world position read.
- The code computes `candidate.position.x - owner.position.x` and skips the candidate when that delta is negative.
- Candidates that pass the nonnegative-X-delta check are appended to the temporary managed collection. The collection is processed in a separate subsequent phase.

This establishes a forward-facing horizontal half-plane filter in addition to the same-board, opposing-team, same-row, active/enabled, and not-dying filters. It does not yet prove which candidate is ultimately selected from the temporary collection, whether list order is preserved, or the final distance scalar used by the interpolation. In particular, do not describe the selection as nearest-target selection without evidence from the subsequent collection-processing phase.


## Follow-up: managed collection iteration identity

The generic helper calls around the candidate loop were resolved against `dump.cs`:

- RVA `0x368F1E4` is `List<object>.Enumerator.MoveNext`.
- RVA `0x368F1E0` is `List<object>.Enumerator.Dispose`.

The candidate traversal therefore uses the managed `List<object>` enumerator pattern rather than a direct array walk. The method initializes an enumerator, calls `MoveNext`, reads the current object, applies the entity filters, and repeats until enumeration ends; it then disposes the enumerator. The accepted candidate objects are appended to a separate temporary collection before a later processing phase.

This identifies the collection mechanism but not the semantic owner or ordering guarantee of the source list. Do not infer that it is a global zombie registry, board-local collection, or sorted by distance solely from the generic enumerator type. The source list's static-field owner and the later target-selection phase remain the next tracing targets.


## Follow-up: exact forward-target winner and distance register

A complete control-flow review of `GetCooldownRate` RVA `0x3F17C04..0x3F17FCC` resolves the previously open `s11` question:

- The owner Transform world position is retained in `v10`; its X component is `s10`.
- For each candidate passing type, lifecycle, active/enabled, same-Board, opposing-Team, and same-row checks, the candidate Transform world position is read.
- `fsub s12, s0, s10` computes `candidateWorldX - ownerWorldX`.
- Negative deltas are rejected (`b.lt`). Deltas greater than or equal to the current best are rejected (`b.pl` after `fcmp s12, s11`).
- `s11` is initialized to positive infinity before enumeration and, critically, updated to the accepted delta with `mov v0.16b, v12.16b` / `mov v11.16b, v0.16b` on the next loop pass. The selected object is stored in the component's `target` field, and the candidate is added to the temporary collection.

Therefore the winner is the valid same-row candidate with the smallest strictly nonnegative world-X delta: the nearest eligible target in the forward horizontal direction, measured only on X. This is not Euclidean distance. Equal-X candidates do not replace the first accepted candidate because the comparison rejects `delta >= currentBest`.

The subsequent code also enumerates the accepted temporary collection to find the winner; the `s11` update is the running minimum. The owner list's semantic source still needs independent confirmation. `Board` exposes `zombieArray` at offset `0x70`, but the native static-root address used by this method has not yet been conclusively mapped to that field, so do not equate the source list with `Board.zombieArray` yet.


## Correction and confirmation: candidate source is Board.zombies

The complete prologue and loop disassembly resolves the source collection identity. The owner Board is loaded from the mine component's owner entity (`owner` at component offset `0x10`, then Board at entity offset `0x20`). The method reads the list at `[ownerBoard + 0x38]` and calls its `GetEnumerator` helper at RVA `0x3AF9240`. In `Board` TypeDefIndex 14255, offset `0x38` is explicitly `List<GameEntity> zombies`. The enumerator's `MoveNext` is RVA `0x368F1E4`; its current value is checked against the `ZombieEntity` runtime type and then filtered.

Important correction to earlier notes: the accepted candidates are NOT accumulated into a second temporary collection. At RVA `0x3F17E74`, the code writes the current best candidate directly to the component's `target` field at offset `0x30`, then calls the IL2CPP reference write-barrier helper at `0x205CAD8`. The same-row forward-X scan maintains a running minimum and updates the cached target immediately. The enumerator is disposed at `0x3F17E9C`/`0x368F1E0` after the scan.

The exact source is therefore the owning Board's `zombies` list (`Board.zombies`, offset `0x38`), not an unresolved global zombie registry. Iteration order matters only for equal-X ties: because a candidate is accepted only when its nonnegative X delta is strictly less than the running minimum, the first eligible candidate at a tied minimum remains selected.


## Cooldown interpolation evidence: remaining caution

After the scan, the method checks the cached target and owner Board state, obtains the grid Bounds for the owner entity's column/row through `Board.GetBoundsFromGrid` RVA `0x3EF8908`, and uses `Bounds.extents.x * 2` as the horizontal cell width. The floating-point path uses `accelerationStartCells` and `fullSpeedCells` to form a clamped interpolation fraction from the selected forward X delta normalized by cell width. `fastestInterval` is bounded below by the native global minimum interval at RVA-backed static address `0xCF3F5C`; the chosen interval is bounded against the supplied base interval, then linearly interpolated. The final return is `baseInterval / effectiveInterval`.

The current static-address symbol/name for the global minimum interval has not yet been recovered from managed metadata, so the runtime implementation must expose this as an injected native-profile value rather than hardcode an assumed constant. The exact arithmetic sequence is visible at `0x3F17F44..0x3F17FA0`; preserve the native branch for `fullSpeedCells == accelerationStartCells` (fraction remains zero) and the native clamping behavior.


## Follow-up: direct CreateBullet and BulletEntity pool evidence (run 16)

The retained ARM64 disassembly artifact from focused workflow run 16 was inspected directly. It provides the following additional evidence:

### ShootComponent call sites

- `AnimShoot` (RVA `0x3F185F8`) and `AnimShoot2` (RVA `0x3F187C4`) each obtain the owner Board, bullet type, owner row, and the configured `shoot` Transform world position, then call `EntityManager.CreateBullet(Board, BulletType, int, Vector3)` at RVA `0x3F18998`.
- The primary path reads `bulletType` at `0x2C` and writes `shootDamage` at `0x30` into the created projectile's damage-related component.
- The secondary path reads `bulletType2` at `0x48`, computes `shootDamage * damageMultiplier` (`0x30 * 0x4C`), and writes that product into the corresponding damage-related component.
- Both paths then use the created `BulletEntity` and invoke an indirect launch/speed method. The velocity calculation reads `bulletSpeed` at `0x40` and two vector-like values from a runtime/configuration object. Until those runtime object fields and the indirect method slot are identified, the port must not invent a simple horizontal velocity formula.
- Both paths include null guards around the Board, shoot Transform, factory result, and a subsequent component lookup. Missing required references cause the shot path to return without continuing.

### EntityManager.CreateBullet

The method at RVA `0x3F18998` is not a direct `Instantiate` call. Its instruction flow:

1. Validates the requested Board and resolves the bullet-type-specific object-pool entry through a dictionary lookup.
2. Acquires a pooled object through a generic pool helper (the exact generic instantiation/helper symbol is not named in the retained declaration dump).
3. Configures the returned entity's transform/position and board ownership, applies the requested row, and runs the entity's runtime initialization path.
4. Adds the entity to the Board's managed entity collection, with a write barrier for the managed reference.
5. Has multiple early exits for missing Board, missing pool/configuration, or null pool result.

The dump declares `EntityManager.bulletPrefabs` as `Dictionary<BulletType, GameObject>` at offset `0x40`. The factory uses a separate pool/configuration path; do not assume that dictionary alone is the complete runtime pool.

### Distinguish the legacy BulletPoolManager

The same metadata dump contains a global-namespace `BulletPoolManager` (TypeDefIndex 2419), with:

- static `Instance`
- `Dictionary<BulletType, ObjectPool<Bullet>> pools`
- `Awake`, `CreateBullet`, `GetBullet`, `ReleaseBullet`, and `DestoryBullet`

However, the NewPVZ factory returns `BulletEntity` (TypeDefIndex 14270), whose own declaration has `ObjectPool<BulletEntity> pool` at offset `0x80`. The call site and factory evidence do not establish that NewPVZ.ShootComponent uses the legacy `BulletPoolManager`; these are distinct projectile systems until a direct call edge proves otherwise. Do not wire the NewPVZ shoot adapter to the legacy manager merely because the names are similar.

### NewPVZ.BulletEntity lifecycle contract recovered from metadata

- TypeDefIndex `14270`, inherits `GameEntity`.
- Fields include `bulletType` (`0x7C`), `pool` (`0x80`), `Rigidbody2D rb` (`0x88`), `applyDirectDamage` (`0x90`), `hitEffects` (`0x98`), `hitTargets` (`0xA0`), `hitCount` (`0xA8`), and `maxHitCount` (`0xAC`).
- Declared methods include `Awake` (`0x3F0A150`), `InitData` (`0x3F0A1A8`), `Launch(Vector2)` (`0x3F0A21C`), `Acceleration(Vector2)` (`0x3F0A284`), `OnDeath` (`0x3F0A2EC`), and `OnTriggerEnter2D` (`0x3F0A394`).

The metadata establishes the API and object relationships, not the full behavior of these methods. The next pass must disassemble `BulletEntity.Awake/InitData/Launch/OnDeath/OnTriggerEnter2D` and trace the pool's Get/Release call sites before implementing the port-side projectile lifecycle. In particular, the legacy `BulletPoolManager` and NewPVZ `BulletEntity.pool` must remain separate.


## Follow-up: BulletEntity native lifecycle and hit processing (run 18)

Focused workflow run 18 completed successfully and its `pvz-gameplay-plant-runtime-native-disassembly` artifact was inspected. The retained ARM64 instructions now establish the following behavior for NewPVZ `BulletEntity` (TypeDefIndex 14270):

### Initialization and motion fields

- `Awake` (RVA `0x3F0A150`) obtains a `Rigidbody2D` and stores it at `0x88`; it also initializes the base GameEntity/component relationship through the observed helper call.
- `InitData` (RVA `0x3F0A1A8`) calls `ResetHits` (RVA `0x3F0A1C0`) and clears the inherited dying flag at `0x68`.
- `ResetHits` clears `hitCount` at `0xA8`; if `hitTargets` at `0xA0` exists, it clears that set as well. This is important when a pooled projectile is reused.
- `Launch(Vector2)` (RVA `0x3F0A21C`) stores the supplied two-float vector at object offset `0x24`; `Acceleration(Vector2)` (RVA `0x3F0A284`) stores its vector at offset `0x2C`. Both access the cached rigidbody through a helper before writing the vector fields. The arguments are actual Vector2 values; do not substitute a scalar speed or infer a direction formula from these setters alone.

### Death and pool release

- `OnDeath` (RVA `0x3F0A2EC`) clears the hit-target set when present.
- It then reads the owning Board from inherited `GameEntity.board` (offset `0x20`) and calls the Board-side removal path with this entity. The call is visible at `0x3F0A360..0x3F0A368` (target RVA `0x3AF9C70`).
- Finally it reads the projectile's own `ObjectPool<BulletEntity>` field (offset `0x80`) and invokes the pool release path (target RVA `0x2DC6738`) when non-null.
- This is direct evidence that NewPVZ projectile cleanup is Board removal plus its own typed pool release. It is not a call to the global legacy `BulletPoolManager`.

### Collision and damage path

- `OnTriggerEnter2D(Collider2D)` (RVA `0x3F0A394`) first rejects collisions when the entity is dying (offset `0x68`), its current hit count (offset `0xA8`) has reached `maxHitCount` (offset `0xAC`), or its inherited owner/board/team checks fail.
- The collision target is resolved to a `GameEntity`. The method checks that the target is not dying, belongs to the same Board (both entities' Board references are at offset `0x20`), is on a different Team (offset `0x38`), and is not already in the projectile's `hitTargets` set. It also checks row compatibility using `theRow` at offset `0x2C`; the exact helper semantics for special-row cases still need a named managed-method mapping.
- If accepted, the target is added to `hitTargets`, `hitCount` increments, and the target damage routine is called at RVA `0x3EFDF10`. Thus repeated overlap with the same target is suppressed, and the configured maximum hit count is enforced.
- When `applyDirectDamage` (offset `0x90`) is enabled, an additional direct-damage helper path at RVA `0x3F0A7BC` is invoked with the collision/damage context. Keep this separate from the regular entity damage call until the helper's exact signature is mapped.
- Configured `hitEffects` (offset `0x98`) are iterated and invoked through a virtual effect method. The method also checks whether the hit limit has been reached and dispatches the virtual `OnHitLimitReached` path (RVA `0x3F0AA38`); the exact base behavior is the next target to inspect.

### Pool-system distinction confirmed

The metadata identifies the global `BulletPoolManager` (TypeDefIndex 2419) as `Dictionary<BulletType, ObjectPool<Bullet>>`, with methods operating on the legacy `Bullet` type. Its native methods at `0x243A900` and `0x243ACDC..0x243B1D8` are a separate legacy implementation. NewPVZ `BulletEntity` instead owns `ObjectPool<BulletEntity>` at `0x80`, and its own `OnDeath` releases through that field. Do not connect these systems together.

### Implementation implications and remaining evidence

The native lifecycle contract is now sufficiently clear to design a pooled bullet runtime around: reset hit state on acquisition; store velocity and acceleration as Vector2; enforce same-Board/opposing-Team/row-compatible target filtering; track unique hit targets and max hit count; dispatch regular damage, optional direct damage, and hit effects; remove from Board and release through the entity's own pool on death. However, the precise ShootComponent velocity calculation and `OnHitLimitReached` base behavior remain unresolved. Those must be recovered before implementing the full Shoot adapter; do not guess the launch vector or assume every projectile dies immediately at the hit limit.


### Follow-up: Shoot launch-vector construction and hit-limit override

A second pass over the same run-18 artifact also resolved more of the firing path:

- Both `AnimShoot` and `AnimShoot2` load a two-component vector from the runtime configuration object reached through the shoot component's owner/config reference (the vector is read at object offset `0x28`), multiply both components by `bulletSpeed` at ShootComponent offset `0x40`, and dispatch through the created `BulletEntity` virtual method table. The native sequence loads adjacent virtual slots at vtable offset `0x1C8` and performs an indirect branch through the selected slot. This confirms the launch input is a configured 2D vector scaled by bulletSpeed, not a hard-coded horizontal scalar. The precise semantic name of the configuration object's vector and which adjacent slot is the final dispatch still need a method-table cross-check before freezing the port API.
- `BulletEntity.OnHitLimitReached` (RVA `0x3F0AA38`) is a short trampoline to RVA `0x3F1F0F0`, passing a null second argument. It is therefore not safe to assume the base implementation directly destroys the projectile; the target method at `0x3F1F0F0` must be identified in the next disassembly pass.

This narrows the remaining uncertainty to the exact config-vector identity / virtual dispatch mapping and the shared hit-limit handler at `0x3F1F0F0`. Preserve the native two-component vector scaling in the future Shoot runtime and keep the dispatch injectable until the method table is confirmed.


### Follow-up: hit-limit behavior resolved through GameEntity.Die

The run-18 dump maps the `BulletEntity.OnHitLimitReached` trampoline target `0x3F1F0F0` to `GameEntity.Die()`. Its native body checks the inherited dying flag at `0x68`, returns if already dying, otherwise sets the flag and dispatches the virtual `OnDeath` slot. Therefore, when `BulletEntity.OnTriggerEnter2D` reaches its configured hit limit and invokes `OnHitLimitReached`, the base implementation enters the normal death path exactly once; BulletEntity then removes itself from its Board and releases its own pool object. The hit-limit lifecycle is now confirmed rather than assumed.
