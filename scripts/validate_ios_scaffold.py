#!/usr/bin/env python3
"""Static preflight for the partial Unity iOS source scaffold; not a C# compiler."""
import json
from pathlib import Path

ROOT = Path("ios-port")
REQUIRED = [
    ROOT / "ProjectSettings/ProjectVersion.txt",
    ROOT / "Packages/manifest.json",
    ROOT / "Assets/Scripts/Compatibility/LegacySceneLifecycleBridge.cs",
    ROOT / "Assets/Scripts/Compatibility/LegacySceneLifetimeHost.cs",
    ROOT / "Assets/Scripts/Core/PVZManagerContracts.cs",
    ROOT / "Assets/Scripts/Core/PVZManagerBootstrap.cs",
    ROOT / "Assets/Scripts/Core/PVZGridModel.cs",
    ROOT / "Assets/Scripts/Core/PVZGridPlacementService.cs",
    ROOT / "Assets/Scripts/Core/PVZPlantFusionService.cs",
    ROOT / "Assets/Scripts/Core/PVZPlantPlacementCatalog.cs",
    ROOT / "Assets/Scripts/Core/PVZGridFusionTargetResolver.cs",
    ROOT / "Assets/Scripts/Core/PVZGridPlacementResolver.cs",
    ROOT / "Assets/Scripts/Core/PVZGridSpatialLayout.cs",
    ROOT / "Assets/Scripts/Core/PVZBoardPlantRegistry.cs",
    ROOT / "Assets/Scripts/Core/PVZRuntimePlantAdapter.cs",
    ROOT / "Assets/Scripts/Core/PVZRuntimePlantLifecycleBridge.cs",
    ROOT / "Assets/Scripts/Core/PVZPlantEntityRuntimeHost.cs",
    ROOT / "Assets/Scripts/Core/PVZGameEntityRuntimeHost.cs",
    ROOT / "Assets/Scripts/Core/PVZZombieEntityRuntimeHost.cs",
    ROOT / "Assets/Scripts/Core/PVZEntityComponentRuntime.cs",
    ROOT / "Assets/Scripts/Core/PVZHealthComponentRuntime.cs",
    ROOT / "Assets/Scripts/Core/PVZHealWhileChewingComponentRuntime.cs",
    ROOT / "Assets/Scripts/Core/PVZDamageSpriteComponentRuntime.cs",
    ROOT / "Assets/Scripts/Data/PVZLevelConfig.cs",
    ROOT / "Assets/Scripts/Data/PVZPlantEvolutionConfig.cs",
    ROOT / "Assets/Scripts/Data/PVZJsonConfigLoader.cs",
    ROOT / "Assets/Scripts/Data/PVZFusionRecipeConfig.cs",
    ROOT / "Assets/Scripts/Data/PVZGameplayDataIndex.cs",
    ROOT / "Assets/Scripts/Data/PVZPlantTypeCatalog.cs",
    ROOT / "Assets/Editor/IOSPortPreflight.cs",
    ROOT / "Assets/Scripts/PVZFusion.IOSPort.Runtime.asmdef",
    ROOT / "Assets/Tests/Editor/PVZFusion.IOSPort.EditModeTests.asmdef",
    ROOT / "Assets/Tests/Editor/PVZGridPlacementResolverTests.cs",
    ROOT / "Assets/Tests/Editor/PVZGridSpatialLayoutTests.cs",
    ROOT / "Assets/Tests/Editor/PVZBoardPlantRegistryTests.cs",
    ROOT / "Assets/Tests/Editor/PVZRuntimePlantAdapterTests.cs",
    ROOT / "Assets/Tests/Editor/PVZRuntimePlantLifecycleBridgeTests.cs",
    ROOT / "Assets/Tests/Editor/LegacySceneLifecycleHostTests.cs",
    ROOT / "Assets/Tests/Editor/LegacySceneLifecycleBridgeTests.cs",
    ROOT / "Assets/Tests/Editor/GameAPP.cs",
    ROOT / "Assets/Tests/Editor/SaveInfo.cs",
    ROOT / "docs/PLANT_PLACEMENT_TEST_MATRIX.md",
    ROOT / "docs/GRID_PLACEMENT_TEST_MATRIX.md",
    ROOT / "docs/GRID_SPATIAL_LAYOUT_ADAPTER.md",
    ROOT / "docs/BOARD_PLANT_REGISTRATION_ADAPTER.md",
    ROOT / "docs/RUNTIME_PLANT_ADAPTER.md",
]
missing = [str(path) for path in REQUIRED if not path.is_file()]
if missing:
    raise SystemExit("Missing iOS scaffold files:\n - " + "\n - ".join(missing))

