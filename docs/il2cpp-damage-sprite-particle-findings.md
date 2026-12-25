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

## Next implementation gate

The primary Board ownership, row sorting, pool callbacks, active-list update loop, and particle release/reset path are now reconstructed from Run #5. A focused declaration extractor has been added to the IL2CPP workflow so the next full analysis artifact will include both legacy/new duplicate type blocks and the `ParticleType` enum values. The `particlePrefabs` dictionary is runtime/serialized data, not a compile-time mapping; do not invent prefab names or type mappings. After the declaration report is obtained, implement the legacy adapter and add deterministic tests for row sorting, idempotent release, pool-vs-destroy behavior, and Board disposal. Keep the newer lease/generation manager separate.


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

## Lifecycle and ownership pass from Run #5

The Run #5 artifact was downloaded and its native disassembly inspected directly. The following evidence is specific to the legacy `Board`/`Particle` type family (RVA range around `0x3EF...`/`0x3F...`), not the newer lease-based types.

### Board ownership

- Legacy `Board.Awake()` at RVA `0x3EFFBDC` calls `ParticlePoolManager..ctor(Board)` at `0x3EFC264`, then stores the returned manager at `Board` field offset `0x70`.
- Legacy `Board.OnDestroy()` at RVA `0x3F021E4` reads the manager from offset `0x70` and calls `ParticlePoolManager.Dispose()` at `0x3EFCA28` when non-null.
- This closes the ownership path: the Board creates and owns its pool manager; the manager is disposed during Board destruction. The separate newer Board implementation around RVA `0x217...` must not be conflated with this legacy Board.

### Pool manager construction and callbacks

- `ParticlePoolManager..ctor(Board)` stores the Board reference at offset `0x10` and initializes the `Dictionary<ParticleType,ObjectPool<Particle>>` at offset `0x18`.
- Its constructor builds type-to-pool entries using `ObjectPool<Particle>` instances and callbacks routed to the manager's create/acquire/release/destroy methods. The disposed flag is at offset `0x20`.
- The separate legacy `ParticleManager` exposes `particlePrefabs: Dictionary<ParticleType,Particle>` at field offset `0x10`. `CreateParticle(Board,...)` resolves the requested prefab through that dictionary, then uses the Board's `ParticlePoolManager` to borrow/create the instance.
- `ParticlePoolManager.CreateParticle(ParticleType)` resolves the prefab GameObject for the requested type, instantiates/obtains it, attaches or initializes the legacy `Particle`, writes `particleType` at `0x20`, associates the Board at `0x30`, and initializes its pool reference at `0x38`.
- `GetParticle(Particle)` invokes the object's acquire callback and activates its GameObject.
- The legacy `Board` owns the active `List<Particle>` at offset `0x48`. `ParticleManager.CreateParticle(Board,...)` registers the borrowed particle in this active list after assigning its row and world position.
- `ReleaseParticle(Particle)` checks Board-side tracking, removes the object from active tracking when applicable, invokes its release callback, and deactivates the GameObject. It is not just a blind `SetActive(false)`.
- `DestroyParticle(Particle)` removes/detaches the object from pool ownership and destroys its GameObject rather than returning it for reuse.
- `Dispose()` marks the manager disposed, drains/destroys pooled objects and disposes the pool/dictionary structures. Board destruction calls this method.

### Legacy Particle initialization, playback, sorting and release

