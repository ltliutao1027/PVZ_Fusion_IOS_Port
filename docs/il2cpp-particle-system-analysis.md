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


## Unity asset extraction Run #297 — direct-component evidence

The full Unity asset analysis completed successfully in GitHub Actions Run #297 (run ID `51814205723`, artifact ID `17859993087`, commit `85c7d8d2074563fa68ad674ff5794ee5fc7c150a`). All 90 main workflow steps and the final job-completion step succeeded. The artifact contains the raw-object report and the scene/reconstruction audits.

The raw-object report recorded:

| Metric | Run #297 |
|---|---:|
| Unity environment objects | 236,494 |
| Serialized files | 8 |
| Selectively read hierarchy objects | 1,440 |
| Selective hierarchy unresolved references | 0 |
| Direct component reads | 329 |
| Direct component unresolved references | 0 |
| MonoBehaviour direct components | 152 |
| Animator direct components | 20 |
| CanvasRenderer direct components | 3 |
| ParticleSystem / ParticleSystemRenderer | 37 / 37 |
| MonoBehaviour script candidates | 112 |
| Particle-owner script links | 102 |
| Particle-owner links with GameObject found | 102 |
| Object read errors | 0 |
| MonoBehaviour read-error details | 0 |

The 329 direct-component reads include 152 MonoBehaviours, 20 Animators, 37 ParticleSystems, 37 ParticleSystemRenderers, 50 Transforms, 10 RectTransforms, 10 SortingGroups, 3 CanvasRenderers, 3 SpriteRenderers, 3 BoxCollider2Ds, 2 Rigidbody2Ds, one MeshRenderer, and one MeshFilter. The direct-component unresolved count is scoped to the component references reached from the selected owner GameObjects; it is not a claim that every PPtr in the full Unity archive is globally resolved.

The 112 filtered MonoBehaviour candidates expose script identities through their MonoScript references: 30 are in assembly `NewPVZ` and 82 in `Assembly-CSharp`. The candidate class inventory includes `Particle` (26), `Particle_doom` (13), `Particle_blackhole` (4), `TextParticle` (3), and `BoardHealthSlider` (46), alongside effect and fusion-related scripts. All 102 emitted owner links found their GameObject and its component-reference list.

Important boundary: these MonoBehaviour reads expose the Unity base header (`m_Enabled`, `m_GameObject`, `m_Name`) plus script identity; they do **not** recover custom serialized C# fields. The `m_Script` references commonly carry `file_id=1`; UnityPy resolved the candidate script names for this report, but general serialized-file-table mapping for arbitrary PPtrs remains an explicit limitation.

The AssetRipper export still contains zero `.unity` scene files and zero `.prefab` files. The separate scene reconstruction report found only two small scenes in the supplied archive (`level0` and `level1`), with 13 GameObjects combined; it does not replace the missing full project scenes/prefabs. The iOS feasibility audit therefore retains the complete-project/source-or-reimplementation, native-plugin replacement, and macOS/Xcode/signing build blockers.

## Run #297 parser follow-up

Review of the successful artifact exposed a metric edge case: an object first reached as a Transform ancestry node could later appear in a GameObject's direct component list. The traversal's read-deduplication set correctly prevented a second UnityPy `read()`, but the old early `seen_selective` skip could omit that object's direct-component identity from the component counts.

The parser now tracks successfully read objects separately from direct-component identities. A repeated queue entry can therefore add the direct-component count exactly once without re-reading the object. Missing direct component references are also counted once. This changes accounting only; it does not broaden traversal or deserialize additional scene objects.

Next stage: use the 152 MonoBehaviour component identities and 112 script candidates to prioritize serialized payload decoding (TypeTree/typeless data and MonoScript mapping), while keeping the confirmed Board-scoped legacy particle path separate from the newer lease-based manager. Do not schedule another full asset extraction merely to repeat Run #297; first improve the parser and evidence contracts, then run one targeted validation when the code is ready.


## Direct MonoBehaviour script inventory follow-up

