using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using PVZFusion.IOSPort.Data;
using System.Collections.Generic;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZGridPlacementResolverTests
    {
        private PVZGridModel _grid;
        private PVZGridPlacementResolver _resolver;

        [SetUp]
        public void SetUp()
        {
            _grid = new PVZGridModel(5, 9);
            _resolver = new PVZGridPlacementResolver(
                _grid,
                new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
                {
                    recipes = new PVZFusionRecipe[0]
                }));
        }

        private static PVZGridPlacementCellState Cell(int row = 1, int column = 1, int gridType = 0)
        {
            return new PVZGridPlacementCellState(row, column) { GridType = gridType };
        }

        private static PVZGridPlacementOccupant Plant(int type)
        {
            return new PVZGridPlacementOccupant(type);
        }

        [Test]
        public void NormalPlantQuery_SkipsNullDeadAndOffGround_ButKeepsGrabbed()
        {
            PVZGridPlacementOccupant destroyed = Plant(0);
            destroyed.IsUnityObjectNull = true;
            PVZGridPlacementOccupant dead = Plant(1);
            dead.IsDead = true;
            PVZGridPlacementOccupant offGround = Plant(2);
            offGround.IsOffGround = true;
            PVZGridPlacementOccupant grabbed = Plant(3);
            grabbed.IsBeingGrabbed = true;

            PVZGridPlacementOccupant found = PVZGridPlacementResolver.FindNormalPlant(
                new List<PVZGridPlacementOccupant> { destroyed, dead, offGround, grabbed },
                null, null);

            Assert.AreSame(grabbed, found);
        }

        [Test]
        public void SupportQuery_PrefersLilyPadToPot()
        {
            PVZGridPlacementOccupant pot = Plant(33);
            PVZGridPlacementOccupant lily = Plant(16);

            Assert.AreSame(lily, PVZGridPlacementResolver.FindSupportPlant(
                new List<PVZGridPlacementOccupant> { pot, lily }, null, null));
        }

        [Test]
        public void LayerQuery_ExcludesFusionTargetAndMovingOccupant()
        {
            PVZGridPlacementOccupant ignored = Plant(30);
            PVZGridPlacementOccupant moving = Plant(30);
            PVZGridPlacementOccupant retained = Plant(30);

            Assert.AreSame(retained, PVZGridPlacementResolver.FindPlantOnLayer(
                new List<PVZGridPlacementOccupant> { ignored, moving, retained },
                PVZPlaceLayer.Pumpkin, ignored, moving));
        }

        [Test]
        public void CanRepair_RequiresFeatureFlagAndStrictlyBelowTwoThirds()
        {
            Assert.IsFalse(PVZPlantPlacementCatalog.CanRepair(false, 30, 30, false, 50, 100));
            Assert.IsTrue(PVZPlantPlacementCatalog.CanRepair(true, 30, 30, false, 65, 100));
            Assert.IsFalse(PVZPlantPlacementCatalog.CanRepair(true, 30, 30, false, 66, 100));
            Assert.IsFalse(PVZPlantPlacementCatalog.CanRepair(true, 30, 30, true, 20, 100));
            Assert.IsFalse(PVZPlantPlacementCatalog.CanRepair(true, 30, 3, false, 20, 100));
            Assert.IsFalse(PVZPlantPlacementCatalog.CanRepair(true, 30, 30, false, 1, 0));
        }

        [TestCase(0, false, false, false, false)]
        [TestCase(0, true, false, false, false)]
        [TestCase(0, false, true, false, false)]
        [TestCase(0, false, false, true, false)]
        [TestCase(0, false, false, false, true)]
        [TestCase(1, false, false, false, false)]
        [TestCase(4, false, false, false, false)]
        public void CommonPlantBranch_RejectsForbiddenGridTypesAndTerrainFlags(
            int gridType, bool grave, bool crater, bool ice, bool vase)
        {
            PVZGridPlacementCellState cell = Cell(gridType: gridType)
            {
                HasGrave = grave,
                HasCrater = crater,
                HasIce = ice,
                HasVase = vase
            };

            Assert.AreEqual(PVZGridPlacementStatus.RejectedByRecoveredTerrainGate,
                _resolver.Analyze(1, 1, 0, cell, null, false).Status);
        }

        [TestCase(0, false, false, false, false)]
        [TestCase(2, true, false, false, false)]
        [TestCase(2, false, true, false, false)]
        [TestCase(2, false, false, true, false)]
        [TestCase(2, false, false, false, true)]
        [TestCase(3, false, false, false, false)]
        public void WaterLayerSpecialBranch_RequiresCleanGridTypeTwo(
            int gridType, bool grave, bool crater, bool ice, bool vase)
        {
            PVZGridPlacementCellState cell = Cell(gridType: gridType)
            {
                HasGrave = grave,
                HasCrater = crater,
                HasIce = ice,
                HasVase = vase
            };

            Assert.AreEqual(PVZGridPlacementStatus.RejectedByRecoveredTerrainGate,
                _resolver.Analyze(1, 1, 16, cell, null, false).Status);
        }

        [Test]
        public void GraveBuster_RequiresGraveAndEmptyNormalPlant()
        {
            PVZGridPlacementCellState cell = Cell();
            Assert.AreEqual(PVZGridPlacementStatus.RejectedMissingGrave,
                _resolver.Analyze(1, 1, 11, cell, null, false).Status);

            cell.HasGrave = true;
            cell.Occupants.Add(Plant(0));
            Assert.AreEqual(PVZGridPlacementStatus.RejectedExistingNormalPlant,
                _resolver.Analyze(1, 1, 11, cell, null, false).Status);

            cell.Occupants.Clear();
            Assert.AreEqual(PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule,
                _resolver.Analyze(1, 1, 11, cell, null, false).Status);
        }

        [Test]
        public void CoffeeBean_RequiresEmptyFlyLayerAndValidMushroomState()
        {
            PVZGridPlacementCellState cell = Cell();
            PVZGridPlacementOccupant mushroom = Plant(8);
            mushroom.NativeState80 = true;
            cell.Occupants.Add(mushroom);

            Assert.AreEqual(PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule,
                _resolver.Analyze(1, 1, 35, cell, null, false).Status);

            cell.Occupants.Add(Plant(35));
            Assert.AreEqual(PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate,
                _resolver.Analyze(1, 1, 35, cell, null, false).Status);
        }

        [Test]
        public void CoffeeBean_RejectsGraveBusterBecauseItIsNotInNativeMushroomSet()
        {
            PVZGridPlacementCellState cell = Cell();
            PVZGridPlacementOccupant graveBuster = Plant(11);
            graveBuster.NativeState80 = true;
            cell.Occupants.Add(graveBuster);

            Assert.IsFalse(PVZPlantPlacementCatalog.IsMushroom(11));
            Assert.AreEqual(PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate,
                _resolver.Analyze(1, 1, 35, cell, null, false).Status);
        }

        [Test]
        public void GridTypeTwoSpecialPlant_RequiresBothQueriesEmpty()
        {
            PVZGridPlacementCellState cell = Cell(gridType: 2);
            Assert.AreEqual(PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule,
                _resolver.Analyze(1, 1, 16, cell, null, false).Status);

            cell.Occupants.Add(Plant(0));
            Assert.AreEqual(PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate,
                _resolver.Analyze(1, 1, 16, cell, null, false).Status);
        }

        [Test]
        public void FlowerPot_RequiresThreeRelevantQueriesEmpty()
        {
            PVZGridPlacementCellState cell = Cell();
            Assert.AreEqual(PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule,
                _resolver.Analyze(1, 1, 33, cell, null, false).Status);

            cell.Occupants.Add(Plant(30));
            Assert.AreEqual(PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate,
                _resolver.Analyze(1, 1, 33, cell, null, false).Status);
        }

        [Test]
        public void PotatoMine_RejectsUsableLilyPad()
        {
            PVZGridPlacementCellState cell = Cell();
            PVZGridPlacementOccupant lily = Plant(16);
            cell.Occupants.Add(lily);

            Assert.AreEqual(PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate,
                _resolver.Analyze(1, 1, 4, cell, null, false).Status);

            lily.NativeState82 = true;
            Assert.AreEqual(PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule,
                _resolver.Analyze(1, 1, 4, cell, null, false).Status);
        }

        [Test]
        public void CobCannon_RequiresEmptyPumpkinLayerAndReturnsAdjacentValidation()
        {
            PVZGridPlacementCellState cell = Cell();
            Assert.AreEqual(PVZGridPlacementStatus.RequiresAdjacentCellValidation,
                _resolver.Analyze(1, 1, 47, cell, null, false).Status);

            cell.Occupants.Add(Plant(30));
            Assert.AreEqual(PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate,
                _resolver.Analyze(1, 1, 47, cell, null, false).Status);
        }

        [Test]
        public void Pumpkin_RepairsOnlyMatchingDamagedPumpkinOnPumpkinLayer()
        {
            PVZGridPlacementCellState cell = Cell();
            PVZGridPlacementOccupant existing = Plant(30);
            existing.HasHealthComponent = true;
            existing.CurrentHealth = 65;
            existing.MaxHealth = 100;
            cell.Occupants.Add(existing);

            PVZGridPlacementResult result = _resolver.Analyze(1, 1, 30, cell, null, true);
            Assert.AreEqual(PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule, result.Status);
            Assert.AreSame(existing, result.RepairTarget);

            existing.CurrentHealth = 66;
            result = _resolver.Analyze(1, 1, 30, cell, null, true);
            Assert.AreEqual(PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate, result.Status);
        }

        [Test]
        public void Pumpkin_ExistingFusionTargetDisablesRepairButEmptyTargetStillPasses()
        {
            PVZFusionRecipeDatabase recipes = new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
            {
                recipes = new[] { new PVZFusionRecipe { incoming = 30, existing = 1, result = 30 } }
            });
            _resolver = new PVZGridPlacementResolver(_grid, recipes);

            PVZGridPlacementCellState cell = Cell();
            cell.Occupants.Add(Plant(1));
            PVZGridPlacementOccupant damagedPumpkin = Plant(30);
            damagedPumpkin.HasHealthComponent = true;
            damagedPumpkin.CurrentHealth = 20;
            damagedPumpkin.MaxHealth = 100;
            cell.Occupants.Add(damagedPumpkin);

            PVZGridPlacementResult result = _resolver.Analyze(1, 1, 30, cell, null, true);
            Assert.AreEqual(PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate, result.Status);

            cell.Occupants.Remove(damagedPumpkin);
            Assert.AreEqual(PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule,
                _resolver.Analyze(1, 1, 30, cell, null, true).Status);
        }

        [Test]
        public void Pumpkin_MovingOccupantDisablesRepair()
        {
            PVZGridPlacementCellState cell = Cell();
            PVZGridPlacementOccupant moving = Plant(1);
            PVZGridPlacementOccupant damagedPumpkin = Plant(30);
            damagedPumpkin.HasHealthComponent = true;
            damagedPumpkin.CurrentHealth = 20;
            damagedPumpkin.MaxHealth = 100;
            cell.Occupants.Add(moving);
            cell.Occupants.Add(damagedPumpkin);

            PVZGridPlacementResult result = _resolver.Analyze(
                1, 1, 30, cell, moving, true);
            Assert.AreEqual(PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate, result.Status);
            Assert.IsNull(result.RepairTarget);
        }

        [Test]
        public void Analyze_MovingOccupantCannotBecomeItsOwnFusionTarget()
        {
            _resolver = new PVZGridPlacementResolver(_grid,
                new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
                {
                    recipes = new[] { new PVZFusionRecipe { incoming = 0, existing = 1, result = 1000 } }
                }));

            PVZGridPlacementCellState cell = Cell();
            PVZGridPlacementOccupant moving = Plant(1);
            cell.Occupants.Add(moving);

            PVZGridPlacementResult result = _resolver.Analyze(
                1, 1, 0, cell, moving, false);

            Assert.IsNull(result.FusionTarget);
            Assert.AreEqual(0, result.ResolvedPlantType);
            Assert.IsNull(result.NormalPlant);
        }

        [Test]
        public void Analyze_MovingOccupantIsSkippedButOtherFusionCandidateRemainsEligible()
        {
            _resolver = new PVZGridPlacementResolver(_grid,
                new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
                {
                    recipes = new[] { new PVZFusionRecipe { incoming = 0, existing = 1, result = 1000 } }
                }));

            PVZGridPlacementCellState cell = Cell();
            PVZGridPlacementOccupant moving = Plant(1);
            PVZGridPlacementOccupant target = Plant(1);
            cell.Occupants.Add(moving);
            cell.Occupants.Add(target);

            PVZGridPlacementResult result = _resolver.Analyze(
                1, 1, 0, cell, moving, false);

            Assert.AreSame(target, result.FusionTarget);
            Assert.AreEqual(1000, result.ResolvedPlantType);
        }

        [Test]
        public void PlacementService_CommitsAcceptedSingleCellPlacement()
        {
            PVZGridPlacementService service = new PVZGridPlacementService(
                _grid, new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
                {
                    recipes = new PVZFusionRecipe[0]
                }));
            PVZGridPlacementCellState cell = Cell();

            PVZGridPlacementCommitResult result = service.TryPlace(
                1, 1, 0, cell, null, false);

            Assert.AreEqual(PVZGridPlacementCommitStatus.Committed, result.Status);
            Assert.AreEqual(1, _grid.GetPlantCount(1, 1));
            int[] types;
            Assert.IsTrue(_grid.TryGetPlantTypes(1, 1, out types));
            CollectionAssert.AreEqual(new[] { 0 }, types);
            Assert.AreEqual(0, cell.Occupants[0].PlantType);
        }

        [Test]
        public void PlacementService_ReplacesExactFusionTargetSlot()
        {
            PVZGridModel grid = new PVZGridModel(5, 9);
            grid.TryAddPlantType(1, 1, 1);
            PVZFusionRecipeDatabase recipes = new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
            {
                recipes = new[] { new PVZFusionRecipe { incoming = 0, existing = 1, result = 1000 } }
            });
            PVZGridPlacementService service = new PVZGridPlacementService(grid, recipes);
            PVZGridPlacementCellState cell = Cell();
            cell.Occupants.Add(Plant(1));

            PVZGridPlacementCommitResult result = service.TryPlace(
                1, 1, 0, cell, null, false);

            int[] types;
            Assert.AreEqual(PVZGridPlacementCommitStatus.Committed, result.Status);
            Assert.IsTrue(grid.TryGetPlantTypes(1, 1, out types));
            CollectionAssert.AreEqual(new[] { 1000 }, types);
            Assert.AreEqual(1000, cell.Occupants[0].PlantType);
        }

        [Test]
        public void PlacementService_RefusesStaleSnapshotWithoutMutation()
        {
            PVZGridPlacementService service = new PVZGridPlacementService(
                _grid, new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
                {
                    recipes = new PVZFusionRecipe[0]
                }));
            _grid.TryAddPlantType(1, 1, 2);
            PVZGridPlacementCellState stale = Cell();

            PVZGridPlacementCommitResult result = service.TryPlace(
                1, 1, 0, stale, null, false);

            Assert.AreEqual(PVZGridPlacementCommitStatus.SnapshotMismatch, result.Status);
            Assert.AreEqual(1, _grid.GetPlantCount(1, 1));
            Assert.AreEqual(0, stale.Occupants.Count);
        }

        [Test]
        public void PlacementService_DefersCobCannonUntilAdjacentValidation()
        {
            PVZGridPlacementService service = new PVZGridPlacementService(
                _grid, new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
                {
                    recipes = new PVZFusionRecipe[0]
                }));
            PVZGridPlacementCellState cell = Cell();

            PVZGridPlacementCommitResult result = service.TryPlace(
                1, 1, 47, cell, null, false);

            Assert.AreEqual(PVZGridPlacementCommitStatus.RequiresAdjacentCellValidation, result.Status);
            Assert.AreEqual(0, _grid.GetPlantCount(1, 1));
            Assert.AreEqual(0, cell.Occupants.Count);
        }

        [Test]
        public void CobCannonPair_RequiresNeighborPlacementAndEquivalentSupport()
        {
            Assert.IsTrue(PVZGridPlacementResolver.CanCompleteCobCannonPair(true, true, null, null));

            PVZGridPlacementOccupant first = Plant(16);
            PVZGridPlacementOccupant same = Plant(16);
            PVZGridPlacementOccupant different = Plant(33);

            Assert.IsTrue(PVZGridPlacementResolver.CanCompleteCobCannonPair(true, true, first, same));
            Assert.IsFalse(PVZGridPlacementResolver.CanCompleteCobCannonPair(false, true, null, null));
            Assert.IsFalse(PVZGridPlacementResolver.CanCompleteCobCannonPair(true, false, null, null));
            Assert.IsFalse(PVZGridPlacementResolver.CanCompleteCobCannonPair(true, true, first, null));
            Assert.IsFalse(PVZGridPlacementResolver.CanCompleteCobCannonPair(true, true, first, different));
        }
    }
}