placement_contract_tests = Path("scripts/test_placement_branch_contracts.py")
if not placement_contract_tests.is_file():
    raise SystemExit("Missing placement branch source-contract test script.")

editmode_tests = (ROOT / "Assets/Tests/Editor/PVZGridPlacementResolverTests.cs").read_text(encoding="utf-8")
for test_name in (
    "PlacementService_CommitsAcceptedSingleCellPlacement",
    "PlacementService_ReplacesExactFusionTargetSlot",
    "PlacementService_RefusesStaleSnapshotWithoutMutation",
    "PlacementService_DefersCobCannonUntilAdjacentValidation",
):
    if test_name not in editmode_tests:
        raise SystemExit("Missing placement transaction test: " + test_name)
for test_name in (
    "NormalPlantQuery_SkipsNullDeadAndOffGround_ButKeepsGrabbed",
    "SupportQuery_PrefersLilyPadToPot",
    "LayerQuery_ExcludesFusionTargetAndMovingOccupant",
    "CanRepair_RequiresFeatureFlagAndStrictlyBelowTwoThirds",
    "GraveBuster_RequiresGraveAndEmptyNormalPlant",
    "CoffeeBean_RequiresEmptyFlyLayerAndValidMushroomState",
    "GridTypeTwoSpecialPlant_RequiresBothQueriesEmpty",
    "FlowerPot_RequiresThreeRelevantQueriesEmpty",
    "PotatoMine_RejectsUsableLilyPad",
    "CobCannon_RequiresEmptyPumpkinLayerAndReturnsAdjacentValidation",
    "Pumpkin_RepairsOnlyMatchingDamagedPumpkinOnPumpkinLayer",
    "Pumpkin_ExistingFusionTargetDisablesRepairButEmptyTargetStillPasses",
    "Pumpkin_MovingOccupantDisablesRepair",
    "CobCannonPair_RequiresNeighborPlacementAndEquivalentSupport",
):
    if test_name not in editmode_tests:
        raise SystemExit("Missing Unity EditMode test: " + test_name)

spatial_tests = (ROOT / "Assets/Tests/Editor/PVZGridSpatialLayoutTests.cs").read_text(encoding="utf-8")
for test_name in (
    "DefaultDirectionSigns_MapFromFirstCellCorner",
    "ExplicitNegativeColumnAndPositiveRowDirections_AreRespected",
    "OutsideAndNegativeCoordinates_AreRejected",
    "CellCenterAndBounds_UseConfiguredDimensions",
):
    if test_name not in spatial_tests:
        raise SystemExit("Missing grid spatial EditMode test: " + test_name)

spatial = (ROOT / "Assets/Scripts/Core/PVZGridSpatialLayout.cs").read_text(encoding="utf-8")
for required_api in ("TryGetGridFromPosition", "GetCellCenter", "GetCellBounds", "ContainsGrid", "ColumnDirection", "RowDirection"):
    if required_api not in spatial:
        raise SystemExit("Grid spatial layout adapter is missing required API: " + required_api)

board_tests = (ROOT / "Assets/Tests/Editor/PVZBoardPlantRegistryTests.cs").read_text(encoding="utf-8")
for test_name in (
    "RegisterOrdinaryPlant_AddsBoardAndSingleGridMembership",
    "RegisterCobCannon_AddsSameEntityToTwoAdjacentColumns",
    "UnregisterCobCannon_RemovesBothCellReferences",
    "RegisterOnAnotherBoard_UnregistersPreviousBoardFirst",
    "MovePlant_RemovesOldSpanBeforeAddingNewSpan",
):
    if test_name not in board_tests:
        raise SystemExit("Missing Board registration EditMode test: " + test_name)

