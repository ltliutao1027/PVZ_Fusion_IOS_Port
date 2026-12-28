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

- The candidate scan uses Unity `Behaviour.get_isActiveAndEnabled` (RVA `0x497FCE8`), `Component.get_transform` (`0x4980798`), and `Transform.get_position` (`0x498CC50`). The board helper RVA `0x3EF8908` is identified in `dump.cs` as `Board.GetPositionFromGrid(int theColumn, int theRow) -> Vector3`; it is called with two integer coordinates and an output buffer.
- The final arithmetic reads the three serialized proximity fields from offsets `0x18`, `0x1C`, and `0x20`, performs subtraction/division, clamps a normalized intermediate into the inclusive range [0, 1], applies lower/upper bounds to the fastest-interval operand, blends two interval operands, and returns the base interval divided by that blended interval.
- The final instruction sequence therefore confirms a bounded interpolation and reciprocal interval ratio, not a direct constant multiplier. The semantic identity of the vector component feeding the interpolation and the precise helper outputs remain unresolved; no port formula should be shipped until those are mapped.

### Implementation boundary after this pass

The scan now proves the candidate policy: active/enabled, not dying, same board, opposing team, and same row. The remaining uncertainty is the exact spatial quantity used by the interpolation and the relationship between the selected target and the mine-side coordinate. The next native pass should follow the Board.GetPositionFromGrid result through the vector arithmetic and confirm the precise interpolation input and boundary behavior.
