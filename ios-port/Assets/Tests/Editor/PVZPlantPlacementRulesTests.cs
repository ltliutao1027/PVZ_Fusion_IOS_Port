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

        [TestCase(8)]
        [TestCase(11)]
        [TestCase(12)]
        [TestCase(15)]
        [TestCase(24)]
        [TestCase(31)]
        [TestCase(42)]
        public void IsMushroom_RecognizesNativeMushroomTypes(int plantType)
        {
            Assert.IsTrue(PVZPlantPlacementRules.IsMushroom(plantType));
        }

        [TestCase(7)]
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
