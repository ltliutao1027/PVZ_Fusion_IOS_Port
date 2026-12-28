using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using PVZFusion.IOSPort.Data;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZRuntimePlantAdapterTests
    {
        private static PVZFusionRecipeDatabase EmptyRecipes()
        {
            return new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
            {
                recipes = new PVZFusionRecipe[0]
            });
        }

        private static PVZRuntimePlantAdapter CreateAdapter(
            out PVZBoardPlantRegistry board)
        {
            board = new PVZBoardPlantRegistry(5, 9);
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 9, 5, 1f, 1f);
            return new PVZRuntimePlantAdapter(board, layout, EmptyRecipes());
        }

        [Test]
        public void CreateAndRegister_UsesWorldPositionAndPublishesCellOccupant()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord record;

            Assert.IsTrue(adapter.TryCreateAndRegister(0, new Vector3(2.2f, -1.2f, 0f), out record));
            Assert.AreEqual(1, adapter.RegisteredPlantCount);

            PVZGridPlacementCellState cell;
            Assert.IsTrue(adapter.TryBuildCellState(2, 1, 0, false, false, false, false, out cell));
            Assert.AreEqual(1, cell.Occupants.Count);
            Assert.AreSame(record.Placement, cell.Occupants[0]);
        }

        [Test]
        public void Move_UpdatesBoardMembershipAndWorldCell()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord record;
            adapter.TryCreateAndRegister(0, new Vector3(1.2f, -1.2f, 0f), out record);

            Assert.IsTrue(adapter.TryMove(record, new Vector3(5.2f, -3.2f, 0f)));

            PVZGridPlacementCellState oldCell;
            PVZGridPlacementCellState newCell;
            adapter.TryBuildCellState(1, 1, 0, false, false, false, false, out oldCell);
            adapter.TryBuildCellState(5, 3, 0, false, false, false, false, out newCell);
            Assert.AreEqual(0, oldCell.Occupants.Count);
            Assert.AreEqual(1, newCell.Occupants.Count);
            Assert.AreEqual(5, record.Handle.Column);
            Assert.AreEqual(3, record.Handle.Row);
        }

        [Test]
        public void MoveCobCannonBeyondRightEdge_IsRejectedWithoutChangingOldMembership()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord record;
            adapter.TryCreateAndRegister(47, new Vector3(5.2f, -1.2f, 0f), out record);

            Assert.IsFalse(adapter.TryMove(record, new Vector3(8.2f, -1.2f, 0f)));

            PVZGridPlacementCellState oldFirst;
            PVZGridPlacementCellState oldSecond;
            adapter.TryBuildCellState(5, 1, 0, false, false, false, false, out oldFirst);
            adapter.TryBuildCellState(6, 1, 0, false, false, false, false, out oldSecond);
            Assert.AreEqual(1, oldFirst.Occupants.Count);
            Assert.AreEqual(1, oldSecond.Occupants.Count);
            Assert.AreEqual(5, record.Handle.Column);
        }

        [Test]
        public void Unregister_RemovesRuntimeRecordAndCellOccupant()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord record;
            adapter.TryCreateAndRegister(0, new Vector3(1.2f, -1.2f, 0f), out record);

            Assert.IsTrue(adapter.Unregister(record));
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
            PVZGridPlacementCellState cell;
            adapter.TryBuildCellState(1, 1, 0, false, false, false, false, out cell);
            Assert.AreEqual(0, cell.Occupants.Count);
        }

        [Test]
        public void RefreshPlacementState_UpdatesLiveOccupancyAndHealthSnapshot()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord record;
            adapter.TryCreateAndRegister(0, new Vector3(1.2f, -1.2f, 0f), out record);

            Assert.IsTrue(adapter.RefreshPlacementState(
                record, false, true, false, true,
                true, false, true, true, 40f, 100f));

            Assert.IsTrue(record.Placement.IsDead);
            Assert.IsTrue(record.Placement.IsBeingGrabbed);
            Assert.IsTrue(record.Placement.NativeState80);
            Assert.AreEqual(40f, record.Placement.CurrentHealth);
            Assert.AreEqual(100f, record.Placement.MaxHealth);
        }

        [Test]
        public void CobCannonCreation_RejectsSpanBeyondBoardEdge()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord record;

            Assert.IsFalse(adapter.TryCreateAndRegister(47, new Vector3(8.2f, -1.2f, 0f), out record));
            Assert.IsNull(record);
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void CommitFusion_ReplacesOldHandleWithResolvedResultType()
        {
            PVZBoardPlantRegistry board = new PVZBoardPlantRegistry(5, 9);
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 9, 5, 1f, 1f);
            PVZFusionRecipeDatabase recipes = new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
            {
                recipes = new[] { new PVZFusionRecipe { incoming = 1, existing = 0, result = 1000 } }
            });
            PVZRuntimePlantAdapter adapter = new PVZRuntimePlantAdapter(board, layout, recipes);
            PVZRuntimePlantRecord existing;
            Assert.IsTrue(adapter.TryCreateAndRegister(0, new Vector3(2.2f, -1.2f, 0f), out existing));

            PVZGridPlacementResult analysis;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 1, 0,
                false, false, false, false, null, false, out analysis));
            Assert.AreSame(existing.Placement, analysis.FusionTarget);

            PVZRuntimePlantRecord committed;
            Assert.IsTrue(adapter.TryCommitPlacement(new Vector3(2.2f, -1.2f, 0f), analysis, out committed));
            Assert.AreEqual(1000, committed.Handle.PlantType);
            Assert.AreEqual(1, adapter.RegisteredPlantCount);
            PVZRuntimePlantRecord lookup;
            Assert.IsFalse(adapter.TryGetRecord(existing.Handle, out lookup));
            Assert.IsTrue(adapter.TryGetRecord(committed.Handle, out lookup));
        }

        [Test]
        public void CommitRepair_ReplacesDamagedPumpkinOnlyAfterAcceptedAnalysis()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord damaged;
            Assert.IsTrue(adapter.TryCreateAndRegister(30, new Vector3(2.2f, -1.2f, 0f), out damaged));
            Assert.IsTrue(adapter.RefreshPlacementState(
                damaged, false, false, false, false,
                false, false, false, true, 50f, 100f));

            PVZGridPlacementResult analysis;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 30, 0,
                false, false, false, false, null, true, out analysis));
            Assert.AreSame(damaged.Placement, analysis.RepairTarget);

            PVZRuntimePlantRecord repaired;
            Assert.IsTrue(adapter.TryCommitPlacement(new Vector3(2.2f, -1.2f, 0f), analysis, out repaired));
            Assert.AreEqual(30, repaired.Handle.PlantType);
            Assert.AreNotSame(damaged, repaired);
            Assert.AreEqual(1, adapter.RegisteredPlantCount);
        }

        [Test]
        public void CommitCobCannon_RequiresExplicitAdjacentPairApproval()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZGridPlacementResult analysis;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 47, 0,
                false, false, false, false, null, false, out analysis));
            Assert.AreEqual(PVZGridPlacementStatus.RequiresAdjacentCellValidation, analysis.Status);

            PVZRuntimePlantRecord committed;
            Assert.IsFalse(adapter.TryCommitPlacement(new Vector3(2.2f, -1.2f, 0f), analysis, out committed));
            Assert.IsNull(committed);
            Assert.IsTrue(adapter.TryValidateCobCannonPair(
                analysis, 0, false, false, false, false, null, false));
            Assert.IsTrue(adapter.TryCommitPlacement(new Vector3(2.2f, -1.2f, 0f), analysis, out committed));
            Assert.AreEqual(47, committed.Handle.PlantType);
        }

        [Test]
        public void CobCannonPair_RejectsDifferentSupportTypes()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord firstSupport;
            PVZRuntimePlantRecord secondSupport;
            Assert.IsTrue(adapter.TryCreateAndRegister(16, new Vector3(2.2f, -1.2f, 0f), out firstSupport));
            Assert.IsTrue(adapter.TryCreateAndRegister(33, new Vector3(3.2f, -1.2f, 0f), out secondSupport));

            PVZGridPlacementResult analysis;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 47, 0,
                false, false, false, false, null, false, out analysis));
            Assert.IsFalse(adapter.TryValidateCobCannonPair(
                analysis, 0, false, false, false, false, null, false));
            Assert.IsFalse(analysis.CobCannonPairValidated);
        }

        [Test]
        public void CobCannonPair_RejectsBlockedAdjacentCell()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord blocker;
            Assert.IsTrue(adapter.TryCreateAndRegister(0, new Vector3(3.2f, -1.2f, 0f), out blocker));

            PVZGridPlacementResult analysis;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 47, 0,
                false, false, false, false, null, false, out analysis));
            Assert.IsFalse(adapter.TryValidateCobCannonPair(
                analysis, 0, false, false, false, false, null, false));
        }

        [Test]
        public void CobCannonPair_ValidatesLastLegalAdjacentGrid()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZGridPlacementResult analysis;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(7.2f, -1.2f, 0f), 47, 0,
                false, false, false, false, null, false, out analysis));
            Assert.IsTrue(adapter.TryValidateCobCannonPair(
                analysis, 0, false, false, false, false, null, false));
        }

        [Test]
        public void CommitRejectedAnalysis_DoesNotMutateBoard()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord existing;
            Assert.IsTrue(adapter.TryCreateAndRegister(0, new Vector3(2.2f, -1.2f, 0f), out existing));

            PVZGridPlacementResult analysis;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 33, 0,
                false, false, false, false, null, false, out analysis));
            PVZRuntimePlantRecord committed;
            Assert.IsFalse(adapter.TryCommitPlacement(new Vector3(2.2f, -1.2f, 0f), analysis, out committed));
            Assert.IsNull(committed);
            Assert.AreEqual(1, adapter.RegisteredPlantCount);
            PVZRuntimePlantRecord lookup;
            Assert.IsTrue(adapter.TryGetRecord(existing.Handle, out lookup));
            Assert.AreSame(existing, lookup);
        }

        [Test]
        public void FlowerPot_UsesDedicatedEmptyCellBranchBeforeCommonTerrainGate()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZGridPlacementResult analysis;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 33, 1,
                false, false, false, false, null, false, out analysis));
            Assert.AreEqual(PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule, analysis.Status);
        }

        [Test]
        public void CommitPlacement_RejectsDifferentCellThanAnalyzed()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZGridPlacementResult analysis;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 0, 0,
                false, false, false, false, null, false, out analysis));

            PVZRuntimePlantRecord committed;
            Assert.IsFalse(adapter.TryCommitPlacement(new Vector3(3.2f, -1.2f, 0f), analysis, out committed));
            Assert.IsNull(committed);
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void CommitPlacement_RejectsReplayedOrStaleAnalysis()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZGridPlacementResult first;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 0, 0,
                false, false, false, false, null, false, out first));

            PVZRuntimePlantRecord committed;
            Assert.IsTrue(adapter.TryCommitPlacement(new Vector3(2.2f, -1.2f, 0f), first, out committed));
            PVZRuntimePlantRecord replay;
            Assert.IsFalse(adapter.TryCommitPlacement(new Vector3(2.2f, -1.2f, 0f), first, out replay));
            Assert.AreEqual(1, adapter.RegisteredPlantCount);

            PVZGridPlacementResult stale;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(4.2f, -1.2f, 0f), 0, 0,
                false, false, false, false, null, false, out stale));
            PVZRuntimePlantRecord other;
            Assert.IsTrue(adapter.TryCreateAndRegister(0, new Vector3(6.2f, -1.2f, 0f), out other));
            Assert.IsFalse(adapter.TryCommitPlacement(new Vector3(4.2f, -1.2f, 0f), stale, out replay));
            Assert.AreEqual(2, adapter.RegisteredPlantCount);
        }

        [Test]
        public void AnalyzePlacement_BuildsSnapshotFromRegisteredRuntimePlants()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord existing;
            adapter.TryCreateAndRegister(0, new Vector3(2.2f, -1.2f, 0f), out existing);

            PVZGridPlacementResult result;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 1, 0,
                false, false, false, false, null, false, out result));
            Assert.AreEqual(PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule, result.Status);
            Assert.AreSame(existing.Placement, result.NormalPlant);
        }
        [Test]
        public void RollbackCommittedFusion_RestoresPreviousBoardRecord()
        {
            PVZBoardPlantRegistry board = new PVZBoardPlantRegistry(5, 9);
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 9, 5, 1f, 1f);
            PVZFusionRecipeDatabase recipes = new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
            {
                recipes = new[] { new PVZFusionRecipe { incoming = 1, existing = 0, result = 1000 } }
            });
            PVZRuntimePlantAdapter adapter = new PVZRuntimePlantAdapter(board, layout, recipes);
            PVZRuntimePlantRecord original;
            Assert.IsTrue(adapter.TryCreateAndRegister(0, new Vector3(2.2f, -1.2f, 0f), out original));

            PVZGridPlacementResult analysis;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 1, 0,
                false, false, false, false, null, false, out analysis));

            PVZRuntimePlantRecord committed;
            Assert.IsTrue(adapter.TryCommitPlacement(
                new Vector3(2.2f, -1.2f, 0f), analysis, out committed));
            Assert.AreEqual(1000, committed.Handle.PlantType);
            PVZRuntimePlantRecord lookup;
            Assert.IsFalse(adapter.TryGetRecord(original.Handle, out lookup));

            Assert.IsTrue(adapter.TryRollbackCommittedPlacement(committed, original));
            Assert.AreEqual(1, adapter.RegisteredPlantCount);
            Assert.IsTrue(adapter.TryGetRecord(original.Handle, out lookup));
            Assert.AreSame(original, lookup);
            Assert.IsFalse(adapter.TryGetRecord(committed.Handle, out lookup));

            PVZBoardPlantHandle[] restoredHandles;
            Assert.IsTrue(board.TryGetGridPlants(2, 1, out restoredHandles));
            Assert.AreEqual(1, restoredHandles.Length);
            Assert.AreSame(original.Handle, restoredHandles[0]);

            // A rollback is a one-shot transaction reversal. Replaying it must
            // not unregister or otherwise mutate the restored original plant.
            Assert.IsFalse(adapter.TryRollbackCommittedPlacement(committed, original));
            Assert.AreEqual(1, adapter.RegisteredPlantCount);
            Assert.IsTrue(adapter.TryGetRecord(original.Handle, out lookup));
            Assert.AreSame(original, lookup);

            // A placement analysis consumed by a commit remains consumed even
            // after rollback; retrying it requires a fresh analysis snapshot.
            PVZRuntimePlantRecord replayed;
            Assert.IsFalse(adapter.TryCommitPlacement(
                new Vector3(2.2f, -1.2f, 0f), analysis, out replayed));
            Assert.IsNull(replayed);
            Assert.AreEqual(1, adapter.RegisteredPlantCount);
            Assert.IsTrue(adapter.TryGetRecord(original.Handle, out lookup));
            Assert.AreSame(original, lookup);
        }

        [Test]
        public void RollbackCommittedPlacement_WithoutReplacementRemovesNewRecord()
        {
            PVZBoardPlantRegistry board = new PVZBoardPlantRegistry(5, 9);
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 9, 5, 1f, 1f);
            PVZRuntimePlantAdapter adapter = new PVZRuntimePlantAdapter(
                board, layout, new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig()));

            PVZGridPlacementResult analysis;
            Assert.IsTrue(adapter.TryAnalyzePlacement(
                new Vector3(2.2f, -1.2f, 0f), 1, 0,
                false, false, false, false, null, false, out analysis));
            PVZRuntimePlantRecord committed;
            Assert.IsTrue(adapter.TryCommitPlacement(
                new Vector3(2.2f, -1.2f, 0f), analysis, out committed));
            Assert.AreEqual(1, adapter.RegisteredPlantCount);

            Assert.IsTrue(adapter.TryRollbackCommittedPlacement(committed, null));
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
            PVZBoardPlantHandle[] handles;
            Assert.IsTrue(board.TryGetGridPlants(2, 1, out handles));
            Assert.AreEqual(0, handles.Length);
            Assert.IsFalse(adapter.TryRollbackCommittedPlacement(committed, null));
        }

        [Test]
        public void RollbackCommittedPlacement_RejectsUnknownCommittedRecord()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord unregistered =
                new PVZRuntimePlantRecord(1000, 2, 1);
            Assert.IsFalse(adapter.TryRollbackCommittedPlacement(unregistered, null));
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void RollbackCommittedPlacement_RejectsPreviousRecordFromAnotherCell()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord previous;
            PVZRuntimePlantRecord committed;
            Assert.IsTrue(adapter.TryCreateAndRegister(0, new Vector3(1.2f, -1.2f, 0f), out previous));
            Assert.IsTrue(adapter.TryCreateAndRegister(1, new Vector3(2.2f, -1.2f, 0f), out committed));

            Assert.IsFalse(adapter.TryRollbackCommittedPlacement(committed, previous));
            Assert.AreEqual(2, adapter.RegisteredPlantCount);
        }

    }
}