board_registry = (ROOT / "Assets/Scripts/Core/PVZBoardPlantRegistry.cs").read_text(encoding="utf-8")
for required_api in ("PVZBoardPlantHandle", "PVZBoardPlantRegistry", "RegisterPlant", "UnregisterPlant", "MovePlant", "TryGetGridPlants", "GetColumnSpan"):
    if required_api not in board_registry:
        raise SystemExit("Board plant registry is missing required API: " + required_api)

runtime_tests = (ROOT / "Assets/Tests/Editor/PVZRuntimePlantAdapterTests.cs").read_text(encoding="utf-8")
for test_name in (
    "CreateAndRegister_UsesWorldPositionAndPublishesCellOccupant",
    "Move_UpdatesBoardMembershipAndWorldCell",
    "MoveCobCannonBeyondRightEdge_IsRejectedWithoutChangingOldMembership",
    "Unregister_RemovesRuntimeRecordAndCellOccupant",
    "RefreshPlacementState_UpdatesLiveOccupancyAndHealthSnapshot",
    "CobCannonCreation_RejectsSpanBeyondBoardEdge",
    "CommitFusion_ReplacesOldHandleWithResolvedResultType",
    "CommitRepair_ReplacesDamagedPumpkinOnlyAfterAcceptedAnalysis",
    "CommitCobCannon_RequiresExplicitAdjacentPairApproval",
    "CommitRejectedAnalysis_DoesNotMutateBoard",
    "CommitPlacement_RejectsReplayedOrStaleAnalysis",
    "FlowerPot_UsesDedicatedEmptyCellBranchBeforeCommonTerrainGate",
    "CommitPlacement_RejectsDifferentCellThanAnalyzed",
    "CobCannonPair_RejectsDifferentSupportTypes",
    "CobCannonPair_RejectsBlockedAdjacentCell",
    "CobCannonPair_ValidatesLastLegalAdjacentGrid",
    "AnalyzePlacement_BuildsSnapshotFromRegisteredRuntimePlants",
):
    if test_name not in runtime_tests:
        raise SystemExit("Missing runtime plant adapter EditMode test: " + test_name)

placement_resolver = (ROOT / "Assets/Scripts/Core/PVZGridPlacementResolver.cs").read_text(encoding="utf-8")
runtime_adapter = (ROOT / "Assets/Scripts/Core/PVZRuntimePlantAdapter.cs").read_text(encoding="utf-8")
for required_api in ("TryCommitPlacement", "SnapshotRevision", "AnalyzedRow", "AnalyzedColumn", "AnalyzeCobCannonAdjacent", "CobCannonPairValidated"):
    if required_api not in runtime_adapter and required_api not in placement_resolver:
        raise SystemExit("Runtime placement transaction is missing required API: " + required_api)

for required_api in ("TryCreateAndRegister", "TryMove", "Unregister", "RefreshPlacementState", "TryBuildCellState", "TryAnalyzePlacement", "TryCommitPlacement", "TryValidateCobCannonPair"):
    if required_api not in runtime_adapter:
        raise SystemExit("Runtime plant adapter is missing required API: " + required_api)

legacy_bridge_tests = (ROOT / "Assets/Tests/Editor/LegacySceneLifecycleBridgeTests.cs").read_text(encoding="utf-8")
if "BindLegacyApp_MovesSingletonAndBindsSaveCallbackOnce" not in legacy_bridge_tests:
    raise SystemExit("Missing legacy scene singleton migration and save binding EditMode test.")

lifecycle_tests = (ROOT / "Assets/Tests/Editor/PVZRuntimePlantLifecycleBridgeTests.cs").read_text(encoding="utf-8")
for test_name in (
    "Initialize_MoveAndRemove_MirrorUnityObjectLifecycle",
    "BindCommittedRecord_DoesNotRegisterTheSamePlantTwice",
    "Initialize_RejectsPlantOutsideConfiguredBoard",
    "TransferCommittedRecordTo_OldObjectDestroyDoesNotUnregisterReplacement",
    "BindCommittedRecord_RejectsPrefabAtDifferentCell",
):
    if test_name not in lifecycle_tests:
        raise SystemExit("Missing plant lifecycle bridge EditMode test: " + test_name)

