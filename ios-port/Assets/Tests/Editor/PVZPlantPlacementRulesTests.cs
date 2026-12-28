using NUnit.Framework;
using PVZFusion.IOSPort.Core;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZPlantPlacementRulesTests
    {
        [TestCase(16, PVZPlantPlacementRules.PlaceLayer.LilyPad)]
        [TestCase(19, PVZPlantPlacementRules.PlaceLayer.Water)]
        [TestCase(24, PVZPlantPlacementRules.PlaceLayer.Water)]
        [TestCase(30, PVZPlantPlacementRules.PlaceLayer.Pumpkin)]
        [TestCase(33, PVZPlantPlacementRules.PlaceLayer.Pot)]
        [TestCase(35, PVZPlantPlacementRules.PlaceLayer.Fly)]
        [TestCase(43, PVZPlantPlacementRules.PlaceLayer.Water)]
        [TestCase(0, PVZPlantPlacementRules.PlaceLayer.Land)]
        [TestCase(1000, PVZPlantPlacementRules.PlaceLayer.Land)]
        public void GetPlaceLayer_MatchesNativeDecisionTree(
            int plantType, PVZPlantPlacementRules.PlaceLayer expected)
        {
            Assert.AreEqual(expected, PVZPlantPlacementRules.GetPlaceLayer(plantType));
        }

        [TestCase(47, 2)]
        [TestCase(0, 1)]
        [TestCase(46, 1)]
        [TestCase(1020, 1)]
        public void GetColumnSpan_MatchesNativeCobCannonRule(int plantType, int expected)
        {
            Assert.AreEqual(expected, PVZPlantPlacementRules.GetColumnSpan(plantType));
        }

        [Test]
        public void OccupiesCell_RejectsMissingDyingAndOffGroundPlants()
        {
            Assert.IsFalse(PVZPlantPlacementRules.OccupiesCell(false, false, false));
            Assert.IsFalse(PVZPlantPlacementRules.OccupiesCell(true, true, false));
            Assert.IsFalse(PVZPlantPlacementRules.OccupiesCell(true, false, true));
            Assert.IsTrue(PVZPlantPlacementRules.OccupiesCell(true, false, false));
        }

        [Test]
        public void LayerOccupant_ExcludesIgnoredMovingAndNonOccupyingEntities()
        {
            Assert.IsTrue(PVZPlantPlacementRules.MatchesLayerOccupant(
                30, 2, false, false, true, false, false));
            Assert.IsFalse(PVZPlantPlacementRules.MatchesLayerOccupant(
                30, 2, true, false, true, false, false));
            Assert.IsFalse(PVZPlantPlacementRules.MatchesLayerOccupant(
                30, 2, false, true, true, false, false));
            Assert.IsFalse(PVZPlantPlacementRules.MatchesLayerOccupant(
                30, 2, false, false, true, true, false));
        }

        [Test]
        public void NormalAndSupportLayers_MatchNativeLayerFilters()
        {
            Assert.IsTrue(PVZPlantPlacementRules.MatchesNormalPlantOccupant(
                0, false, false, true, false, false));
            Assert.IsTrue(PVZPlantPlacementRules.MatchesNormalPlantOccupant(
                24, false, false, true, false, false));
            Assert.IsFalse(PVZPlantPlacementRules.MatchesNormalPlantOccupant(
                30, false, false, true, false, false));
            Assert.AreEqual(5, PVZPlantPlacementRules.GetFirstSupportLayer());
            Assert.AreEqual(3, PVZPlantPlacementRules.GetSecondSupportLayer());
        }

        [TestCase(8)]
        [TestCase(9)]
        [TestCase(10)]
        [TestCase(12)]
        [TestCase(13)]
        [TestCase(14)]
        [TestCase(15)]
        [TestCase(24)]
        [TestCase(31)]
        [TestCase(42)]
        public void IsMushroom_RecognizesNativeMushroomTypes(int plantType)
        {
            Assert.IsTrue(PVZPlantPlacementRules.IsMushroom(plantType));
        }

        [TestCase(7)]
        [TestCase(11)]
        [TestCase(16)]
        [TestCase(23)]
        [TestCase(25)]
        [TestCase(30)]
        [TestCase(43)]
        public void IsMushroom_RejectsNonMushroomTypes(int plantType)
        {
            Assert.IsFalse(PVZPlantPlacementRules.IsMushroom(plantType));
        }
    }
}
