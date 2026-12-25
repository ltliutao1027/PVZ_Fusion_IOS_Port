# IL2CPP DamageSprite and legacy particle-pool findings

Source: Release `v0.1`, Android ARM64 `libil2cpp.so` + matching global metadata, analyzed by IL2CPP structure analysis Run #4 (2026-12-25). The machine code is Android evidence, not an iOS binary.

## Confirmed call path

- `DamageSpriteComponent.ApplyHealth(float,float)`: RVA `0x3F0B380`.
- On a qualifying downward threshold transition, with a non-null stage particle and valid Visual/Board context, it prepares a position and calls:
  `ParticleManager.CreateParticle(Board, ParticleType, int theRow, Vector3 position)`
  at RVA `0x3EF BEC0` (numeric RVA: `0x3efbec0`).
- The call instruction is at `0x3F0B690`, a direct ARM64 `BL` to `0x3efbec0`.
- The arguments are prepared immediately before the call: board in x0, particle type in x1, row in w2, and position components in v0-v2. This is consistent with the recovered managed signature.
- The helper called at `0x498E1B8` immediately before the board-particle call participates in preparing/instantiating the stage particle object; its exact managed identity still needs resolution.

## Which particle system is used?

The `ParticleManager.CreateParticle(Board,...)` method is the legacy Board-scoped route, not the newer lease/generation-based `ParticleManager` implementation.

Evidence:
- `Board.particlePoolManager` is at field offset `0x70`.
- `ParticlePoolManager` fields:
  - `board`: `0x10`
  - `pools: Dictionary<ParticleType,ObjectPool<Particle>>`: `0x18`
  - `IsDisposed`: `0x20`
- `ParticleManager.CreateParticle(Board,...)` checks the Board-associated pool manager and disposed state, resolves the pool for the requested `ParticleType`, borrows/gets a particle, and initializes board/particle state before returning it.
- `ParticlePoolManager` methods and RVAs:
  - `CreateParticle(ParticleType)`: `0x3EFC664`
  - `GetParticle(Particle)`: `0x3EFC830`
  - `ReleaseParticle(Particle)`: `0x3EFC870`
  - `DestroyParticle(Particle)`: `0x3EFC938`
  - `Dispose()`: `0x3EFCA28`

## Legacy Particle object layout and lifecycle evidence

Fields:
- `particleType`: `0x20`
- `particle` (`ParticleSystem`): `0x28`
- `board`: `0x30`
- `pool` (`ObjectPool<Particle>`): `0x38`
- `theRow`: `0x40`
- `IsReleased`: `0x44`
- `rowSortingGroup`: `0x48`

Lifecycle:
- `Die()` at `0x3F23864` checks release state and routes the object back through its pool when possible; otherwise it follows the non-pooled destruction path.
- `ResetForPool()` at `0x3F23980` calls `StopAndClear()` (`0x3F23430`) and restores the released flag.
- `ReleaseParticle(Particle)` performs the particle reset/release callback path and deactivates the object.
- `Dispose()` marks the pool manager disposed, walks pooled objects, destroys them, and disposes the associated pools/collections.

## DamageSprite behavior established by the machine code

- `ApplyHealth` reads `DamageSpriteStage[]`, compares the health ratio with stage thresholds, and updates `currentThreshold`.
- The particle path is gated by a downward threshold transition (damage progression), non-null particle stage data, and valid Visual/Board references.
- The stage particle's offset contributes to the position passed to the Board particle creation method.
- Recovery does not take the same downward-transition particle branch.
- `InitComponent` resolves the configured renderer and, when entity-health mode is enabled, subscribes the health-notice path before refreshing the sprite.

## Remaining work before runtime implementation

1. Resolve the helper at `0x498E1B8` and the remaining position/transform helper calls to distinguish authored stage particle instantiation from pooled effect playback.
2. Inspect `ParticlePoolManager.CreateParticle` and the full Board initialization/destruction methods to document pool creation and ownership precisely.
3. Inspect `Particle.InitData`, `Play`, `OnUpdate`, `Die`, and `ResetForPool` end-to-end, including the ParticleSystem reset and sorting-layer behavior.
4. Only then implement the legacy particle adapter. Do not substitute the newer lease/generation manager or a generic Unity ParticleSystem implementation for this path.

## Provenance and limits

- This report is derived from the successful Run #4 artifact `pvz-il2cpp-structure-report` (artifact ID `17847226430`).
- Run #4 decoded 214 target methods and produced a 1.2 MB native disassembly report.
- This validates parsing and ARM64 decoding. It does not prove iOS ABI compatibility, reproduce Unity scene/prefab references, or constitute a Unity runtime test.