runtime_adapter = (ROOT / "Assets/Scripts/Core/PVZRuntimePlantAdapter.cs").read_text(encoding="utf-8")
if "IsRecordAtWorldPosition" not in runtime_adapter:
    raise SystemExit("Runtime plant adapter is missing exact-cell record validation.")

lifecycle_bridge = (ROOT / "Assets/Scripts/Core/PVZRuntimePlantLifecycleBridge.cs").read_text(encoding="utf-8")
for required_api in ("Initialize", "BindCommittedRecord", "TransferCommittedRecordTo", "BindEntityLifecycle", "NotifyMoved", "OnPlantMoved", "RefreshPlacementState", "NotifyRemoved", "OnPlantRemoved", "OnDestroy"):
    if required_api not in lifecycle_bridge:
        raise SystemExit("Plant lifecycle bridge is missing required API: " + required_api)

game_entity = (ROOT / "Assets/Scripts/Core/PVZGameEntityRuntimeHost.cs").read_text(encoding="utf-8")
for required_api in ("PVZGameEntityRuntimeHost", "TheColumn", "TheRow", "IsDead", "IsRemoved", "AttachComponent", "DetachComponent", "GetEntityComponent", "SetGridPosition", "SetHealthSnapshot", "NotifyDeath", "NotifyRemoved"):
    if required_api not in game_entity:
        raise SystemExit("Shared GameEntity runtime host is missing required API: " + required_api)

zombie_entity = (ROOT / "Assets/Scripts/Core/PVZZombieEntityRuntimeHost.cs").read_text(encoding="utf-8")
if "PVZZombieEntityRuntimeHost : PVZGameEntityRuntimeHost" not in zombie_entity:
    raise SystemExit("Zombie entity host does not use the shared GameEntity lifecycle.")

entity_component = (ROOT / "Assets/Scripts/Core/PVZEntityComponentRuntime.cs").read_text(encoding="utf-8")
for required_api in ("PVZEntityComponentRuntime", "AttachTo", "DetachFrom", "OnAttached", "OnDetached"):
    if required_api not in entity_component:
        raise SystemExit("Entity component runtime base is missing required API: " + required_api)

health_component = (ROOT / "Assets/Scripts/Core/PVZHealthComponentRuntime.cs").read_text(encoding="utf-8")
for required_api in ("PVZHealthComponentRuntime", "Initialize", "TakeDamage", "ApplyDamage", "Heal", "SetMaxHealth", "RefreshArmor", "FirstArmor", "SecondArmor"):
    if required_api not in health_component:
        raise SystemExit("Health component runtime is missing required API: " + required_api)

entity_host = (ROOT / "Assets/Scripts/Core/PVZPlantEntityRuntimeHost.cs").read_text(encoding="utf-8")
for required_api in ("Moved", "Removed", "StateChanged", "Died", "SetHealthSnapshot", "SetRuntimeState", "NotifyMoved", "NotifyDeath", "NotifyRemoved", "OnDestroy"):
    if required_api not in entity_host:
        raise SystemExit("Plant entity runtime host is missing required API: " + required_api)

lifecycle_tests = (ROOT / "Assets/Tests/Editor/PVZRuntimePlantLifecycleBridgeTests.cs").read_text(encoding="utf-8")
for test_name in ("EntityHost_BindsMovementStateAndDeathRemovalOrder", "EntityHost_DestroyDispatchesRemovedOnlyOnce", "HealthComponent_DamageHealingAndDeathUpdateEntityAndBoard", "EntityComponent_DetachRemovesOwnershipAndCanReattach", "ZombieEntity_UsesSharedComponentAndDeathLifecycle"):
    if test_name not in lifecycle_tests:
        raise SystemExit("Missing plant entity lifecycle EditMode test: " + test_name)

manifest = json.loads((ROOT / "Packages/manifest.json").read_text(encoding="utf-8"))
if not isinstance(manifest.get("dependencies"), dict):
    raise SystemExit("Unity package manifest has no dependencies object.")