- `CacheParticle()` at RVA `0x3F231E4` caches the primary ParticleSystem at field `0x28`, a cached ParticleSystem collection at `0x50`, renderer/sorting data at `0x58` and `0x60`, and transform position/rotation values used by `InitData()`.
- `InitData()` at RVA `0x3F234F8` refreshes the cache, calls `StopAndClear()`, restores cached local position and rotation to the particle Transform, and clears `IsReleased` (`0x44`).
- `Play()` at RVA `0x3F2355C` calls `CacheParticle()` and derives a row sorting base from the Board row helper (`0x3EF8C80`). If no Board is available, the fallback is `row * 100`. The SortingGroup receives `base + 2`; cached child renderers receive their cached sorting values offset by the row base. The primary ParticleSystem is played when present, and cached systems are processed as part of the same playback path.
- Legacy `Board.UpdateParticles(dt)` at RVA `0x3F009F4` iterates the active `Board.particles` list backwards and calls each particle's `OnUpdate(dt)`.
- `OnUpdate(dt)` at RVA `0x3F23764` exits immediately when `IsReleased` is true. Otherwise it iterates cached ParticleSystems and checks their playback state; when a system has completed, it enters `Die()`.
- `Die()` at RVA `0x3F23864` is idempotent through `IsReleased`. If the object has a pool reference (`0x38`), it returns through the pool release callback; otherwise it clears Board-side tracking, stops/clears systems, deactivates, and follows the destruction path.
- `ResetForPool()` at RVA `0x3F23980` calls `InitData()`, marks `IsReleased = true`, then calls `StopAndClear()` again.
- `StopAndClear()` at RVA `0x3F23430` iterates cached ParticleSystems and applies stop/clear behavior to each non-null system.

These findings provide the core row-sorting and lifecycle contract needed by a port adapter. They remain Android ARM64 evidence: exact serialized prefab contents, Unity-version behavior and iOS runtime behavior still require separate validation.


## Run #5 artifact inspection correction

The Run #5 artifact (artifact ID `17847243367`) was downloaded and inspected. This replaces earlier provisional wording where Board lifecycle and playback details had not yet been cross-checked. The verified legacy Board methods are `Board.Awake()` RVA `0x3EFFBDC` and `Board.OnDestroy()` RVA `0x3F021E4`; do not cite the newer Board methods around `0x217...` for the legacy particle-pool ownership claim.


## Run #6 focused declaration report: legacy/new type split

The focused declaration extractor was added to the IL2CPP workflow and verified by scaffold validation Run #222. The updated IL2CPP structure analysis then completed successfully as Run #6 (run ID `51783221580`, artifact ID `17847658308`, commit `0b542e77143032f9214b34c7771356bf25efd587`). Its artifact contains `focused-particle-declarations.txt` (52,108 bytes). This is declaration evidence from the Android ARM64 `dump.cs`; method bodies in this text are IL2CPP stubs, not managed source.

### Two distinct particle type families

The focused report confirms two different global-namespace type families with identical short names. TypeDefIndex and RVA family must be retained whenever referring to them.

| Role | Newer lease/generation family | Legacy Board/pool family |
|---|---|---|
| ParticleManager | TypeDefIndex 1011, RVA family around `0x21D...` | TypeDefIndex 14227, `CreateParticle(Board,ParticleType,int,Vector3)` at `0x3EFBEC0` |
| Particle | TypeDefIndex 1013, generation/lease fields | TypeDefIndex 14328, ParticleSystem/Board/ObjectPool fields |
| ParticleType | TypeDefIndex 1014, values 0–185 plus External=-1 | TypeDefIndex 14230, values 0–21 |
| Pool ownership | ParticlePool + ParticleLease, generation-aware release | Board.particlePoolManager + ObjectPool<Particle> |
| Board ownership | newer Board implementation, RVA family around `0x217...` | Board TypeDefIndex 14255, legacy RVA family around `0x3EF...`/`0x3F...` |

The newer ParticleManager exposes `Dictionary<ParticleType,ParticlePool> pools`, a prefab-to-pool dictionary, active/ticking lists, and generation-aware borrow/release methods. Its Particle stores Generation, IsBorrowed, Owner, Pool, ActiveIndex and state fields. This is not the object layout used by legacy DamageSprite's Board-scoped call.