The raw-object parser now maintains a script-identity index for MonoBehaviour objects independently of the keyword-filtered particle/gameplay candidate list. After selective GameObject component traversal, it emits a dedicated `direct_component_mono_behaviours` inventory containing only MonoBehaviours that were actually reached as direct components of the selected owners.

Each inventory row records the object path and serialized file, object name, MonoScript class/namespace/assembly when resolvable, the stored `m_Script` and `m_GameObject` pointers, whether UnityPy used normal TypeTree reading or the base-header fallback, and the visible serialized field names. Fields outside the known Unity MonoBehaviour base header are reported as candidate custom serialized fields; this is evidence of field availability, not proof that every custom field is semantically decoded.

The separate particle/gameplay candidate list remains keyword-filtered and continues to drive the bounded owner/hierarchy traversal. The new inventory does not enqueue additional GameObjects, expand Transform ancestry, or trigger a second full asset scan. This lets the next report account for all direct MonoBehaviour components without turning script inventory into an unbounded scene traversal.


## Direct MonoBehaviour inventory coverage diagnostics

The parser now reports the number of successfully read direct MonoBehaviour components independently from the number of rows emitted in the script-identity inventory. It also reports how many direct components are missing an identity row, how many inventory rows lack a resolved MonoScript class name, how many expose candidate custom serialized fields, and the TypeTree-versus-base-header-fallback distribution.

These counters prevent a partial inventory from being mistaken for complete script identity coverage. The custom-field count remains a structural signal only: it does not claim that field values or gameplay semantics have been decoded. The next full Unity asset analysis should compare these counters against the Run #297 baseline of 152 direct MonoBehaviours and inspect unresolved identities before selecting a TypeTree/serialized-file mapping strategy.


## Unity asset extraction Run #298 — direct MonoBehaviour identity validation

Run #298 completed successfully (run ID `51830120848`, artifact ID `17866472709`, commit `4c9a4c42ea623b4af076da302f569dbbcd0be122`). The 171.8 MB artifact's raw-object report confirms:

| Metric | Run #298 |
|---|---:|
| Unity environment objects | 236,494 |
| Serialized files | 8 |
| Selectively read hierarchy objects | 1,440 |
| Selective unresolved references | 0 |
| Direct component reads | 371 |
| Direct component unresolved references | 0 |
| MonoBehaviour objects in archive | 21,921 |
| Direct MonoBehaviour reads | 152 |
| Direct MonoBehaviour identity inventory rows | 152 |
| Missing identity rows | 0 |
| Rows without a resolved MonoScript class | 0 |
| MonoBehaviour read errors | 0 |
| Read mode: normal TypeTree / base-header fallback | 1 / 151 |

All 152 direct MonoBehaviour components have a resolved class, namespace/assembly where applicable, and stored script pointer. This validates script identity coverage for the selected direct-component set; it does not mean custom gameplay fields were decoded.

A report-accounting defect was found during review: all 152 rows initially appeared to have custom serialized fields because UnityPy exposes an internal `object_reader` attribute in the fallback object's attributes. The raw rows show only Unity base fields (`m_Enabled`, `m_GameObject`, `m_Name`, `m_Script`) plus that Python-side reader handle. None of the 152 rows has a genuine non-base serialized field. The parser now explicitly excludes `object_reader` from candidate custom-field names, and a source-contract assertion guards this case. The Run #298 custom-field count of 152 must therefore be treated as a false positive, not as evidence of decoded business fields.

The next technical target is to recover actual MonoBehaviour payload data through Unity TypeTree/typeless serialized data and robust MonoScript/file-table mapping. The current inventory is strong identity evidence, but 151/152 direct components used base-header fallback, so their custom C# fields remain unavailable.

## MonoBehaviour custom-field recovery: IL2CPP TypeTree generator wiring

Run #298 established that 152/152 direct MonoBehaviour identities resolve, but 151/152 reads used UnityPy's base-header fallback and no real custom fields were recovered. The follow-up source audit found a concrete missing integration: the workflow installed TypeTreeGeneratorAPI, and later extracted the matching Android ARM64 libil2cpp.so plus global-metadata.dat, but the raw-object analysis never created a TypeTreeGenerator or assigned it to env.typetree_generator.