if manifest["dependencies"].get("com.unity.test-framework") != "1.1.33":
    raise SystemExit("Unity Test Framework 1.1.33 is required for EditMode tests.")

version = (ROOT / "ProjectSettings/ProjectVersion.txt").read_text(encoding="utf-8")
if "m_EditorVersion: 2022.3.62f1" not in version:
    raise SystemExit("ProjectVersion.txt does not target Unity 2022.3.62f1.")

catalog = (ROOT / "Assets/Scripts/Data/PVZPlantTypeCatalog.cs").read_text(encoding="utf-8")
for required_name in ("Peashooter", "SuperChomper", "LoonNut_explode", "KnownTypeCount"):
    if required_name not in catalog:
        raise SystemExit("Plant type catalog is missing expected recovered entry: " + required_name)

grid = (ROOT / "Assets/Scripts/Core/PVZGridModel.cs").read_text(encoding="utf-8")
for required_api in ("IsInBounds", "TryAddPlantType", "TryRemovePlantType", "TryGetPlantTypes", "ClearAll"):
    if required_api not in grid:
        raise SystemExit("Grid model is missing required API: " + required_api)

placement = (ROOT / "Assets/Scripts/Core/PVZPlantPlacementCatalog.cs").read_text(encoding="utf-8")
for required_api in ("GetColumnSpan", "GetPlaceLayer", "CanRepair", "IsMushroom", "wallnutFirstAidEnabled", "GetSupportLayerPriority", "IsSpecialGridTypeTwoPlant", "NormalPlantLayer", "PumpkinLayer", "PVZPlaceLayer"):
    if required_api not in placement:
        raise SystemExit("Plant placement catalog is missing required API: " + required_api)

resolver = (ROOT / "Assets/Scripts/Core/PVZGridFusionTargetResolver.cs").read_text(encoding="utf-8")
for required_api in ("PVZPlantOccupant", "PVZGridFusionTargetResolver", "TryFindTarget", "IsUnityObjectNull", "IsEligibleFusionOccupant"):
    if required_api not in resolver:
        raise SystemExit("Grid fusion target resolver is missing required API: " + required_api)

placement_resolver = (ROOT / "Assets/Scripts/Core/PVZGridPlacementResolver.cs").read_text(encoding="utf-8")
for required_api in ("PVZGridPlacementResolver", "Analyze", "CanPlaceOrRepair", "IsUnityObjectNull", "FindNormalPlant", "FindPlantOnLayer", "FindSupportPlant", "NormalPlant", "SupportPlant", "PumpkinPlant", "FlyLayerPlant", "IsLilyPadSupportUsable", "IsFlowerPotSupportUsable", "HasEquivalentSupportOccupant", "CanCompleteCobCannonPair", "RequiresAdjacentCellValidation", "RequiresLayerCompatibility", "RejectedExistingNormalPlant", "type == 33", "result.PumpkinPlant != null", "RejectedByRecoveredOccupancyGate", "AcceptedByRecoveredSpecialRule", "IsSpecialGridTypeTwoPlant", "result.NormalPlant != null", "result.SupportPlant != null"):
    if required_api not in placement_resolver:
        raise SystemExit("Grid placement resolver is missing required API: " + required_api)

resolver = (ROOT / "Assets/Scripts/Core/PVZGridPlacementResolver.cs").read_text(encoding="utf-8")
catalog = (ROOT / "Assets/Scripts/Core/PVZPlantPlacementCatalog.cs").read_text(encoding="utf-8")
for evidence in ("NativeState80", "NativeState81", "NativeState82", "IsMushroom(result.NormalPlant.PlantType)", "result.FlyLayerPlant != null", "if (result.IsLilyPadSupportUsable)", "result.FusionTarget == null && movingOccupant == null", "CanPlaceOrRepair(result.NormalPlant, type,", "CanPlaceOrRepair(result.PumpkinPlant, type,", "type == 33", "RejectedExistingNormalPlant"):
    if evidence not in resolver:
        raise SystemExit("CoffeeBean placement resolver is missing: " + evidence)
for evidence in ("case 8:", "case 9:", "case 10:", "case 12:", "case 13:", "case 14:", "case 15:", "case 24:", "case 31:", "case 42:"):
    if evidence not in catalog:
        raise SystemExit("Mushroom ID evidence is missing from placement catalog: " + evidence)

