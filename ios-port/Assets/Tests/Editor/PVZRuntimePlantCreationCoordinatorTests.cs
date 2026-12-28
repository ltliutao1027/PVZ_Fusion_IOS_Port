using NUnit.Framework;
using System.Text.RegularExpressions;
using PVZFusion.IOSPort.Core;
using PVZFusion.IOSPort.Data;
using UnityEngine;
using UnityEngine.TestTools;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZCoordinatorFailingInitComponent : PVZEntityComponentRuntime
    {
        protected override void OnAttached()
        {
            throw new System.InvalidOperationException(
                "Intentional component initialization failure.");
        }
    }

    public sealed class PVZCoordinatorComponentProfileProvider :
        IPVZPlantRuntimeComponentProfileProvider
    {
        private readonly PVZPlantRuntimeComponentProfile _profile;
        private readonly bool _succeed;

        public PVZCoordinatorComponentProfileProvider(
            PVZPlantRuntimeComponentProfile profile, bool succeed)
        {
            _profile = profile;
            _succeed = succeed;
        }

        public bool TryGetProfile(
            int plantType,
            out PVZPlantRuntimeComponentProfile profile,
            out string error)
        {
            profile = _succeed ? _profile : null;
            error = _succeed ? null : "Intentional component profile lookup failure.";
            return _succeed && profile != null;
        }
    }

    public sealed class PVZRuntimePlantCreationCoordinatorTests
    {
        private sealed class TestPrefabProvider : IPVZPlantPrefabProvider
        {
            private readonly GameObject _prefab;
            private readonly bool _succeed;

            public TestPrefabProvider(GameObject prefab, bool succeed)
            {
                _prefab = prefab;
                _succeed = succeed;
            }

            public bool TryLoadPrefab(int plantType, out GameObject prefab, out string error)
            {
                prefab = _succeed ? _prefab : null;
                error = _succeed ? null : "Intentional test prefab lookup failure.";
                return _succeed && prefab != null;
            }
        }

        private sealed class PassThroughLifecycleBinding : IPVZPlantLifecycleBinding
        {
            public bool TryBind(
                PVZRuntimePlantLifecycleBridge bridge,
                PVZRuntimePlantAdapter adapter,
                PVZRuntimePlantRecord record,
                PVZPlantEntityRuntimeHost entityHost)
            {
                return bridge.BindCommittedRecord(adapter, record) &&
                       bridge.BindEntityLifecycle(entityHost);
            }

            public void Detach(PVZRuntimePlantLifecycleBridge bridge)
            {
                bridge.DetachWithoutUnregister();
            }
        }

        private sealed class FailAfterRecordBinding : IPVZPlantLifecycleBinding
        {
            public bool TryBind(
                PVZRuntimePlantLifecycleBridge bridge,
                PVZRuntimePlantAdapter adapter,
                PVZRuntimePlantRecord record,
                PVZPlantEntityRuntimeHost entityHost)
            {
                Assert.IsTrue(bridge.BindCommittedRecord(adapter, record));
                return false;
            }

            public void Detach(PVZRuntimePlantLifecycleBridge bridge)
            {
                bridge.DetachWithoutUnregister();
                throw new System.InvalidOperationException(
                    "Intentional test detach failure.");
            }
        }

        private static PVZRuntimePlantAdapter CreateAdapter(
            PVZFusionRecipe[] recipes, out PVZBoardPlantRegistry board)
        {
            board = new PVZBoardPlantRegistry(5, 9);
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 9, 5, 1f, 1f);
            return new PVZRuntimePlantAdapter(
                board, layout,
                new PVZFusionRecipeDatabase(new PVZFusionRecipeConfig
                {
                    recipes = recipes ?? new PVZFusionRecipe[0]
                }));
        }

        [Test]
        public void TryCommitAndInstantiate_UsesInjectedPrefabAndRegistersRuntimeHost()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(null, out board);
            GameObject prefab = new GameObject("InjectedPlantPrefab");
            GameObject instance = null;
            try
            {
                Vector3 position = new Vector3(2.2f, -1.2f, 0f);
                PVZGridPlacementResult analysis;
                Assert.IsTrue(adapter.TryAnalyzePlacement(
                    position, 0, 0, false, false, false, false,
                    null, false, out analysis));

                PVZRuntimePlantCreationCoordinator coordinator =
                    new PVZRuntimePlantCreationCoordinator(
                        new TestPrefabProvider(prefab, true), adapter);
                string error;
                Assert.IsTrue(coordinator.TryCommitAndInstantiate(
                    position, Quaternion.identity, null, analysis, null,
                    out instance, out error), error);

                Assert.IsNotNull(instance);
                PVZPlantEntityRuntimeHost entityHost =
                    instance.GetComponent<PVZPlantEntityRuntimeHost>();
                PVZRuntimePlantLifecycleBridge bridge =
                    instance.GetComponent<PVZRuntimePlantLifecycleBridge>();
                Assert.IsNotNull(entityHost);
                Assert.AreEqual(0, entityHost.PlantType);
                Assert.AreEqual(2, entityHost.TheColumn);
                Assert.AreEqual(1, entityHost.TheRow);
                Assert.IsTrue(bridge.IsRegistered);
                Assert.AreEqual(1, adapter.RegisteredPlantCount);
            }
            finally
            {
                if (instance != null)
                    Object.DestroyImmediate(instance);
                Object.DestroyImmediate(prefab);
            }
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void TryCommitAndInstantiate_FusionReplacesOldRecordWithResolvedType()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(
                new[] { new PVZFusionRecipe { incoming = 1, existing = 0, result = 1000 } },
                out board);
            GameObject oldObject = new GameObject("OldPlant");
            GameObject prefab = new GameObject("InjectedFusionPrefab");
            GameObject instance = null;
            try
            {
                Vector3 position = new Vector3(2.2f, -1.2f, 0f);
                oldObject.transform.position = position;
                PVZRuntimePlantLifecycleBridge oldBridge =
                    oldObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                Assert.IsTrue(oldBridge.Initialize(adapter, 0));

                PVZGridPlacementResult analysis;
                Assert.IsTrue(adapter.TryAnalyzePlacement(
                    position, 1, 0, false, false, false, false,
                    null, false, out analysis));
                Assert.AreSame(oldBridge.Record.Placement, analysis.FusionTarget);

                PVZRuntimePlantCreationCoordinator coordinator =
                    new PVZRuntimePlantCreationCoordinator(
                        new TestPrefabProvider(prefab, true), adapter);
                string error;
                Assert.IsTrue(coordinator.TryCommitAndInstantiate(
                    position, Quaternion.identity, null, analysis, oldBridge,
                    out instance, out error), error);

                Assert.IsNotNull(instance);
                Assert.IsFalse(oldBridge.IsRegistered);
                Assert.AreEqual(1, adapter.RegisteredPlantCount);
                PVZRuntimePlantLifecycleBridge newBridge =
                    instance.GetComponent<PVZRuntimePlantLifecycleBridge>();
                Assert.IsTrue(newBridge.IsRegistered);
                Assert.AreEqual(1000, newBridge.Record.Handle.PlantType);
                Assert.AreSame(newBridge.Record, GetOnlyRecord(adapter, newBridge.Record.Handle));
            }
            finally
            {
                if (instance != null)
                    Object.DestroyImmediate(instance);
                Object.DestroyImmediate(oldObject);
                Object.DestroyImmediate(prefab);
            }
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void TryCommitAndInstantiate_FusionCopiesRecoveredRuntimeSnapshot()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(
                new[] { new PVZFusionRecipe { incoming = 1, existing = 0, result = 1000 } },
                out board);
            GameObject oldObject = new GameObject("OldPlantWithRuntimeState");
            GameObject prefab = new GameObject("InjectedFusionPrefabWithState");
            GameObject instance = null;
            try
            {
                Vector3 position = new Vector3(2.2f, -1.2f, 0f);
                oldObject.transform.position = position;
                PVZPlantEntityRuntimeHost oldHost =
                    oldObject.AddComponent<PVZPlantEntityRuntimeHost>();
                Assert.IsTrue(oldHost.SetPlantType(0));
                Assert.IsTrue(oldHost.SetGridPosition(2, 1));
                Assert.IsTrue(oldHost.SetRuntimeState(
                    true, false, false, true,
                    true, false, true,
                    true, 65f, 100f));

                PVZRuntimePlantLifecycleBridge oldBridge =
                    oldObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                Assert.IsTrue(oldBridge.Initialize(adapter, 0));
                Assert.IsTrue(oldBridge.BindEntityLifecycle(oldHost));

                oldHost.Removed += delegate(PVZPlantEntityRuntimeHost ignored)
                {
                    throw new System.InvalidOperationException(
                        "Intentional replaced host observer failure.");
                };

                PVZGridPlacementResult analysis;
                Assert.IsTrue(adapter.TryAnalyzePlacement(
                    position, 1, 0, false, false, false, false,
                    null, false, out analysis));
                PVZRuntimePlantCreationCoordinator coordinator =
                    new PVZRuntimePlantCreationCoordinator(
                        new TestPrefabProvider(prefab, true), adapter);
                string error;
                LogAssert.Expect(LogType.Exception,
                    new Regex("Intentional replaced host observer failure"));
                Assert.IsTrue(coordinator.TryCommitAndInstantiate(
                    position, Quaternion.identity, null, analysis, oldBridge,
                    out instance, out error), error);

                PVZPlantEntityRuntimeHost newHost =
                    instance.GetComponent<PVZPlantEntityRuntimeHost>();
                Assert.IsNotNull(newHost);
                Assert.AreEqual(1000, newHost.PlantType);
                Assert.AreEqual(2, newHost.TheColumn);
                Assert.AreEqual(1, newHost.TheRow);
                Assert.IsTrue(newHost.IsAsleep);
                Assert.IsFalse(newHost.IsWakingUp);
                Assert.IsTrue(newHost.IsOffGround);
                Assert.IsTrue(newHost.NativeState80);
                Assert.IsFalse(newHost.NativeState81);
                Assert.IsTrue(newHost.NativeState82);
                Assert.IsTrue(newHost.HasHealthComponent);
                Assert.AreEqual(65f, newHost.CurrentHealth);
                Assert.AreEqual(100f, newHost.MaxHealth);
                Assert.IsFalse(oldBridge.IsRegistered);
                Assert.IsNull(oldBridge.EntityHost);
                Assert.IsTrue(oldHost.IsRemoved);
                Assert.AreEqual(1, adapter.RegisteredPlantCount);

                // The replacement host remains live-bound after the old host
                // is removed. Subsequent runtime changes must update the new
                // committed placement snapshot, not the superseded record.
                Assert.IsTrue(newHost.SetRuntimeState(
                    false, true, false, false,
                    false, true, false,
                    true, 42f, 90f));
                PVZGridPlacementOccupant liveSnapshot = newBridge.Record.Placement;
                Assert.IsFalse(liveSnapshot.IsOffGround);
                Assert.IsFalse(liveSnapshot.IsBeingGrabbed);
                Assert.IsFalse(liveSnapshot.NativeState80);
                Assert.IsTrue(liveSnapshot.NativeState81);
                Assert.IsFalse(liveSnapshot.NativeState82);
                Assert.IsTrue(liveSnapshot.HasHealthComponent);
                Assert.AreEqual(42f, liveSnapshot.CurrentHealth);
                Assert.AreEqual(90f, liveSnapshot.MaxHealth);
            }
            finally
            {
                if (instance != null)
                    Object.DestroyImmediate(instance);
                Object.DestroyImmediate(oldObject);
                Object.DestroyImmediate(prefab);
            }
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void TryCommitAndInstantiate_LifecycleBindingFailureRestoresOldRecord()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(
                new[] { new PVZFusionRecipe { incoming = 1, existing = 0, result = 1000 } },
                out board);
            GameObject oldObject = new GameObject("OldPlantRollbackTarget");
            GameObject prefab = new GameObject("InjectedFusionPrefabRollback");
            try
            {
                Vector3 position = new Vector3(2.2f, -1.2f, 0f);
                oldObject.transform.position = position;
                PVZPlantEntityRuntimeHost oldHost =
                    oldObject.AddComponent<PVZPlantEntityRuntimeHost>();
                Assert.IsTrue(oldHost.SetPlantType(0));
                Assert.IsTrue(oldHost.SetGridPosition(2, 1));
                Assert.IsTrue(oldHost.SetRuntimeState(
                    true, false, false, true,
                    true, false, true,
                    true, 72f, 100f));
                PVZRuntimePlantLifecycleBridge oldBridge =
                    oldObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                Assert.IsTrue(oldBridge.Initialize(adapter, 0));
                Assert.IsTrue(oldBridge.BindEntityLifecycle(oldHost));
                PVZRuntimePlantRecord previousRecord = oldBridge.Record;

                PVZGridPlacementResult analysis;
                Assert.IsTrue(adapter.TryAnalyzePlacement(
                    position, 1, 0, false, false, false, false,
                    null, false, out analysis));
                PVZRuntimePlantCreationCoordinator coordinator =
                    new PVZRuntimePlantCreationCoordinator(
                        new TestPrefabProvider(prefab, true), adapter,
                        new FailAfterRecordBinding());
                GameObject instance;
                string error;
                Assert.IsFalse(coordinator.TryCommitAndInstantiate(
                    position, Quaternion.identity, null, analysis, oldBridge,
                    out instance, out error));
                Assert.IsNull(instance);
                Assert.IsNotEmpty(error);
                StringAssert.Contains("Lifecycle detach failed", error);
                Assert.IsTrue(oldBridge.IsRegistered);
                Assert.AreSame(previousRecord, oldBridge.Record);
                Assert.AreSame(oldHost, oldBridge.EntityHost);
                Assert.IsFalse(oldHost.IsRemoved);
                Assert.AreEqual(0, oldHost.PlantType);
                Assert.AreEqual(2, oldHost.TheColumn);
                Assert.AreEqual(1, oldHost.TheRow);
                Assert.IsTrue(oldHost.IsAsleep);
                Assert.IsTrue(oldHost.IsOffGround);
                Assert.IsTrue(oldHost.NativeState80);
                Assert.IsFalse(oldHost.NativeState81);
                Assert.IsTrue(oldHost.NativeState82);
                Assert.AreEqual(72f, oldHost.CurrentHealth);
                Assert.AreEqual(100f, oldHost.MaxHealth);
                Assert.AreSame(previousRecord,
                    GetOnlyRecord(adapter, previousRecord.Handle));
                Assert.AreEqual(1, adapter.RegisteredPlantCount);
                Assert.IsFalse(oldObject == null);
            }
            finally
            {
                Object.DestroyImmediate(oldObject);
                Object.DestroyImmediate(prefab);
            }
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void TryCommitAndInstantiate_ComponentInitializationFailureLeavesBoardUncommitted()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(null, out board);
            GameObject prefab = new GameObject("PrefabForComponentInitFailure");
            GameObject templates = new GameObject("FailingComponentTemplates");
            templates.SetActive(false);
            PVZPlantRuntimeComponentProfile profile =
                ScriptableObject.CreateInstance<PVZPlantRuntimeComponentProfile>();
            try
            {
                PVZCoordinatorFailingInitComponent template =
                    templates.AddComponent<PVZCoordinatorFailingInitComponent>();
                profile.componentTemplates = new PVZEntityComponentRuntime[] { template };

                Vector3 position = new Vector3(2.2f, -1.2f, 0f);
                PVZGridPlacementResult analysis;
                Assert.IsTrue(adapter.TryAnalyzePlacement(
                    position, 0, 0, false, false, false, false,
                    null, false, out analysis));
                PVZRuntimePlantCreationCoordinator coordinator =
                    new PVZRuntimePlantCreationCoordinator(
                        new TestPrefabProvider(prefab, true), adapter,
                        new PassThroughLifecycleBinding(),
                        new PVZCoordinatorComponentProfileProvider(profile, true));

                GameObject instance;
                string error;
                LogAssert.Expect(LogType.Exception,
                    new Regex("Intentional component initialization failure"));
                Assert.IsFalse(coordinator.TryCommitAndInstantiate(
                    position, Quaternion.identity, null, analysis, null,
                    out instance, out error));
                Assert.IsNull(instance);
                Assert.IsNotEmpty(error);
                Assert.AreEqual(0, adapter.RegisteredPlantCount);
                Assert.IsFalse(analysis.IsCommitted);
            }
            finally
            {
                Object.DestroyImmediate(profile);
                Object.DestroyImmediate(templates);
                Object.DestroyImmediate(prefab);
            }
        }

        [Test]
        public void TryCommitAndInstantiate_ComponentProfileLookupFailureLeavesBoardUncommitted()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(null, out board);
            GameObject prefab = new GameObject("PrefabForMissingComponentProfile");
            try
            {
                Vector3 position = new Vector3(2.2f, -1.2f, 0f);
                PVZGridPlacementResult analysis;
                Assert.IsTrue(adapter.TryAnalyzePlacement(
                    position, 0, 0, false, false, false, false,
                    null, false, out analysis));
                PVZRuntimePlantCreationCoordinator coordinator =
                    new PVZRuntimePlantCreationCoordinator(
                        new TestPrefabProvider(prefab, true), adapter,
                        new PVZPlantLifecycleBinding(),
                        new PVZCoordinatorComponentProfileProvider(null, false));

                GameObject instance;
                string error;
                Assert.IsFalse(coordinator.TryCommitAndInstantiate(
                    position, Quaternion.identity, null, analysis, null,
                    out instance, out error));
                Assert.IsNull(instance);
                StringAssert.Contains("component profile lookup failure", error);
                Assert.AreEqual(0, adapter.RegisteredPlantCount);
                Assert.IsFalse(analysis.IsCommitted);
            }
            finally
            {
                Object.DestroyImmediate(prefab);
            }
        }

        [Test]
        public void TryCommitAndInstantiate_PrefabLookupFailureLeavesPlacementUncommitted()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(null, out board);
            GameObject prefab = new GameObject("UnusedPrefab");
            try
            {
                Vector3 position = new Vector3(2.2f, -1.2f, 0f);
                PVZGridPlacementResult analysis;
                Assert.IsTrue(adapter.TryAnalyzePlacement(
                    position, 0, 0, false, false, false, false,
                    null, false, out analysis));
                PVZRuntimePlantCreationCoordinator coordinator =
                    new PVZRuntimePlantCreationCoordinator(
                        new TestPrefabProvider(prefab, false), adapter);
                GameObject instance;
                string error;
                Assert.IsFalse(coordinator.TryCommitAndInstantiate(
                    position, Quaternion.identity, null, analysis, null,
                    out instance, out error));
                Assert.IsNull(instance);
                Assert.IsNotEmpty(error);
                Assert.AreEqual(0, adapter.RegisteredPlantCount);
                Assert.IsFalse(analysis.IsCommitted);
            }
            finally
            {
                Object.DestroyImmediate(prefab);
            }
        }

        private static PVZRuntimePlantRecord GetOnlyRecord(
            PVZRuntimePlantAdapter adapter, PVZBoardPlantHandle handle)
        {
            PVZRuntimePlantRecord record;
            Assert.IsTrue(adapter.TryGetRecord(handle, out record));
            return record;
        }
    }
}