The legacy ParticleManager (TypeDefIndex 14227) instead exposes `particlePrefabs: Dictionary<ParticleType,Particle>` at offset `0x10` and the Board-scoped creation method. Legacy ParticlePoolManager (TypeDefIndex 14229) owns `Dictionary<ParticleType,ObjectPool<Particle>>` at offset `0x18`. Legacy Board TypeDefIndex 14255 has `particles: List<Particle>` at `0x48` and `particlePoolManager` at `0x70`. Legacy Particle TypeDefIndex 14328 has `particleType` at `0x20`, `ParticleSystem` at `0x28`, Board at `0x30`, pool at `0x38`, row at `0x40`, and release/sorting/cache state thereafter.

### ParticleType enum discrepancy

The declaration artifact contains both enum declarations:

- Newer ParticleType TypeDefIndex 1014: 186 named values, from `PeaSplat = 0` through `Doom_shader = 185`, plus `External = -1`.
- Legacy ParticleType TypeDefIndex 14230: 22 named values, `PeaSplat = 0` through `PlantDirt = 21`.

These are not interchangeable enum tables. In particular, names and numeric IDs from TypeDefIndex 1014 must not be used to interpret the legacy Board/pool API without an independently verified conversion. The legacy enum's short range also means that the full newer particle catalog cannot be assumed to be available through the legacy `particlePrefabs` dictionary.

### What the report does not recover

The declarations confirm the type and field contracts, but do not expose runtime contents of `ParticleManager.particlePrefabs`, actual prefab references, scene wiring, or a serialized mapping from legacy enum IDs to prefab assets. The artifact's declaration text is not a substitute for Unity serialized asset data. Therefore no type-to-prefab mapping is added to port code.

### Implementation consequence

The port must model the DamageSprite route as a legacy-only adapter boundary: resolve the configured legacy particle reference, associate it with the legacy Board-equivalent owner, assign row and world position, apply row sorting, play/monitor systems, and return or destroy through the matching owner lifecycle. Keep this behind an explicit legacy abstraction; do not route it into the newer generation-based manager or infer that the two ParticleType enums share IDs. Until actual prefab/serialized data is recovered, particle spawning should remain explicitly unresolved rather than silently producing the wrong effect.

Run #6 and Run #222 are successful analysis/scaffold workflows only. They do not constitute Unity compilation, Unity Test Runner execution, iOS compilation, signing, or IPA generation.


## Run #5 instruction-level threshold transition refinement

The saved Run #5 native disassembly for legacy `DamageSpriteComponent.ApplyHealth(float,float)` (RVA `0x3F0B380`) was re-read directly, rather than relying only on the high-level summary. The following control-flow facts are visible in the ARM64 instruction trace:

- The method rejects a non-positive `maxHealth` before stage selection, then computes `ratio = currentHealth / maxHealth`.
- The candidate threshold starts at positive infinity. The method scans the configured stage array and retains the qualifying stage with the smallest threshold (the comparison at `0x3F0B520–0x3F0B53C`).
- A stage qualifies strictly when `ratio < threshold`. When strict-threshold mode is disabled, equality/near-equality is additionally accepted only when `abs(threshold - ratio) < max(max(abs(ratio), abs(threshold)) * 0.000001f, Time.deltaTime * 8f)`. The scalar `0.000001f` is loaded from the native constant near `0xCF3D78`; the time term is multiplied by 8.
- The selected threshold is written back to the component's current-threshold field at offset `0x40`. The previous value is loaded immediately before that write. This makes the transition direction explicit: the particle branch is reached only when `Time.deltaTime > 0` and the newly selected threshold is lower than the previous threshold (damage progression). A same-threshold refresh or a higher threshold from recovery does not spawn a particle.
- After that direction/time gate, the native code checks the stage's Particle reference, Visual, Board, and required Unity object references before calculating the world position with `Visual.TransformPoint(stage.particleOffset)` and calling the legacy Board-scoped `ParticleManager.CreateParticle`.
- If no stage qualifies, the candidate remains positive infinity; it is not a valid particle-spawn transition.