decision_tree = (ROOT / "docs/PLANT_PLACEMENT_DECISION_TREE.md").read_text(encoding="utf-8")
for evidence in ("CoffeeBean (35)", "Cattail (43)", "GridType==2", "16, 19, 24, and 43", "Spikeweed (21)", "Spikerock (46)"):
    if evidence not in decision_tree:
        raise SystemExit("Placement decision tree is missing corrected evidence: " + evidence)

matrix = (ROOT / "docs/GRID_PLACEMENT_TEST_MATRIX.md").read_text(encoding="utf-8")
for case_id in (
    "Q-01", "Q-05", "GB-01", "GB-03", "CB-01", "CB-05",
    "G2-01", "G2-04", "FP-01", "FP-02", "SP-01", "SP-03",
    "PM-01", "CC-01", "PK-01", "PK-03", "CM-01",
    "RP-01", "RP-04", "CR-01", "CR-08", "CC-P01", "CC-P06"
):
    if case_id not in matrix:
        raise SystemExit("Placement test matrix is missing case: " + case_id)

for evidence in (
    "CanPlaceOrRepair(result.NormalPlant, type,",
    "CanPlaceOrRepair(result.PumpkinPlant, type,",
    "result.FusionTarget == null && movingOccupant == null",
    "result.PumpkinPlant != null",
):
    if evidence not in placement_resolver:
        raise SystemExit("Placement branch implementation is missing: " + evidence)

fusion = (ROOT / "Assets/Scripts/Core/PVZPlantFusionService.cs").read_text(encoding="utf-8")
for required_api in ("TryPreviewFusion", "TryCommitFusion", "TryResolve"):
    if required_api not in fusion:
        raise SystemExit("Plant fusion service is missing required API: " + required_api)

# Lightweight delimiter sanity check only. Strings/comments are not parsed,
# so this is deliberately not reported as C# compilation.
for path in ROOT.rglob("*.cs"):
    source = path.read_text(encoding="utf-8")
    if source.count("{") != source.count("}"):
        raise SystemExit(f"Unbalanced brace count in {path}")

native_health_evidence = (ROOT / "docs/RUNTIME_PLANT_ADAPTER.md").read_text(encoding="utf-8")
for evidence in (
    "TakeDamage(float, ZombieDeathReason, ShieldDamageMode, bool)",
    "0x3F0A7BC", "0x3F0B11C", "0x3F11400", "0x3F0B1B4",
    "FirstArmorComponent", "SecondArmorComponent",
    "Block", "Bypass", "HitBoth", "Damaged(float)",
):
    if evidence not in native_health_evidence:
        raise SystemExit("Native HealthComponent evidence is missing: " + evidence)

chewing_runtime = (ROOT / "Assets/Scripts/Core/PVZHealWhileChewingComponentRuntime.cs").read_text(encoding="utf-8")
for evidence in (
    "PVZHealWhileChewingComponentRuntime", "HealthPerSecond",
    "Mathf.FloorToInt(elapsedSeconds)", "ProcessedSeconds",
    "health.RecoverNative(recoverValue)", "host.AttachComponent(this)"
):
    if evidence not in chewing_runtime:
        raise SystemExit("Chewing runtime is missing recovered timing behavior: " + evidence)

damage_sprite_runtime = (ROOT / "Assets/Scripts/Core/PVZDamageSpriteComponentRuntime.cs").read_text(encoding="utf-8")
for evidence in (
    "PVZDamageSpriteComponentRuntime", "RefreshVisualBinding",
    "RefreshHealthBinding", "RefreshFromEntityHealth",
    "strictThresholds", "0.000001f", "Time.deltaTime",
    "float.PositiveInfinity", "stage.Sprite",
    "public Component Particle", "public Vector2 ParticleOffset"
):
    if evidence not in damage_sprite_runtime:
        raise SystemExit("DamageSprite runtime is missing recovered behavior: " + evidence)