The analyzer and workflow now prepare the matching binary/metadata pair immediately after downloading the APK, instantiate UnityPy's generator using the loaded asset Unity version, call load_il2cpp(binary, metadata), and attach it to the environment before reading MonoBehaviours. The report records generator initialization status and per-object TypeTree read errors. This uses UnityPy's documented IL2CPP TypeTree generation path; it is not yet proof that every project's TypeTrees can be generated or parsed correctly.

The next full Unity analysis must verify:
- whether generator initialization succeeds on the runner;
- how many of the 152 direct MonoBehaviours move from base-header fallback to generated TypeTree reads;
- whether decoded custom fields are non-empty and structurally plausible;
- whether generated header alignment or per-class generation errors affect m_Script/field decoding.

Do not treat the integration as recovered data until a fresh Unity analysis artifact confirms those counts. The ordinary scaffold CI validates source contracts only and does not exercise UnityPy against the APK.


A compatibility guard also preserves UnityPy's canonical MonoBehaviour base-header nodes through m_Name when generated TypeTrees are assembled. This is important because generated backends have a documented header-alignment discrepancy that can shift m_Script and subsequent payload fields. The report records whether this guard was installed; the next full analysis must still verify the decoded script pointers and field payloads against the original fallback inventory.


The header merge now fails closed unless both the UnityPy canonical header and the generated header begin with the exact field order m_GameObject, m_Enabled, m_Script, m_Name. This guards against silently merging an unexpected layout. UnityPy's upstream issue #388 documents the generated-header alignment mismatch that shifts m_Script; the next asset-analysis artifact must still verify real PPtr values and decoded custom fields.


The Unity analysis workflow now performs a short TypeTreeGenerator preflight immediately after APK extraction and before downloading/running the long AssetRipper export. It loads the actual Unity archive and matching ARM64 IL2CPP binary/metadata, initializes the generator, and checks the required API methods. This catches package/API/input failures before the expensive analysis stage; it does not replace the final per-MonoBehaviour decode verification.


## Run #299: TypeTree generator initialized but generated reads failed

Run #299 completed successfully as a workflow, and the IL2CPP-backed TypeTree generator initialized for Unity 2022.3.62f1c1. However, the raw-object report showed 21,921 MonoBehaviour read failures: 21,915 reported `AssertionError: failed to dump nodes raw`, and 6 reported missing Unity default resources. No direct MonoBehaviour component inventory was recovered in that run. Generator initialization and API-method presence were therefore insufficient as a functional preflight.

The analyzer now records representative TypeTree exception tracebacks and script identities. On a generated-read failure it temporarily detaches `env.typetree_generator` before retrying UnityPy's canonical `check_read=False` base-header path, then restores the generator. This is a fail-safe to preserve the previously working MonoScript/GameObject identity inventory; it does not claim to recover custom fields. The next validation must establish whether base-header inventory is restored and expose the precise generator failure site before changing TypeTree node construction again.


## UnityPy TypeTree recovery checkpoint — run #299

Run #299 completed its GitHub Actions job, but the MonoBehaviour analysis itself did **not** succeed. The artifact reported that the IL2CPP-backed generator initialized for Unity 2022.3.62f1c1, while all 21,921 MonoBehaviour reads failed; consequently no selective direct components or particle-owner links were produced in that run. The dominant error was `AssertionError: failed to dump nodes raw` (21,915 objects); six objects reported a missing Unity default-resources file.

This is consistent with UnityPy's generated TypeTree root-level problem: its generated flat node sequence can start at level 1 rather than using a real `MonoBehaviour` root. UnityPy issue #340 documents this failure mode and demonstrates rebuilding the tree around the canonical root. The earlier header-alignment protection addresses a separate issue (#388) and does not fix the root-level problem by itself.

The parser now rebuilds the generated tree with the canonical MonoBehaviour root and canonical serialized header, caches that rebuilt node, and uses an explicit canonical-header `read_typetree` fallback instead of the higher-level `obj.read(check_read=False)` wrapper. These are code-level corrections only; the custom-field recovery rate remains unverified until a subsequent full Unity analysis artifact confirms successful reads, plausible custom fields, and valid script PPtrs.