This refines the earlier phrase “downward threshold transition”: it is specifically a comparison of the newly selected threshold against the component's previously stored threshold, not merely a comparison of the health ratio against a threshold during the current call. The port's current adapter reproduces threshold selection/tolerance but still does not retain this transition for an actual particle spawn; that remains an intentional integration gap until the legacy prefab and Board adapter contracts are implemented.

Evidence scope: these are decoded Android ARM64 instructions from Run #5, not managed source and not an iOS runtime test. The native code's initial value for the threshold field must be verified through the component initialization path before relying on first-refresh transition behavior in the port.


### Constructor initialization resolves the first-refresh case

The same Run #5 disassembly also resolves the initial-threshold question left open above. Legacy `DamageSpriteComponent..ctor()` (RVA `0x3F0CD38`) writes the IEEE-754 negative-infinity bit pattern `0xFF800000` to the current-threshold field at offset `0x40` (instruction `0x3F0CDD0–0x3F0CDD4`). Therefore the first finite selected stage threshold is higher than the previous value of negative infinity; the strict “new threshold lower than previous threshold” particle gate is false on the initial refresh. This prevents initial sprite synchronization from being mistaken for damage and explains why no particle should spawn merely because the component first binds to health.


## Port implementation update: damage-only threshold transition

The port runtime now initializes its cached threshold to negative infinity, matching the legacy native constructor write (bit pattern 0xFF800000 at field offset 0x40). Each successful ApplyHealth retains the previous threshold and reports a damage transition only when the selected threshold is finite, the new threshold is lower than the previous threshold, and deltaTime is greater than zero. Recovery to a higher threshold, an unchanged threshold, and zero-delta-time refreshes do not report a damage transition. The selected stage Particle component is exposed only for that transition; no spawn or pool operation is fabricated.

Editor test source now covers constructor initialization, initial synchronization, downward damage transition, upward recovery, unchanged threshold, and zero delta time. These are authored NUnit tests; they are not evidence of Unity Test Runner execution. The scaffold CI validates source/contracts but does not compile or execute Unity EditMode tests.


## Serialized asset-analysis extension for legacy particle mapping

The Unity raw-object index now retains additional MonoBehaviour candidates whose resolved script class names contain `Particle`, `Board`, `Damage`, or `Effect`, in addition to the existing fusion/configuration classes. Each candidate records the script PPtr (when UnityPy exposes it), bounded serialized field summaries, and nested PPtr references. This is intended to surface serialized Board, particle-manager, DamageSprite, and effect references that were previously filtered out of the raw-object report.

This is a discovery pass, not a recovered mapping: UnityPy may only expose base MonoBehaviour headers when custom typetrees are unavailable, and a script-class name or PPtr does not prove which runtime prefab is selected. The next manual Unity asset-analysis run must be inspected for particle-related scriptable candidates, their referenced GameObjects/Transforms, and any stable links to the legacy enum IDs 0–21. If those links are absent, the mapping remains unresolved rather than guessed.


## Run #293 serialized particle component inventory

Unity asset extraction workflow Run #293 completed successfully (run ID `51784610813`; artifact `17849167670`). Its raw UnityPy object index exposed serialized MonoBehaviour candidates in `resources.assets`:

| Script identity | Instances | Serialized byte size | Script PPtr path ID |
|---|---:|---:|---:|
| `NewPVZ.Particle` | 18 | 76 | 642 |
| `Assembly-CSharp.Particle` | 8 | 52 | 3769 |
| `Assembly-CSharp.Particle_doom` | 13 | 68 | 1534 |
| `Assembly-CSharp.Particle_blackhole` | 4 | 52 | 2299 |
| `Assembly-CSharp.TextParticle` | 3 | 52 | 3800 |

The component records expose non-null `m_GameObject` PPtrs for these instances. This is concrete serialized evidence that the APK contains distinct legacy and NewPVZ particle script instances. It does not yet map any instance to a legacy `ParticleType` enum value or to `ParticleManager.particlePrefabs`; names are blank in the base MonoBehaviour reads, and the previous report did not index the referenced GameObject/component arrays.

