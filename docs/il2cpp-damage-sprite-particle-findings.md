# IL2CPP DamageSprite and legacy particle-pool findings

Source: Release `v0.1`, Android ARM64 `libil2cpp.so` + matching global metadata, analyzed by IL2CPP structure analysis Runs #4 and #5 (2026-12-25). The machine code is Android evidence, not an iOS binary.

## Confirmed call path

- `DamageSpriteComponent.ApplyHealth(float,float)`: RVA `0x3F0B380`.
- On a qualifying downward threshold transition, with a non-null stage particle and valid Visual/Board context, it prepares a position and calls:
  `ParticleManager.CreateParticle(Board, ParticleType, int theRow, Vector3 position)`
  at RVA `0x3EFBEC0`.
- The call instruction is at `0x3F0B690`, a direct ARM64 `BL` to `0x3efbec0`.
- The arguments are prepared immediately before the call: board in x0, particle type in x1, row in w2, and position components in v0-v2. This is consistent with the recovered managed signature.
- The helper at `0x498E1B8` is `UnityEngine.Transform.TransformPoint(Vector3)`. It transforms the stage's configured local particle offset through the Visual transform into the world-space position passed to `CreateParticle`; it is not an instantiation helper.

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

1. Complete the lifecycle pass for `Particle.InitData`, `Play`, `OnUpdate`, `Die`, and `ResetForPool`, including sorting and stop conditions.
2. Inspect the Board's complete pool-manager creation and destruction ownership path.
3. Resolve any remaining Unity helper targets only where they affect observable behavior.
4. Then implement the legacy particle adapter. Do not substitute the newer lease/generation manager or a generic Unity ParticleSystem implementation for this path.

## Provenance and limits

- This report is derived from the successful Run #4 artifact `pvz-il2cpp-structure-report` (artifact ID `17847226430`).
- Run #4 decoded 214 target methods and produced a 1.2 MB native disassembly report.
- This validates parsing and ARM64 decoding. It does not prove iOS ABI compatibility, reproduce Unity scene/prefab references, or constitute a Unity runtime test.

## Additional verified pool behavior

- `ParticlePoolManager.CreateParticle(ParticleType)` resolves the prefab associated with the requested type, instantiates/obtains a GameObject, attaches or initializes the legacy `Particle`, stores the particle type, and associates the Board reference.
- `GetParticle(Particle)` invokes the particle's pool-acquire callback and activates the GameObject.
- `ReleaseParticle(Particle)` clears the particle's board/renderer-side references as applicable, invokes its pool-release/reset callback, and deactivates the GameObject.
- `DestroyParticle(Particle)` removes the particle from active tracking and destroys the GameObject rather than returning it to the pool.
- The legacy `Particle` is explicitly backed by a Unity `ParticleSystem` field at offset `0x28`; this is distinct from the newer lease-based `Particle` layout.
- `Particle.StopAndClear()` at `0x3F23430` iterates its cached ParticleSystem collection and stops/clears those systems. `ResetForPool()` calls this helper before restoring `IsReleased`.
- `Particle.OnUpdate(float)` checks its release state and walks cached systems, invoking their playback/lifecycle checks. This is not enough to reconstruct every visual behavior; the full `InitData` and `Play` paths still need targeted inspection.

## Duplicate short type names

The dump contains two different IL2CPP types whose short name is `ParticleManager`, and at least two `Particle` declarations. One manager has the newer `ParticlePool` / `ParticleLease` / generation-based ownership API (RVA range around `0x21D...`). The other manager exposes `CreateParticle(Board, ParticleType, int, Vector3)` (RVA `0x3EFBEC0`) and delegates to the Board's `ParticlePoolManager`. Runtime code must not merge these types merely because their short names match.

## Next evidence pass

A new lookup script, `scripts/lookup_il2cpp_rva_references.py`, now searches all managed declarations for the helper call targets observed in DamageSprite and pool code. The upgraded analysis workflow will include `rva-reference-report.txt` in its artifact. This should help identify the generic helper at `0x498E1B8` and related calls without guessing their Unity API meaning.


## Run #5 RVA cross-reference results

The upgraded analysis workflow completed successfully as Run #5 (run ID `51782256382`, artifact ID `17847243367`). Its `rva-reference-report.txt` resolves all 18 configured targets to managed declarations:

| RVA | Resolved managed method |
|---|---|
| `0x498E1B8` | `UnityEngine.Transform.TransformPoint(Vector3)` |
| `0x498E988` | `UnityEngine.SpriteRenderer.set_sprite(Sprite)` |
| `0x498E94C` | `UnityEngine.SpriteRenderer.get_sprite()` |
| `0x498D668` | `UnityEngine.Transform.SetParent(Transform,bool)` |
| `0x498CCF0` | `UnityEngine.Transform.set_position(Vector3)` |
| `0x4980798` | `UnityEngine.Component.get_transform()` |
| `0x49833F0` | `UnityEngine.Object.op_Inequality(Object,Object)` |
| `0x3F1E09C` | `Entity.get_Visual()` |
| `0x3EFBEC0` | `ParticleManager.CreateParticle(Board,ParticleType,int,Vector3)` |
| `0x3EFC664` | `ParticlePoolManager.CreateParticle(ParticleType)` |
| `0x3EFC830` | `ParticlePoolManager.GetParticle(Particle)` |
| `0x3EFC870` | `ParticlePoolManager.ReleaseParticle(Particle)` |
| `0x3EFC938` | `ParticlePoolManager.DestroyParticle(Particle)` |
| `0x3EFCA28` | `ParticlePoolManager.Dispose()` |
| `0x3F0B380` | `DamageSpriteComponent.ApplyHealth(float,float)` |
| `0x3F23430` | legacy `Particle.StopAndClear()` |
| `0x3F23864` | legacy `Particle.Die()` |
| `0x3F23980` | legacy `Particle.ResetForPool()` |

The DamageSprite coordinate chain is now identified: obtain the Visual transform, call `TransformPoint` with the serialized stage offset, and pass the resulting world-space Vector3 into the Board-scoped particle creation method. Sprite reads/writes also resolve to the expected SpriteRenderer accessors.

Run #5's job completed every step successfully, including Android ARM64 disassembly, RVA cross-reference generation, report generation, and artifact upload. Run #216's scaffold validation also completed successfully. These are source-analysis and scaffold checks, not a Unity iOS build or Unity Test Runner execution.

## Lifecycle inspection notes from Run #5

- Legacy `Particle.InitData()` calls its cache routine, clears cached ParticleSystems, then applies the stored local transform position and rotation to its Transform; it clears `IsReleased` at the end.
- `CacheParticle()` obtains/caches the ParticleSystem components and their main-module configuration data; it also captures transform-related state used by initialization.
- `StopAndClear()` iterates the cached ParticleSystem collection and invokes stop/clear behavior on each non-null system.
- `ParticlePoolManager.CreateParticle(ParticleType)` creates/obtains the particle GameObject from the type-associated prefab, initializes its legacy Particle component and Board association, then stores the type and object references used by the pool path.
- `GetParticle()` runs the acquire callback and activates the GameObject.
- `ReleaseParticle()` clears active Board-side references/state as appropriate, runs the pool release callback and deactivates the GameObject.
- `DestroyParticle()` clears pool/Board references and destroys the GameObject rather than returning it to the pool.

These observations are still based on Android ARM64 native code. Exact Unity callback names and any high-level serialized prefab configuration must be cross-checked against the matching dump declarations before implementation.