## 2026-12-26 checkpoint: Unity analysis run #300 preflight regression

- Run #300 (51903596519) failed in Preflight IL2CPP-backed MonoBehaviour TypeTree generator before AssetRipper export; all downstream extraction steps were skipped and the artifact reports export_exists: false.
- The preflight invoked the raw TypeTreeGenerator.get_nodes_up directly. That bypassed the canonical MonoBehaviour-root repair already installed by analyze_unity_raw_object_index.py, so it rejected the same flat generated-node shape that the analyzer patch is intended to normalize. The first 24 candidate MonoBehaviours were URP package types, which exposed the mismatch immediately.
- Corrected .github/workflows/unity-assets-analysis.yml to install the same canonical header/root merge around get_nodes_up before the functional probe. This aligns preflight behavior with the analyzer's runtime behavior; it does not yet prove custom fields can be recovered.
- Next verification must run the full Unity analysis and inspect successful MonoBehaviour reads, custom-field counts, script PPtrs, and particle owner links. No new asset-analysis metrics are available from #300.


## 2026-12-26 checkpoint: Unity analysis run #301 TypeTree preflight remains over-strict

- Run #301 (51905569259) applied the canonical-root merge in preflight, but the functional probe still failed on several URP MonoBehaviour types with `Sequence contains no matching element` followed by `AssertionError: failed to dump nodes raw`.
- This demonstrates the generator can still fail to synthesize valid TypeTrees for some package types; the root merge alone does not make those types readable. The run stopped before AssetRipper export, so no new raw-object metrics were produced.
- Updated the workflow preflight to retain API/header checks but make the functional generation probe diagnostic rather than a hard gate. A failed probe now emits a warning and allows AssetRipper export and downstream analyses to proceed. Per-object raw-object analysis remains responsible for reporting generator failures and canonical-header fallback counts.
- This is a pipeline-unblocking change, not a claim that all MonoBehaviour custom fields are recovered. Next run should prioritize collecting the full asset reports and quantifying successful reads, fallback reads, TypeTree failures, script PPtrs, and particle links.


## 2026-12-26 checkpoint: Unity analysis run #302 exposed raw MonoScript PPtr resolution gap

- Run #302 (51905947286) completed all 91 main analysis steps and uploaded the full artifact. The non-blocking TypeTree preflight correction therefore restored the full export and analysis pipeline.
- The raw-object report still showed 21,921 MonoBehaviour objects but zero scriptable-object candidates, zero selective direct-component reads, and zero particle-component links. The TypeTree generator initialized, but representative generated reads continued to fail with `AssertionError: failed to dump nodes raw`.
- Inspection of the analyzer showed that the canonical-header fallback uses `read_typetree(..., wrap=False)`. Its `m_Script` value can be a raw PPtr dictionary, while the previous identity resolver only attempted object methods (`read`, `deref`, `resolve`). That silently left `script_info` empty even when the MonoScript object was present in the same serialized-file object table.
- Updated `ptr_record` to recognize both UnityPy PPtr objects and raw PPtr dictionaries. The analyzer now builds the complete serialized-file/path-ID object index before resolving pointers, resolves fileID 0 locally and attempts one-based external-file lookup for nonzero file IDs, then reads the referenced MonoScript object directly to recover class, namespace, and assembly identity.
- Added report counters and bounded unresolved-pointer samples for MonoScript pointer presence, identity resolution, and unresolved references. Added static contract checks for the raw-dictionary and direct-object resolution path.
- These changes are code-level fixes only. They have not yet been validated against the actual Unity archive. The next full run must verify nonzero MonoScript resolution, nonzero scriptable-object candidates, restored direct component reads, and particle owner links. Custom serialized fields must still be measured independently; no recovery is claimed until the artifact proves it.


## 2026-12-26 checkpoint: Unity analysis run #303 and direct component recovery

