using System;
using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZPlantPrefabFactoryTests
    {
        [Test]
        public void Catalog_StoresExplicitPathWithoutInferringFromPlantType()
        {
            PVZPlantPrefabResourceCatalog catalog = new PVZPlantPrefabResourceCatalog(
                new[]
                {
                    new PVZPlantPrefabResourceEntry
                    {
                        plantType = 1000,
                        path = "GameEntity/Plant/_Prefabs/PeaSunFlower/",
                        prefabSuffix = "prefab",
                        previewSuffix = "preview"
                    }
                });

            PVZPlantPrefabResourceEntry entry;
            Assert.IsTrue(catalog.TryGet(1000, out entry));
            Assert.AreEqual("GameEntity/Plant/_Prefabs/PeaSunFlower/", entry.path);
            Assert.AreEqual("prefab", entry.prefabSuffix);
            Assert.AreEqual("preview", entry.previewSuffix);
        }

        [Test]
        public void Catalog_RejectsDuplicatePlantTypes()
        {
            PVZPlantPrefabResourceEntry entry = new PVZPlantPrefabResourceEntry
            {
                plantType = 1000,
                path = "Verified/Plant/"
            };

            Assert.Throws<ArgumentException>(() =>
                new PVZPlantPrefabResourceCatalog(new[] { entry, entry }));
        }

        [Test]
        public void Catalog_RejectsMissingPathInsteadOfGuessingOne()
        {
            Assert.Throws<ArgumentException>(() =>
                new PVZPlantPrefabResourceCatalog(new[]
                {
                    new PVZPlantPrefabResourceEntry { plantType = 1000, path = "" }
                }));
        }

        [Test]
        public void Factory_ReturnsExplicitErrorForUnmappedPlantType()
        {
            PVZPlantPrefabFactory factory = new PVZPlantPrefabFactory(
                new PVZPlantPrefabResourceCatalog(
                    new PVZPlantPrefabResourceEntry[0]));

            GameObject prefab;
            string error;
            Assert.IsFalse(factory.TryLoadPrefab(1004, out prefab, out error));
            Assert.IsNull(prefab);
            StringAssert.Contains("1004", error);
            StringAssert.Contains("No verified", error);
        }

        [Test]
        public void Factory_ReturnsExplicitErrorForUnmappedPreview()
        {
            PVZPlantPrefabFactory factory = new PVZPlantPrefabFactory(
                new PVZPlantPrefabResourceCatalog(
                    new PVZPlantPrefabResourceEntry[0]));

            GameObject preview;
            string error;
            Assert.IsFalse(factory.TryLoadPreview(1004, out preview, out error));
            Assert.IsNull(preview);
            StringAssert.Contains("1004", error);
        }
        [Test]
        public void Catalog_ClonesEntriesOnRegistrationAndLookup()
        {
            PVZPlantPrefabResourceEntry source = new PVZPlantPrefabResourceEntry
            {
                plantType = 1000,
                path = "Verified/Plants/PeaSunFlower/",
                prefabSuffix = "prefab",
                previewSuffix = "preview"
            };
            PVZPlantPrefabResourceCatalog catalog =
                new PVZPlantPrefabResourceCatalog(new[] { source });

            source.path = "Unverified/Mutated/";
            PVZPlantPrefabResourceEntry first;
            Assert.IsTrue(catalog.TryGet(1000, out first));
            Assert.AreEqual("Verified/Plants/PeaSunFlower/", first.path);

            first.path = "Also/Mutated/";
            PVZPlantPrefabResourceEntry second;
            Assert.IsTrue(catalog.TryGet(1000, out second));
            Assert.AreEqual("Verified/Plants/PeaSunFlower/", second.path);
            Assert.AreNotSame(first, second);
        }

        [Test]
        public void Catalog_ReturnsNullForMissingPlantType()
        {
            PVZPlantPrefabResourceCatalog catalog =
                new PVZPlantPrefabResourceCatalog(
                    new PVZPlantPrefabResourceEntry[0]);
            PVZPlantPrefabResourceEntry entry;
            Assert.IsFalse(catalog.TryGet(1004, out entry));
            Assert.IsNull(entry);
        }

    }
}
