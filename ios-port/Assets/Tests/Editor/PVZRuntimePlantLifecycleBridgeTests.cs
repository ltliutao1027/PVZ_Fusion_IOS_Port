using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using PVZFusion.IOSPort.Data;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZRuntimePlantLifecycleBridgeTests
    {
        private static PVZRuntimePlantAdapter CreateAdapter(out PVZBoardPlantRegistry board)
        {
            board = new PVZBoardPlantRegistry(5, 9);
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 9, 5, 1f, 1f);
            PVZFusionRecipeDatabase recipes = new PVZFusionRecipeDatabase(
                new PVZFusionRecipeConfig { recipes = new PVZFusionRecipe[0] });
            return new PVZRuntimePlantAdapter(board, layout, recipes);
        }

        [Test]
        public void Initialize_MoveAndRemove_MirrorUnityObjectLifecycle()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            GameObject gameObject = new GameObject("PlantLifecycleBridge");
            try
            {
                PVZRuntimePlantLifecycleBridge bridge =
                    gameObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                gameObject.transform.position = new Vector3(2.2f, -1.2f, 0f);

                Assert.IsTrue(bridge.Initialize(adapter, 0));
                Assert.AreEqual(1, adapter.RegisteredPlantCount);

                gameObject.transform.position = new Vector3(4.2f, -2.2f, 0f);
                Assert.IsTrue(bridge.NotifyMoved());
                Assert.AreEqual(4, bridge.Record.Handle.Column);
                Assert.AreEqual(2, bridge.Record.Handle.Row);

                bridge.OnPlantRemoved(new object());
                bridge.NotifyRemoved();
                Assert.IsFalse(bridge.IsRegistered);
                Assert.AreEqual(0, adapter.RegisteredPlantCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void BindCommittedRecord_DoesNotRegisterTheSamePlantTwice()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord record;
            Assert.IsTrue(adapter.TryCreateAndRegister(
                0, new Vector3(2.2f, -1.2f, 0f), out record));

            GameObject gameObject = new GameObject("CommittedPlantLifecycleBridge");
            try
            {
                PVZRuntimePlantLifecycleBridge bridge =
                    gameObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                gameObject.transform.position = new Vector3(2.2f, -1.2f, 0f);

                Assert.IsTrue(bridge.BindCommittedRecord(adapter, record));
                Assert.AreSame(record, bridge.Record);
                Assert.AreEqual(1, adapter.RegisteredPlantCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void Initialize_RejectsPlantOutsideConfiguredBoard()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            GameObject gameObject = new GameObject("OutOfBoundsPlantLifecycleBridge");
            try
            {
                PVZRuntimePlantLifecycleBridge bridge =
                    gameObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                gameObject.transform.position = new Vector3(20f, -1f, 0f);

                Assert.IsFalse(bridge.Initialize(adapter, 0));
                Assert.IsFalse(bridge.IsRegistered);
                Assert.AreEqual(0, adapter.RegisteredPlantCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }
    }
}