- Run #303 completed all 91 main analysis steps. The raw-object report resolved 21,915 of 21,921 MonoScript pointers, produced 112 gameplay/particle candidates, selectively read 1,440 objects, and linked 102 particle components to owning GameObjects. This confirms the raw PPtr dictionary and complete object-index fix against the real archive.
- Six remaining MonoScript pointers are external references from `resources.assets` with fileID 2 (path IDs 13312 and 12395); their targets were not found. The previous resolver performed a linear scan over all objects for each external pointer and only considered FileIdentifier.name. The resolver now reuses a prebuilt SerializedFile handle index, normalizes both FileIdentifier.name and FileIdentifier.path candidates, and records the selected external entry/candidates for unresolved-reference diagnosis.
- The selective direct-component pass still recorded 152 MonoBehaviour read errors because it attempted only `obj.read()`, even though the primary MonoBehaviour pass already had a canonical-header fallback. Added the same guarded fallback for selectively reached direct MonoBehaviour components. Such records expose canonical header/PPtr identity and explicitly mark `read_mode=base_header_fallback`; they do **not** imply custom serialized fields were recovered.
- Added static contracts for external-file candidate normalization, prebuilt SerializedFile handles, external mapping diagnostics, and selective MonoBehaviour header fallback.
- Next full archive validation must check whether direct MonoBehaviour read errors fall, direct component counts/inventory become nonzero, 6 external references are explained, and custom-field recovery remains separately measured. Full generated TypeTree custom-field extraction is still a distinct unresolved problem.


## 2026-12-26 checkpoint: Unity analysis run #304 and IL2CPP field-schema handoff

- Run #304 completed all 91 main analysis steps. The raw-object artifact retained 21,915/21,921 MonoScript identities, 112 gameplay/particle candidates, 1,440 selectively read objects, 371 direct component reads (including 152 MonoBehaviours), and 102 particle owner links.
- The 152 direct MonoBehaviour records now have complete script identities and canonical base-header reads, with zero missing identities. However, all 152 remain in `base_header_fallback` mode and expose only the four canonical header fields; custom serialized field count remains zero. The generated TypeTree failure samples still show `AssertionError: failed to dump nodes raw`.
- The six unresolved MonoScript PPtrs all target external fileID 2, path `Library/unity default resources`, with path IDs 13312 (four references) and 12395 (two references). The external entry is explicitly identified, but the referenced Unity default-resources file is not present in the loaded archive. Do not classify these as recovered script identities.
- Added `scripts/index_il2cpp_mono_behaviour_fields.py` to join the 152 recovered script identities with Il2CppDumper `dump.cs` declarations, including inherited native field declarations, public/SerializeField candidates, and native offsets. This is a schema handoff only: IL2CPP native offsets are **not** Unity serialized byte offsets and no serialized values are decoded.
- The #304 artifact was checked against the proposed parser locally: all 152 direct MonoBehaviour records matched an IL2CPP class schema across 19 unique classes. This validates identity-to-schema coverage, not payload decoding.
- The next phase is to use these matched schemas to investigate the serialized MonoBehaviour payload layout and recover actual values safely, starting with known component classes such as `NewPVZ.Particle`, `BoardHealthSlider`, and inherited `Particle_doom`/`TextParticle` types. The six Unity default-resources references remain a separate external dependency issue.


## 2026-12-26 checkpoint: TypeTreeGeneratorAPI raw-node export failure and JSON fallback

- Validation #281 passed all 13 validation steps, including the IL2CPP MonoBehaviour field-schema parser contracts.
- Inspection of #304's saved traceback established that the 152 MonoBehaviour TypeTree failures occur inside `TypeTreeGeneratorAPI.get_nodes()`, specifically the native `TypeTreeGenerator_generateTreeNodesRaw` call, before UnityPy receives a generated node tree. The exception is not a Unity serialized-payload field-offset failure.
- The TypeTreeGeneratorAPI Python binding exposes a separate `get_nodes_as_json()` native entry point alongside `get_nodes()`. The API implementation routes both through the same managed `GenerateTypeTreeNodes` function, but JSON serialization avoids the raw struct marshalling path. Added a guarded fallback: retain raw node export as primary; when it raises, parse the JSON node list into UnityPy-compatible node records and continue through the existing canonical-header merge. Record raw failures, JSON fallback successes/failures, and bounded per-class samples in the report.
- This fallback is a hypothesis to validate against the actual APK/IL2CPP inputs; no custom serialized fields are claimed recovered until the next complete Unity analysis run shows successful full TypeTrees and field values.
- Related upstream evidence: UnityPy issue #388 documents a separate TypeTreeGeneratorAPI 0.0.10 header-alignment defect in generated MonoBehaviour trees; this repository already substitutes UnityPy's canonical header nodes to avoid that specific alignment issue. The #304 traceback shows the current failure is earlier, during raw node export.
- Next validation: check whether JSON export succeeds for the known classes `NewPVZ.Particle`, `BoardHealthSlider`, and `Particle_doom`; then inspect full TypeTree read counts, custom field counts, PPtr references, and per-class failures. If JSON export also fails, isolate assembly/class resolution and test alternate TypeTreeGenerator backends rather than continuing to change payload parsing.


