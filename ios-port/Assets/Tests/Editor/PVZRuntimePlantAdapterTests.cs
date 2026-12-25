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
    }
}
