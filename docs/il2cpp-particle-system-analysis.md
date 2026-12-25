# IL2CPP particle-system reconstruction evidence

## Source and confidence

Evidence was extracted from the successful GitHub Actions run **#2**, release tag `v0.1`, commit `aa46025331a8503a2b1713b985edf24b419a44c7`. The Android ARM64 dumper completed with exit code 0 and produced an 86 MB `libil2cpp.so` input plus a 31.2 MB `dump.cs`. The Windows x64 dump independently produced matching gameplay declarations.

This document records declaration/field/RVA evidence only. Il2CppDumper does not recover original C# method bodies, so method behavior and call order must not be inferred from signatures alone.

## Select the correct manager

The Android dump contains two distinct classes named `ParticleManager`:

- `ParticleManager : MonoBehaviour`, TypeDefIndex 1011, a separate pooled/ticking implementation.
- `ParticleManager : Singleton<ParticleManager>`, TypeDefIndex 14227, the manager used by the Board-scoped particle path.

The second class is the relevant match for the previously recovered `DamageSpriteComponent` API, which calls `CreateParticle(Board, ParticleType, int row, Vector3 position)`. Do not accidentally wire DamageSprite to the TypeDefIndex 1011 manager.

## Board-scoped pool contract (Android ARM64)

### ParticleManager — TypeDefIndex 14227

- `particlePrefabs : Dictionary<ParticleType, Particle>` at offset `0x10`.
- `CreateParticle(Board board, ParticleType particleType, int theRow, Vector3 position)`.
- Constructor RVA: `0x3EFBDAC`.
- CreateParticle RVA: `0x3EFBEC0`.

### ParticlePoolManager — TypeDefIndex 14229

- `board : Board` at offset `0x10`.
- `pools : Dictionary<ParticleType, ObjectPool<Particle>>` at offset `0x18`.
- `IsDisposed` backing field at offset `0x20`.
- Constructor RVA: `0x3EFC264`.
- `CreateParticle(ParticleType)` RVA: `0x3EFC664`.
- `GetParticle(Particle)` RVA: `0x3EFC830`.
- `ReleaseParticle(Particle)` RVA: `0x3EFC870`.
- `DestroyParticle(Particle)` RVA: `0x3EFC938`.
- `Dispose()` RVA: `0x3EFCA28`.

### Board — TypeDefIndex 14255

- `particles : List<Particle>` at offset `0x48`.
- `particlePoolManager : ParticlePoolManager` at offset `0x70`.
- `UpdateParticles(float dt)` RVA: `0x3F009F4`.
- `OnDestroy()` RVA: `0x3F021E4`.

This confirms per-Board particle ownership and a Board-owned pool manager. It does not yet prove the exact order in which `CreateParticle` registers, positions, initializes, plays, or returns an instance.

### Particle — TypeDefIndex 14328

- `particleType : ParticleType` offset `0x20`.
- `particle : ParticleSystem` offset `0x28`.
- `board : Board` offset `0x30`.
- `pool : ObjectPool<Particle>` offset `0x38`.
- `theRow : int` offset `0x40`.
- `IsReleased` backing field offset `0x44`.
- `rowSortingGroup : SortingGroup` offset `0x48`.
- `systems : ParticleSystem[]` offset `0x50`.
- `renderers : ParticleSystemRenderer[]` offset `0x58`.
- `rendererOrders : int[]` offset `0x60`.
- `initialScale : Vector3` offset `0x68`.
- `initialRotation : Quaternion` offset `0x74`.
- `InitData()` RVA: `0x3F234F8`.
- `Play()` RVA: `0x3F2355C`.
- `OnUpdate(float dt)` RVA: `0x3F23764`.
- `Die()` RVA: `0x3F23864`.
- `ResetForPool()` RVA: `0x3F23980`.
- `StopAndClear()` RVA: `0x3F23430`.

### ParticleType — TypeDefIndex 14230

The Android enum contains these exact values:

| Value | Name |
|---:|---|
| 0 | PeaSplat |
| 1 | ZombieBodyPart |
| 2 | Sun |
| 3 | CherryExplosion |
| 4 | ZombieAsh |
| 5 | NutBite |
| 6 | NutCrack |
| 7 | PotatoExplosion |
| 8 | PotatoRise |
| 9 | RandomCloud |
| 10 | SunSplat |
| 11 | LittleSun |
| 12 | LittleCherryExplosion |
| 13 | NutSplat |
| 14 | PotatoSplat |
| 15 | ZombieBlockSplat |
| 16 | BurrowDirt |
| 17 | SunBombCloud |
| 18 | Health |
| 19 | Star |
| 20 | PrizeSplat |
| 21 | PlantDirt |

Use these numeric values only when the port is intentionally matching this Android build. Do not mix them with the other `ParticleType` enum found in the separate TypeDefIndex 1014 implementation.

## DamageSprite integration boundary

The native API shape is confirmed: a damage stage carries a `Particle` reference and a `Vector2 particleOffset`; the manager entry point accepts Board, ParticleType, row, and world position. The port currently stores the stage particle as a generic `Component` and intentionally does not spawn it yet.

A faithful implementation still needs native method-body analysis to confirm:
1. how `CreateParticle` selects the prefab and obtains the Board's pool;
2. which fields are assigned before/after `InitData` and `Play`;
3. how row sorting and world position are applied;
4. how `Die`, `ResetForPool`, and Board disposal coordinate list removal and pool return;
5. whether the DamageSprite offset is applied before or after the Visual transform position is read.

Until those are confirmed, do not replace the native flow with `Instantiate` plus a bare Unity `ParticleSystem`.

## Next stage

Add a reproducible ARM64 disassembly extract for the confirmed RVAs above, plus the DamageSprite `InitComponent`, `ApplyHealth`, and `RefreshFromEntityHealth` methods. Use those instruction traces to implement and test a Board-scoped pool adapter and then connect DamageSprite's damage-only spawn branch.