- Static validation #283 completed successfully after the JSON fallback change (13 main validation steps plus post-job cleanup). This verifies syntax and source contracts only; it does not execute TypeTreeGeneratorAPI against the Unity archive.


## Independent MonoBehaviour field reader: AssetsTools.NET Cpp2IL

The UnityPy TypeTreeGeneratorAPI raw-node and JSON-node export paths both failed in Run #305 before UnityPy could deserialize custom MonoBehaviour fields. Repeating those two export paths is not a useful next step.

A separate targeted reader has now been added under `scripts/assetstools-monobehaviour-probe/`. It uses the official AssetsTools.NET `AssetsTools.NET.Cpp2IL` package (pinned to 3.0.6), its `Cpp2IlTempGenerator`, and `AssetsManager.GetBaseField`. The official AssetsTools.NET documentation describes this IL2CPP workflow and bundle loading separately from UnityPy's TypeTreeGeneratorAPI. The reader consumes the same UnityFS bundle, matching Android ARM64 `libil2cpp.so`, and `global-metadata.dat`, but only attempts the 152 direct MonoBehaviour path IDs already inventoried by the Python analyzer.

The workflow now builds the C# reader before the expensive AssetRipper export, then runs a short Cpp2IL metadata initialization preflight. The full 152-object read runs only if that preflight succeeds. Both preflight and read reports are uploaded with the analysis artifact. The reader reports matched IDs, successful reads, top-level field names/types, custom-field counts, errors, and unmatched targets. It does not modify Unity assets.

The .NET 8 project compiled successfully in scaffold validation #287 (zero warnings and zero errors). The first source-contract test in that run failed because the validation run started from an earlier commit before the Unity workflow step was added; this was a commit-order race, not a C# compile failure. A subsequent validation must verify the final test set. No real Unity bundle has yet been read by AssetsTools.NET, so custom field recovery remains unconfirmed until a fresh Unity analysis artifact reports actual decoded fields.

Official references:
- AssetsTools.NET IL2CPP MonoBehaviour setup: https://github.com/nesrak1/AssetsTools.NET/wiki/Getting-Started:-MonoBehaviour-reading
- AssetsTools.NET bundle reading: https://github.com/nesrak1/AssetsTools.NET/wiki/Getting-Started:-Bundle-file-reading
- NuGet package: https://www.nuget.org/packages/AssetsTools.NET.Cpp2IL/3.0.6

Next validation: confirm preflight initialization against the exact Android metadata/binary pair; if it passes, inspect representative `Particle`, `Particle_doom`, `BoardHealthSlider`, and `TextParticle` results before accepting any bulk custom-field count.


### AssetsTools.NET probe build validation follow-up

The first AssetsTools.NET C# project build passed in validation run #287 before the metadata preflight was added. The next revision exposed that `Cpp2IlTempGenerator` has a public `Dispose()` method but does not implement `IDisposable`, so it cannot be declared with C# `using`. The preflight now calls `Dispose()` explicitly in a `finally` block. Validation run #290 then completed successfully: the .NET 8 project built with zero warnings/errors, all Python source-contract checks passed, and the AssetsTools.NET probe contract test passed. This remains a compile/static-contract result; the next Unity analysis run is the first execution against the actual APK metadata and UnityFS bundle.