The raw-object index has therefore been extended in commit `44026a5d347190638ee690e7eca0aa00e382e480` to retain GameObject, Transform, ParticleSystem, ParticleSystemRenderer, SpriteRenderer, and SortingGroup records and join each script instance to its owner GameObject and component PPtrs. The next asset-analysis pass should establish owner GameObject names, attached particle-system components, and transform hierarchy. Only after those joins should we attempt a prefab/type mapping. The source asset analysis is still not evidence that a specific instance is selected by the legacy `particlePrefabs` dictionary.


## Run #294 GameObject join audit and parser correction

Unity asset extraction Run #294 completed successfully (run ID `51788212022`, artifact ID `17849644320`). The artifact contains 102 MonoBehaviour-to-GameObject pointer joins, including 18 `NewPVZ.Particle`, 8 legacy `Assembly-CSharp.Particle`, 13 `Particle_doom`, 4 `Particle_blackhole`, and 3 `TextParticle` instances. However, the joined GameObject records had `game_object_found=true` while their names and component-reference arrays were empty.

Inspection of `scripts/analyze_unity_raw_object_index.py` found the cause: the deserialization block for GameObject/Transform/ParticleSystem and related objects was incorrectly nested under a condition that admitted only SpriteAtlas, Sprite, and Texture2D. A later inner condition listed GameObject types, but was unreachable for those types. Thus Run #294 established the owner path IDs but did not actually deserialize the owner objects; it must not be treated as a successful name/component resolution.

The parser gate was corrected in commit `ab52decbb448c466f7f4a90320f58ab13bbbad9e` to admit all indexed target object types into the deserialization block. A regression contract test was added in commit `da8b0ca1f253ad289fa858195f436f8172d95b21`, and the ordinary scaffold workflow now runs it (workflow update commit `0007ee84c609759c7ea4f554e42196077d001b2`). The next Unity asset-analysis pass should now emit GameObject names and component PPtrs. It must also inspect Transform father/child links before any prefab hierarchy or legacy enum mapping is claimed.


## Run #295 cancellation and selective raw-object traversal

Unity asset-analysis Run #295 (run ID `51793142391`) was manually cancelled after the raw-object indexing step ran for approximately two hours. The job record confirms step 27, `Index raw Unity SpriteAtlas Sprite and Texture2D objects`, was cancelled; downstream analysis steps 28–88 were skipped. The report-compaction and artifact-upload steps still completed, but the run did not produce a completed raw-object index and must not be treated as a successful particle hierarchy analysis.

The slowdown was caused by expanding the eager deserialization pass to every GameObject, Transform, RectTransform, ParticleSystem, renderer, and SortingGroup exposed by UnityPy. The parser has now been changed to keep the eager pass limited to SpriteAtlas, Sprite, and Texture2D. It records lightweight object-reader handles while enumerating the environment, then seeds a deduplicated selective traversal from candidate particle MonoBehaviour `m_GameObject` PPtrs. That traversal reads only referenced owner GameObjects, their attached component PPtrs, and Transform father/children links. It does not recursively expand unrelated renderer/material graphs.

The ordinary iOS scaffold validation already invokes `scripts/test_unity_raw_object_index_contracts.py`; that contract test has been strengthened to reject broad eager scene-object reads and require the selective owner/component/hierarchy traversal. This remains a static source-contract check, not a Unity runtime test. A new Unity asset-analysis run is intentionally deferred until the ordinary validation confirms the parser and test changes.


## Run #296 selective raw-object traversal results

Unity asset-analysis Run #296 completed successfully (run ID `51807034856`, artifact ID `17857493386`; 90 workflow steps completed, including raw-object indexing and all downstream analysis). The artifact was downloaded and the `unity-raw-object-index-report.json` was inspected directly.

