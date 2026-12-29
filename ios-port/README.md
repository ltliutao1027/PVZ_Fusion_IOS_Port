# Unity iOS reconstruction scaffold

This directory is a **partial Unity project scaffold**, not a complete game project and not a buildable IPA.

## Target editor

- Unity: 2022.3.62f1 (matching the Android game's reported editor version)
- Initial target: iOS
- Current evidence source: Android ARM64 IL2CPP static analysis

## Included

- `Assets/Scripts/Compatibility/LegacySceneLifecycleBridge.cs`: configurable implementation of the statically observed scene-loaded bridge.
- `Assets/Scripts/Compatibility/LegacySceneLifetimeHost.cs`: at-most-once save callback host.
- `Assets/Editor/IOSPortPreflight.cs`: Unity Editor menu and build-time checks for required scene/source paths.
- `Packages/manifest.json`: minimal UI package manifest.
- `ProjectSettings/ProjectVersion.txt`: target Unity editor version.
- `Assets/Scripts/Core/PVZManagerContracts.cs`: explicit port-side manager lifecycle contract for Grid, Input, Camera, UI, Cursor, Level, and Audio.
- `Assets/Scripts/Core/PVZManagerBootstrap.cs`: validates unique manager IDs, initializes Inspector-assigned adapters in configured order, and shuts down successfully initialized adapters in reverse order.
- `Assets/Scripts/Core/PVZGridModel.cs`: configurable row/column grid data model with bounds checks and per-cell plant type collections. It intentionally does not impose unverified placement, collision, or terrain rules.
- `Assets/Scripts/Core/PVZPlantFusionService.cs`: preview/commit layer that applies a recovered recipe to a selected existing plant in a grid cell. Inventory consumption, sun cost, terrain restrictions, visuals, and animation remain caller responsibilities until original rules are recovered.
- `Assets/Scripts/Core/PVZZombieEntityRuntimeHost.cs`: port-side ZombieEntity declaration adapter for recovered type/collider/airborne/mine-ignore/death-fallback/lost-limb state and the exact three-value death-reason enum; native death effects remain unimplemented.
- `Assets/Scripts/Core/PVZPlantPlacementCatalog.cs`: verified helper subset: CobCannon's two-column span, exact place-layer switch (including CoffeeBean 35 → Fly and Cattail 43 → Water), decoded mushroom ID set, exact GridType==2 special plant ID set, normal/Pumpkin layers, LilyPad-before-Pot support lookup priority, and repair predicate gated by Board `hasWallnutFirstAid`. It is not the complete `Grid` placement algorithm.
- `Assets/Scripts/Core/PVZGridFusionTargetResolver.cs`: first-match fusion target scan over a cell's plant occupants, excluding the moving, dead, off-ground, and grabbed entities before checking recovered recipes.
- `Assets/Scripts/Data/PVZLevelConfig.cs`: DTO for observed level fields (wave count, starting sun, zombie IDs, preset plants, multipliers).
- `Assets/Scripts/Data/PVZPlantEvolutionConfig.cs`: DTO for the observed plant evolution route hierarchy.
- `Assets/Scripts/Data/PVZJsonConfigLoader.cs`: validated TextAsset JSON loading helpers for level, IZ-level, evolution and fusion-recipe data.
- `Assets/Scripts/Data/PVZFusionRecipeConfig.cs`: exact four-field recipe DTO (`incoming`, `existing`, `result`, `unordered`) recovered from the serialized `PlantFusionRecipes` asset.
- `Assets/Scripts/Data/PVZGameplayDataIndex.cs`: runtime lookup for fusion recipes and named evolution routes.
- `Assets/Scripts/Data/PVZPlantTypeCatalog.cs`: 29 numeric PlantType enum identifiers and source enum names recovered from `NewPVZ TypeDefIndex 14315`.
- `docs/NEWPVZ_GRID_AND_PLANT_RUNTIME.md`: recovered NewPVZ GridManager, Grid, Board, GameEntity and PlantEntity declarations, including the separation between spatial rendering, cell placement, and entity registration.
- `docs/PLANT_RUNTIME_EVIDENCE_BOUNDARIES.md`: explicitly separates legacy `Plant` from NewPVZ `PlantEntity`, and records unresolved Board registration semantics so legacy coordinates are not incorrectly reused.
- `docs/PLANT_PLACEMENT_DECISION_TREE.md`: separates confirmed Grid placement call relationships from unresolved GraveBuster, terrain, layered-plant, repair, and CobCannon branches.
- `docs/GRID_NATIVE_PLACEMENT_DISASSEMBLY.md`: records the recovered ARM64 control flow for `TryResolvePlantPlacement` and confirmed `CanPlaceInCell` branches.
- `docs/RUNTIME_PLANT_ADAPTER.md`: integrated flow, revision-guarded placement commits, fusion/Pumpkin-repair replacement, internal CobCannon adjacent-cell and support-pair validation, and Unity prefab lifecycle hooks, exact-cell committed-record handoff for replacement prefabs, and remaining event-wiring boundaries.
- `docs/BOARD_PLANT_REGISTRATION_ADAPTER.md`: evidence-backed Board/Grid registration behavior and adapter boundaries.
- `docs/GRID_SPATIAL_LAYOUT_ADAPTER.md`: recovered spatial fields, provisional coordinate convention, and exact native parity questions for the next pass.
- `docs/GRID_PLACEMENT_BRANCH_TRACE.md`: details `TryResolvePlantPlacement`, `CanPlaceInCell`, repair gates, CobCannon neighbor checks, exact helper mappings, and remaining branch uncertainties.

These manager contracts are **new port architecture**, not recovered original method signatures. The original analysis only confirms the existence of several managers and selected constructor/initialization calls; adapter implementations and dependencies remain to be reconstructed.

The data DTOs match inspected exported samples: leveldata uses `prePlant` and `zombiesToAppear`; IZ mode has a separate `plants` / `zombietTypes` schema; evolution stages use string `plantType` names and numeric combat fields. The fusion recipe DTO matches the serialized `PlantFusionRecipes` object and its 23 recovered recipes. Its recovered field tooltips identify `incoming` as the plant held by the player, `existing` as the plant replaced in the cell, and `unordered` as allowing those two inputs to be swapped. `PVZPlantFusionService` therefore previews and commits only an explicitly selected existing plant against that recipe; it does not guess inventory or sun-cost rules. Numeric plant IDs and enum names are grounded in the recovered IL2CPP enum. Unity's built-in JsonUtility is used to avoid introducing an unverified package dependency. These loaders/indexes, grid model, fusion service, placement catalog and fusion target resolver are not yet Unity-compiled or gameplay-tested. Native-body findings for Board plant registration, grid occupancy, fusion target lookup, support/normal layer lookup and repair eligibility are recorded in `docs/NEWPVZ_GRID_AND_PLANT_RUNTIME.md`.

## Animation resource index handoff

The Unity asset-analysis workflow emits `unity-animation-resource-index.json` using exact serialized Sprite object identity (normalized collection + PathID); Sprite names are descriptive only and are never join keys. The report currently records clip/keyframe links, direct texture crops, exact packed Atlas Sprite links, and Animator state-to-motion evidence. Unmatched Sprite objects remain explicitly unresolved.

To hand the generated report into this scaffold:
1. In the Unity Editor, use `PVZ Fusion iOS > Import Animation Resource Index` and select the workflow artifact's `unity-animation-resource-index.json`.
2. Use `PVZ Fusion iOS > Validate Imported Animation Resource Index` to check schema version, exact-identity policy, clip/state-motion counts, and crop-coverage arithmetic.
3. The validated report is copied to `Assets/StreamingAssets/UnityAnimationResourceIndex.json`.
4. Use `PVZ Fusion iOS > Export Animation Evidence CSV` to emit `Assets/StreamingAssets/UnityAnimationEvidence.csv`. Rows include clip/keyframe timing, mapping index, serialized Sprite identity, resolution status, and crop paths when exact crop evidence exists.

This importer is a data handoff and consistency validator only. It does not instantiate AnimatorControllers, restore original SpriteRenderer bindings, or establish runtime visual parity. The scene shell generator now checks whether the imported index exists and passes schema validation, logging the handoff state on generation. This is an integration guard only: actual renderer/controller binding and Unity Editor compilation remain pending. CSV export is an evidence listing only; it does not reconstruct the animation graph.

## Current blockers

The original export did not recover Unity `.unity` scene files, `.prefab` files, C# source, or managed assemblies. The two expected scene paths are therefore placeholders in the required build layout, not recovered scenes. The original game logic and native Android libraries also still need iOS-compatible implementations.

## Integration and validation

1. Open this directory with Unity 2022.3.62f1 on a machine with Unity installed.
2. Let Unity resolve packages and create any missing default project settings.
3. Recreate/import the actual scenes and prefabs; do not treat empty placeholder files as valid scenes.
4. Configure the reflection names in `LegacySceneLifecycleBridge` only after confirming them against original metadata and serialized objects.
5. Supply each level's actual row/column dimensions to `PVZGridModel`; do not hardcode a board size until scene evidence confirms it.
6. Continue the NewPVZ placement path from `PVZGridPlacementResolver` and `docs/GRID_PLACEMENT_BRANCH_TRACE.md`: keep spatial mapping in GridManager, placement/fusion eligibility in Grid, and plant collection registration in Board. The resolver is intentionally conservative and is not yet a drop-in replacement for the original `CanPlaceInCell`.
7. Attach `PVZRuntimePlantLifecycleBridge` to reconstructed plant prefabs; bind the reconstructed `PVZPlantEntityRuntimeHost` using `BindEntityLifecycle`; its movement, state, death, and removal events update the registry bridge. After a fusion/repair transaction, call `TransferCommittedRecordTo` before destroying the old prefab. Verify spawn, move, death, destroy, replacement, and board teardown ordering before claiming parity.
8. Compare the native `GridManager` coordinate methods against `PVZGridSpatialLayout` before wiring input/rendering; do not treat the adapter's current rounding/center convention as verified.
9. Verify the new revision-guarded placement transaction against Unity: it commits port-side Board/Grid registration for accepted placement, fusion replacement, and repair replacement; it rejects stale, replayed, cross-adapter, or wrong-cell analysis; CobCannon commit requires the adapter's successful adjacent-cell and support-equivalence check. It still does not replace Unity GameObjects, consume inventory/sun, or emit original events.
10. Connect `PVZPlantFusionService` to the eventual plant-placement flow only after validating how the original game handles incoming inventory, sun cost, and layered plant categories.
11. Add the scenes to Build Settings in this order:
   - `Assets/Scenes/Main.unity`
   - `Assets/ANewPVZ/NewPVZ.unity`
12. Run `PVZ Fusion iOS > Run Reconstruction Preflight`, then validate the bridge in Editor.
13. Build an Xcode project on macOS only after scenes, gameplay logic, and native dependencies are complete.

## Evidence limits

The Android binary statically supports this broad flow:

- A BeforeSceneLoad method registers a `SceneManager.sceneLoaded` callback.
- The callback gates on `LoadSceneMode.Single` and the new-scene path.
- It finds the legacy app singleton, moves its GameObject into the new scene, finds a save component and creates a save delegate.
- Quit and destroy callbacks share a save-once path.

The exact reflection strings, generic AddComponent type, and runtime object identities are not fully proven. The scaffold exposes names as configuration and logs failed bindings instead of silently assuming success.

The C# scaffold has **not** been compiled in Unity or tested on iOS. Android `.so` files and ARM64 machine code are not iOS-compatible binaries.


Grid placement analysis now exposes the native normal, support, Pumpkin, and CoffeeBean Fly-layer query results. It also enforces the recovered Grass GridType gate for Spikeweed and Spikerock. Per-type occupant compatibility remains conservative and unresolved.
