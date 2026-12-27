using NUnit.Framework;
using PVZFusion.IOSPort.Data;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZFusionRecipeDatabaseTests
    {
        private PVZFusionRecipeDatabase _database;

        [SetUp]
        public void SetUp()
        {
            TextAsset source = Resources.Load<TextAsset>("PVZFusionRecipes");
            PVZFusionRecipeConfig config;
            string error;
            Assert.IsTrue(PVZJsonConfigLoader.TryLoadFusionRecipes(source, out config, out error), error);
            _database = new PVZFusionRecipeDatabase(config);
        }

        [Test]
        public void RecoveredAssetContainsAllTwentyThreeRecipes()
        {
            Assert.AreEqual(23, _database.Count);
        }

        [Test]
        public void UnorderedRecipeResolvesInBothDirections()
        {
            int forward;
            int reverse;

            Assert.IsTrue(_database.TryResolve(0, 1, out forward));
            Assert.IsTrue(_database.TryResolve(1, 0, out reverse));

            Assert.AreEqual(1000, forward);
            Assert.AreEqual(forward, reverse);
        }

        [Test]
        public void OrderedRecipeDoesNotResolveInReverse()
        {
            int result;

            Assert.IsTrue(_database.TryResolve(1, 1, out result));
            Assert.AreEqual(1001, result);

            // The ordered Peashooter + Peashooter -> Repeater rule has no
            // reverse orientation; this pair must not match by inference.
            Assert.IsFalse(_database.TryResolve(1018, 0, out result));
        }

        [Test]
        public void UnorderedSameTypeRecipeResolvesToTallnut()
        {
            int result;

            Assert.IsTrue(_database.TryResolve(3, 3, out result));
            Assert.AreEqual(1020, result);
        }

        [Test]
        public void MultipleRecipesCanProduceSuperChomper()
        {
            int first;
            int second;
            int third;

            Assert.IsTrue(_database.TryResolve(3, 1005, out first));
            Assert.IsTrue(_database.TryResolve(0, 1014, out second));
            Assert.IsTrue(_database.TryResolve(5, 1003, out third));

            Assert.AreEqual(1017, first);
            Assert.AreEqual(1017, second);
            Assert.AreEqual(1017, third);
        }
    }
}