The selective traversal now completes in the normal analysis run (about 31 minutes for the full workflow) rather than the two-hour stall seen in Run #295. The report records 236,494 environment objects, 24,596 target records (18,654 Sprite, 4,342 Texture2D, 73 SpriteAtlas plus selected scene objects), and only 1,527 selectively deserialized owner/component/Transform objects. Selective counts are GameObject 102, RectTransform 1,067, ParticleSystem 37, ParticleSystemRenderer 37, Transform 271, SortingGroup 10, and SpriteRenderer 3. It reports zero unresolved selective references and zero read errors.

There are 112 scriptable-object candidates and 102 candidate records with a non-null owner GameObject pointer. All 102 owner joins resolved to named GameObjects (102/102), including particle instances such as `PeaSplat`, `IceDoom`, `Good`, `Great`, `Perfect`, `CherryExplosion`, `Fire`, `BlackHole`, `Doom_fire`, `PotatoExplosion`, and `Miasma`. Among the attached component PPtrs for these owners, the report selectively resolved 37 ParticleSystem, 37 ParticleSystemRenderer, 50 Transform, 52 RectTransform, 10 SortingGroup, and 3 SpriteRenderer objects. This confirms useful owner/component evidence, but not every attached component type was deserialized.

Important scope correction: the 102/102 figure is the set of owner joins actually emitted in `particle_component_links`, not all 112 scriptable candidates. The candidate set also includes non-particle UI/effect scripts such as BoardHealthSlider. In addition, the report's `file_id` to serialized-file mapping limitation remains; current joins use the owner asset-file name and path ID, and should not be generalized to arbitrary cross-file PPtrs.

The next investigation is to selectively resolve the remaining direct GameObject component references needed by the legacy particle scripts, inspect the actual Particle/Particle_doom/Particle_blackhole component serialized data where available, and correlate those objects with the legacy Board-scoped `ParticleManager.particlePrefabs` / `ParticleType` (0–21) evidence. The current base MonoBehaviour reads expose `m_GameObject` and `m_Script` but not the custom Particle fields, so no prefab-to-enum mapping is claimed yet. This is asset-analysis evidence only; it is not Unity runtime execution or proof that the iOS DamageSprite spawn path is implemented.


## Selective direct-component inspection extension

The raw-object parser now distinguishes two traversal classes. Owner GameObjects and Transform ancestry remain on the bounded hierarchy traversal. Each direct PPtr in an owner GameObject's `m_Component` array is additionally deserialized once, regardless of Unity class, so the report can identify component types beyond the previously allow-listed ParticleSystem/renderer/Transform set. Direct components are terminal reads: their own references are recorded for inspection but are not followed into renderer/material/texture graphs. A queue expansion flag preserves this boundary and the existing deduplication set prevents repeated reads.

The report adds `selective_direct_component_counts`, `selective_direct_component_read_count`, and `selective_direct_component_unresolved_reference_count`. These metrics are separate from the existing hierarchy/owner `selective_object_counts` and `selective_unresolved_reference_count`; do not add the two categories together without accounting for any object that is already encountered by the hierarchy traversal. MonoBehaviour direct components receive UnityPy's `read(check_read=False)` base-header fallback only when the normal read fails. This can expose the base header and script PPtr, but it does not recover custom serialized fields or prove a prefab-to-enum mapping.

The static contract test now requires the direct-component terminal-read boundary, the MonoBehaviour fallback, and the new report metrics. It still checks source structure only; it is not a UnityPy execution test, Unity compilation, or Unity Test Runner result. The next Unity asset-analysis run should be used to inspect the newly reported component-type distribution and any newly visible MonoBehaviour script identities. Cross-file PPtr resolution and custom MonoBehaviour field decoding remain separate unresolved tasks.


A follow-up accounting correction separates the queue's `is_direct_component` identity flag from its `expand` traversal flag. A Transform can therefore be counted in the direct-component type distribution while also expanding its parent/child ancestry. The two distributions intentionally overlap for such objects; they are different views of the same bounded traversal, not disjoint totals.
