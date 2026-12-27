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

## AnimComponent recovered behavior

Native declaration at TypeDefIndex 14271:

- private `Animator anim` at offset `0x18`;
- `Vector2 accumulatedRootMotionDelta` at offset `0x20`;
- constant shoot trigger name `"shoot"`.

Recovered method evidence:

- `InitComponent` RVA `0x3F0AB34` resolves an Animator from the owning entity's Unity object, stores it in `anim`, and registers notice type value `3`.
- `OnAnimMove(Vector2)` RVA `0x3F0ABE4` adds incoming movement delta to `accumulatedRootMotionDelta`.
- `OnFixedUpdate(float)` RVA `0x3F0ABF8` gates processing using a squared-distance comparison against a native threshold, resolves a movement component, passes the accumulated delta to `MovementComponent.Move(Vector2)` (RVA `0x3F0ACF0`), then clears the accumulated delta after the processing path. The movement method itself checks `CanMove` before applying movement through its Rigidbody2D. This is root-motion-to-entity movement, not merely an animation trigger.
- `HandleNotice(NoticeType)` RVA `0x3F0AB90` handles registered notices; do not assume every notice maps to the shoot trigger without recovering its branch conditions. `InitComponent` registers notice type value `3` through `RegisterNotice`.

Implementation consequence: a future `PVZAnimComponentRuntime` should be an explicit adapter with Animator binding, notice registration/dispatch integration, and accumulated root-motion state. Merely adding an Animator reference or calling `SetTrigger("shoot")` is not a complete reconstruction. It must be attached before the serialized entity components, as required by `CreateRunTimeData`.

## Native component inventory

The dump identifies **27 concrete EntityComponent-derived types**, including subclasses inherited through the abstract `ArmorComponent` and `MovementComponent` intermediates. The abstract `EntityComponent`, `ArmorComponent`, and `MovementComponent` bases are not counted as concrete runtime types.

| Native concrete component | Port-side mapping status |
|---|---|
| AnimComponent | Missing dedicated runtime adapter; must be attached first. |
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

## Next implementation sequence

1. Recover exact field declarations for every concrete native component and build explicit DTOs/adapters.
2. Recover `LevelCompletedCondition.IsMet` instructions before implementing the condition.
3. Add an ordered assembler contract: Anim first, unconditional components in source order, then satisfied conditional components in source order.
4. Keep all configuration conversion explicit and reject unsupported native component types rather than silently skipping them.
5. Add tests for independent instance creation, ordering, unsupported-type failure, condition evaluation, and rollback.
6. Integrate the assembler into inactive Prefab staging only after real serialized config data and concrete adapters exist.