health_runtime = (ROOT / "Assets/Scripts/Core/PVZHealthComponentRuntime.cs").read_text(encoding="utf-8")
for evidence in ("RecoverNative(float value)", "_maxHealth * -0.1f * value"):
    if evidence not in health_runtime:
        raise SystemExit("Health runtime is missing native Recover arithmetic: " + evidence)

for evidence in (
    "PVZShieldDamageMode", "Block = 0", "Bypass = 1", "HitBoth = 2",
    "FirstArmor", "SecondArmor", "IsUnbreakable",
    "Action<float> Damaged", "Action Changed", "AbsorbDamage"
):
    if evidence not in health_runtime:
        raise SystemExit("Health runtime is missing recovered armor contract: " + evidence)

health_tests = (ROOT / "Assets/Tests/Editor/PVZRuntimePlantLifecycleBridgeTests.cs").read_text(encoding="utf-8")
for test_name in (
    "HealthComponent_UsesArmorComponentReferencesAndRecoveredShieldRouting",
    "HealthComponent_BypassSkipsSecondArmorAndOverflowFalseStopsAtArmor",
):
    if test_name not in health_tests:
        raise SystemExit("Missing recovered HealthComponent armor behavior test: " + test_name)

entity_runtime = (ROOT / "Assets/Scripts/Core/PVZGameEntityRuntimeHost.cs").read_text(encoding="utf-8")
for contract in ("component is PVZArmorComponentRuntime", "health.RefreshArmor()"):
    if contract not in entity_runtime:
        raise SystemExit("Entity component ownership does not refresh armor references: " + contract)
if "HealthComponent_ResolvesArmorAddedAfterHealthAndClearsDetachedArmor" not in health_tests:
    raise SystemExit("Missing late armor attachment/detachment regression test")

armor_runtime = (ROOT / "Assets/Scripts/Core/PVZArmorComponentRuntime.cs").read_text(encoding="utf-8")
for required_api in ("PVZArmorComponentRuntime", "AbsorbDamage", "Changed", "Broken", "OnBroken"):
    if required_api not in armor_runtime:
        raise SystemExit("Armor component runtime is missing recovered API: " + required_api)
first_armor = (ROOT / "Assets/Scripts/Core/PVZFirstArmorComponentRuntime.cs").read_text(encoding="utf-8")
second_armor = (ROOT / "Assets/Scripts/Core/PVZSecondArmorComponentRuntime.cs").read_text(encoding="utf-8")
for armor_file in ("PVZFirstArmorComponentRuntime.cs", "PVZSecondArmorComponentRuntime.cs"):
    source = (ROOT / "Assets/Scripts/Core" / armor_file).read_text(encoding="utf-8")
    if "PVZArmorComponentRuntime" not in source:
        raise SystemExit("Concrete armor runtime does not inherit shared armor behavior: " + armor_file)
for required_visual_contract in (
    "coveredRendererPath", "RefreshVisualBinding", "_coveredRenderer.enabled = true"
):
    if required_visual_contract not in first_armor:
        raise SystemExit("First armor renderer break behavior is missing: " + required_visual_contract)
for required_visual_contract in (
    "holdingArmPaths", "normalArmPaths",
    "SetRenderersEnabled(holdingArmPaths, false)",
    "SetRenderersEnabled(normalArmPaths, true)"
):
    if required_visual_contract not in second_armor:
        raise SystemExit("Second armor renderer swap is missing: " + required_visual_contract)
if "ArmorComponents_OnBrokenRestoreCoveredSpriteAndSwapSecondArmorArms" not in health_tests:
    raise SystemExit("Missing concrete armor break visual regression test")
for test_name in (
    "DamageSpriteComponent_BindsHealthAndSelectsOrderedDamageStages",
    "HealthComponent_RecoverNativeUsesNegativeTenPercentFormula",
    "HealWhileChewing_ProcessesOnlyNewWholeSecondsAndPreservesNativeSign",
):
    if test_name not in health_tests:
        raise SystemExit("Missing native Recover regression test: " + test_name)

for evidence in (
    "DamageSpriteComponent", "0x3F0CB54", "0x3F0CCC0", "0x3F0B380",
    "strictThresholds", "particleOffset", "currentThreshold",
    "time-based transition tolerance", "0.000001f", "0x7F800000", "Time.deltaTime * 8f"
):
    if evidence not in native_health_evidence:
        raise SystemExit("DamageSpriteComponent native evidence is missing: " + evidence)

