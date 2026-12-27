using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZFusionRecipeRuntimeTests
    {
        [Test]
        public void AwakeLoadsRecoveredResourceAndInitializeIsIdempotent()
        {
            GameObject gameObject = new GameObject("FusionRecipeRuntime");
            try
            {
                PVZFusionRecipeRuntime runtime =
                    gameObject.AddComponent<PVZFusionRecipeRuntime>();

                Assert.IsTrue(runtime.IsInitialized);
                Assert.IsNotNull(runtime.Database);
                Assert.AreEqual(23, runtime.Database.Count);

                PVZFusionRecipeDatabase first = runtime.Database;
                string error;
                Assert.IsTrue(runtime.Initialize(out error), error);
                Assert.AreSame(first, runtime.Database);

                int result;
                Assert.IsTrue(runtime.Database.TryResolve(0, 1, out result));
                Assert.AreEqual(1000, result);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }
    }
}