for evidence in (
    "ArmorComponent.PlayBulletHitSound()", "0x3F0A998",
    "bulletHitSounds", "volume `0.5`", "SoundType` enum value `18` is `FirstWave`"
):
    if evidence not in native_health_evidence:
        raise SystemExit("Armor audio native evidence is missing: " + evidence)

for evidence in (
    "HealthComponent.Recover(float)", "currentHealth + MaxHealth * (-0.1f) * value",
    "HealWhileChewingComponent.Recover(float elapsed)", "processedSeconds",
    "whole-second accumulation", "not a conventional heal"
):
    if evidence not in native_health_evidence:
        raise SystemExit("Native Recover behavior evidence is missing: " + evidence)

zombie_host = (ROOT / "Assets/Scripts/Core/PVZZombieEntityRuntimeHost.cs").read_text(encoding="utf-8")
for evidence in (
    "PVZZombieDeathReason", "Normal = 0", "Ash = 1", "InstantDisappear = 2",
    "ZombieTypeId", "DamageCollider", "IsAirborne", "IgnoresGroundMines",
    "DeathFallbackDelay", "HasLostArm", "HasLostHead",
    "SetZombieRuntimeState", "NotifyZombieDeath"
):
    if evidence not in zombie_host:
        raise SystemExit("Zombie entity host is missing recovered contract: " + evidence)

zombie_tests = (ROOT / "Assets/Tests/Editor/PVZRuntimePlantLifecycleBridgeTests.cs").read_text(encoding="utf-8")
for test_name in (
    "ZombieEntity_UsesSharedComponentAndDeathLifecycle",
    "ZombieEntity_RecoversDeclaredStateAndDeathReasonValues"
):
    if test_name not in zombie_tests:
        raise SystemExit("Missing zombie entity contract test: " + test_name)

print(json.dumps({
    "status": "passed",
    "required_files": len(REQUIRED),
    "csharp_files_checked": len(list(ROOT.rglob("*.cs"))),
    "plant_type_catalog_entries": 29,
    "grid_model": "configurable dimensions; no fixed placement rules assumed",
    "fusion_service": "preview and commit use recovered recipe database",
    "plant_placement_catalog": "recovered column span, exact layer mapping, mushroom ID set, GridType==2 ID set [16,19,24,43], and Board-gated repair predicate",
    "grid_fusion_target_resolver": "first-match recipe scan with moving/dead/off-ground/grabbed exclusions",
    "grid_placement_test_matrix": "covers query semantics, special branches, repair gates, CanRepair thresholds, and CobCannon pair conditions; coverage labels are static checks only",
    "grid_spatial_layout": "port-side configurable axis-aligned projection; native edge and rounding parity remains unverified",
    "board_plant_registry": "port-side Board/Grid membership adapter with one/two-column spans and cross-board transfer; no Unity entity integration or runtime tests claimed",
    "runtime_entity_hosts": "shared GameEntity component ownership and health lifecycle reused by plant and zombie hosts; ZombieEntity declaration fields and death-reason enum statically checked; native behavior remains unrecovered",
    "runtime_plant_adapter": "connects spatial lookup, Board membership, placement transactions, and a plant-specific event host layered over the shared GameEntity runtime; original PlantEntity behavior and Unity runtime parity remain unverified",
    "grid_placement_resolver": "evidence-based branch analysis; includes CoffeeBean empty-Fly/mushroom/raw-state gates, GraveBuster empty-NormalPlant gate, GridType-2 IDs [16,19,24,43], PotatoMine/CobCannon NormalPlant repair targets, Pumpkin-layer common tail, FlowerPot empty-cell gate, and CobCannon adjacent-cell requirement",
    "placement_decision_tree": "checks corrected CoffeeBean/Cattail layer mapping and confirmed GridType/plant-ID gates",
    "unity_editor": "2022.3.62f1",
    "note": "Static scaffold and evidence-matrix coverage checks only; no C# compilation or Unity runtime tests are performed. Unity compilation and scene validation require Unity Editor."
}, indent=2))
