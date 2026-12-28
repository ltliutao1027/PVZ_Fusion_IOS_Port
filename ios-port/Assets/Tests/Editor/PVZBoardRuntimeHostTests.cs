using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZBoardRuntimeHostTests
    {
        private GameObject _boardObject;
        private GameObject _zombieObject;
        private PVZBoardRuntimeHost _board;
        private PVZZombieEntityRuntimeHost _zombie;
        private float _originalTimeScale;

        [SetUp]
        public void SetUp()
        {
            _originalTimeScale = Time.timeScale;
            _boardObject = new GameObject("board-loss-policy-test");
            _zombieObject = new GameObject("board-loss-zombie-test");
            _board = _boardObject.AddComponent<PVZBoardRuntimeHost>();
            _zombie = _zombieObject.AddComponent<PVZZombieEntityRuntimeHost>();
            _zombie.Team = PVZEntityTeam.AI;
            _zombie.ThreatPredicate = delegate { return true; };
        }

        [TearDown]
        public void TearDown()
        {
            Time.timeScale = _originalTimeScale;
            if (_boardObject != null) Object.DestroyImmediate(_boardObject);
            if (_zombieObject != null) Object.DestroyImmediate(_zombieObject);
        }

        [Test]
        public void PlantLookup_ResolvesBothCellsOfCobCannonFootprint()
        {
            GameObject plantObject = new GameObject("cob-cannon-footprint-test");
            try
            {
                PVZPlantEntityRuntimeHost plant = plantObject.AddComponent<PVZPlantEntityRuntimeHost>();
                Assert.IsTrue(plant.SetPlantType(47));
                plant.Board = _board;
                Assert.IsTrue(plant.SetGridPosition(3, 2));

                PVZPlantEntityRuntimeHost found;
                Assert.IsTrue(_board.TryGetPlantAtCell(3, 2, out found));
                Assert.AreSame(plant, found);
                Assert.IsTrue(_board.TryGetPlantAtCell(4, 2, out found));
                Assert.AreSame(plant, found);
                Assert.IsFalse(_board.TryGetPlantAtCell(5, 2, out found));
            }
            finally
            {
                Object.DestroyImmediate(plantObject);
            }
        }

        [Test]
        public void MovePlantToGrid_RejectsCobCannonFootprintOutsideBoard()
        {
            GameObject plantObject = new GameObject("cob-cannon-move-boundary-test");
            try
            {
                PVZPlantEntityRuntimeHost plant = plantObject.AddComponent<PVZPlantEntityRuntimeHost>();
                Assert.IsTrue(plant.SetPlantType(47));
                plant.Board = _board;
                Assert.IsTrue(plant.SetGridPosition(3, 2));
                plant.SetRuntimeState(false, false, true, false, false, false, false,
                    true, 100f, 100f);
                _board.SetRuntimeState(PVZBoardStatus.InGame, false);

                Assert.IsFalse(_board.TryMovePlantToGrid(plant, new Vector2Int(9, 2)));
                Assert.AreEqual(3, plant.TheColumn);
                Assert.AreEqual(2, plant.TheRow);
            }
            finally
            {
                Object.DestroyImmediate(plantObject);
            }
        }

        [Test]
        public void MovePlantToGrid_RejectsOverlapInSecondCobCannonCell()
        {
            GameObject movingObject = new GameObject("cob-cannon-moving-test");
            GameObject blockerObject = new GameObject("cob-cannon-destination-blocker-test");
            try
            {
                PVZPlantEntityRuntimeHost moving = movingObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZPlantEntityRuntimeHost blocker = blockerObject.AddComponent<PVZPlantEntityRuntimeHost>();
                Assert.IsTrue(moving.SetPlantType(47));
                Assert.IsTrue(blocker.SetPlantType(0));
                moving.Board = _board;
                blocker.Board = _board;
                Assert.IsTrue(moving.SetGridPosition(1, 2));
                Assert.IsTrue(blocker.SetGridPosition(4, 2));
                moving.SetRuntimeState(false, false, true, false, false, false, false,
                    true, 100f, 100f);
                _board.SetRuntimeState(PVZBoardStatus.InGame, false);

                Assert.IsFalse(_board.TryMovePlantToGrid(moving, new Vector2Int(3, 2)));
                Assert.AreEqual(1, moving.TheColumn);
                Assert.AreEqual(2, moving.TheRow);
            }
            finally
            {
                Object.DestroyImmediate(blockerObject);
                Object.DestroyImmediate(movingObject);
            }
        }

        [Test]
        public void MovePlantToGrid_AllowsCobCannonWhenBothDestinationCellsAreFree()
        {
            GameObject plantObject = new GameObject("cob-cannon-move-free-test");
            try
            {
                PVZPlantEntityRuntimeHost plant = plantObject.AddComponent<PVZPlantEntityRuntimeHost>();
                Assert.IsTrue(plant.SetPlantType(47));
                plant.Board = _board;
                Assert.IsTrue(plant.SetGridPosition(1, 2));
                plant.SetRuntimeState(false, false, true, false, false, false, false,
                    true, 100f, 100f);
                _board.SetRuntimeState(PVZBoardStatus.InGame, false);

                Assert.IsTrue(_board.TryMovePlantToGrid(plant, new Vector2Int(3, 2)));
                Assert.AreEqual(3, plant.TheColumn);
                PVZPlantEntityRuntimeHost found;
                Assert.IsTrue(_board.TryGetPlantAtCell(3, 2, out found));
                Assert.AreSame(plant, found);
                Assert.IsTrue(_board.TryGetPlantAtCell(4, 2, out found));
                Assert.AreSame(plant, found);
            }
            finally
            {
                Object.DestroyImmediate(plantObject);
            }
        }

        [Test]
        public void MovePlantToGrid_ClearsGrabbedStateAndPublishesCommitOnlyAfterSuccess()
        {
            GameObject plantObject = new GameObject("plant-move-commit-state-test");
            try
            {
                PVZPlantEntityRuntimeHost plant = plantObject.AddComponent<PVZPlantEntityRuntimeHost>();
                Assert.IsTrue(plant.SetPlantType(0));
                plant.Board = _board;
                Assert.IsTrue(plant.SetGridPosition(1, 2));
                Assert.IsTrue(plant.SetRuntimeState(false, false, true, false,
                    false, false, true, true, 100f, 100f));
                _board.SetRuntimeState(PVZBoardStatus.InGame, false);

                int committed = 0;
                PVZPlantEntityRuntimeHost committedPlant = null;
                _board.PlantMoveCommitted += delegate(PVZBoardRuntimeHost board,
                    PVZPlantEntityRuntimeHost moved)
                {
                    Assert.AreSame(_board, board);
                    committed++;
                    committedPlant = moved;
                };

                Assert.IsTrue(_board.TryMovePlantToGrid(plant, new Vector2Int(2, 2)));

                Assert.IsFalse(plant.IsBeingGrabbed);
                Assert.IsTrue(plant.NativeState82);
                Assert.AreEqual(1, committed);
                Assert.AreSame(plant, committedPlant);
            }
            finally
            {
                Object.DestroyImmediate(plantObject);
            }
        }

        [Test]
        public void MovePlantToGrid_FailedMoveKeepsGrabbedStateAndDoesNotPublishCommit()
        {
            GameObject movingObject = new GameObject("plant-move-failed-state-test");
            GameObject blockerObject = new GameObject("plant-move-failed-blocker-test");
            try
            {
                PVZPlantEntityRuntimeHost moving = movingObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZPlantEntityRuntimeHost blocker = blockerObject.AddComponent<PVZPlantEntityRuntimeHost>();
                Assert.IsTrue(moving.SetPlantType(0));
                Assert.IsTrue(blocker.SetPlantType(0));
                moving.Board = _board;
                blocker.Board = _board;
                Assert.IsTrue(moving.SetGridPosition(1, 2));
                Assert.IsTrue(blocker.SetGridPosition(2, 2));
                Assert.IsTrue(moving.SetRuntimeState(false, false, true, false,
                    false, false, true, true, 100f, 100f));
                _board.SetRuntimeState(PVZBoardStatus.InGame, false);

                int committed = 0;
                _board.PlantMoveCommitted += delegate { committed++; };

                Assert.IsFalse(_board.TryMovePlantToGrid(moving, new Vector2Int(2, 2)));
                Assert.IsTrue(moving.IsBeingGrabbed);
                Assert.IsTrue(moving.NativeState82);
                Assert.AreEqual(0, committed);
                Assert.AreEqual(1, moving.TheColumn);
            }
            finally
            {
                Object.DestroyImmediate(blockerObject);
                Object.DestroyImmediate(movingObject);
            }
        }

        [Test]
        public void TryCopyResolvedRuntimeSnapshotTo_CopiesOnlyRecoveredPlantFields()
        {
            GameObject sourceObject = new GameObject("resolved-snapshot-source");
            GameObject targetObject = new GameObject("resolved-snapshot-target");
            try
            {
                PVZPlantEntityRuntimeHost source =
                    sourceObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZPlantEntityRuntimeHost target =
                    targetObject.AddComponent<PVZPlantEntityRuntimeHost>();
                source.Board = _board;
                Assert.IsTrue(source.SetPlantType(47));
                Assert.IsTrue(source.SetGridPosition(3, 2));
                Assert.IsTrue(source.SetRuntimeState(true, false, true, false,
                    true, false, true, true, 75f, 100f));

                Assert.IsTrue(source.TryCopyResolvedRuntimeSnapshotTo(
                    target, 1000, 4, 3));

                Assert.AreEqual(1000, target.PlantType);
                Assert.AreSame(_board, target.Board);
                Assert.AreEqual(4, target.TheColumn);
                Assert.AreEqual(3, target.TheRow);
                Assert.IsTrue(target.IsAsleep);
                Assert.IsFalse(target.IsWakingUp);
                Assert.IsFalse(target.IsBeingGrabbed);
                Assert.IsTrue(target.NativeState80);
                Assert.IsFalse(target.NativeState81);
                Assert.IsTrue(target.NativeState82);
                Assert.AreEqual(75f, target.CurrentHealth);
                Assert.AreEqual(100f, target.MaxHealth);
            }
            finally
            {
                Object.DestroyImmediate(targetObject);
                Object.DestroyImmediate(sourceObject);
            }
        }

        [Test]
        public void TryCopyResolvedRuntimeSnapshotTo_AllowsAdapterOwnedEntitiesWithoutBoardHost()
        {
            GameObject sourceObject = new GameObject("adapter-owned-snapshot-source");
            GameObject targetObject = new GameObject("adapter-owned-snapshot-target");
            try
            {
                PVZPlantEntityRuntimeHost source =
                    sourceObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZPlantEntityRuntimeHost target =
                    targetObject.AddComponent<PVZPlantEntityRuntimeHost>();
                Assert.IsTrue(source.SetPlantType(1));
                Assert.IsTrue(source.SetGridPosition(2, 1));
                Assert.IsTrue(source.SetRuntimeState(false, false, false, false,
                    false, true, false, true, 30f, 60f));

                Assert.IsTrue(source.TryCopyResolvedRuntimeSnapshotTo(
                    target, 1000, 3, 1));
                Assert.IsNull(target.Board);
                Assert.AreEqual(1000, target.PlantType);
                Assert.AreEqual(3, target.TheColumn);
                Assert.AreEqual(1, target.TheRow);
                Assert.IsTrue(target.NativeState81);
                Assert.AreEqual(30f, target.CurrentHealth);
            }
            finally
            {
                Object.DestroyImmediate(targetObject);
                Object.DestroyImmediate(sourceObject);
            }
        }

        [Test]
        public void TryCopyResolvedRuntimeSnapshotTo_RejectsDifferentBoardWithoutMutation()
        {
            GameObject otherBoardObject = new GameObject("resolved-snapshot-other-board");
            GameObject sourceObject = new GameObject("resolved-snapshot-source-reject");
            GameObject targetObject = new GameObject("resolved-snapshot-target-reject");
            try
            {
                PVZBoardRuntimeHost otherBoard =
                    otherBoardObject.AddComponent<PVZBoardRuntimeHost>();
                PVZPlantEntityRuntimeHost source =
                    sourceObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZPlantEntityRuntimeHost target =
                    targetObject.AddComponent<PVZPlantEntityRuntimeHost>();
                source.Board = _board;
                target.Board = otherBoard;
                Assert.IsTrue(source.SetPlantType(0));
                Assert.IsTrue(source.SetGridPosition(1, 1));

                Assert.IsFalse(source.TryCopyResolvedRuntimeSnapshotTo(target));
                Assert.AreEqual(-1, target.PlantType);
                Assert.AreSame(otherBoard, target.Board);
                Assert.AreEqual(0, target.TheColumn);
                Assert.AreEqual(0, target.TheRow);
            }
            finally
            {
                Object.DestroyImmediate(targetObject);
                Object.DestroyImmediate(sourceObject);
                Object.DestroyImmediate(otherBoardObject);
            }
        }

        [Test]
        public void TryRetireReplacedPlant_RequiresRegisteredReplacementAndRetiresOnlyOldPlant()
        {
            GameObject oldObject = new GameObject("replaced-plant-old");
            GameObject newObject = new GameObject("replaced-plant-new");
            try
            {
                PVZPlantEntityRuntimeHost oldPlant = oldObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZPlantEntityRuntimeHost newPlant = newObject.AddComponent<PVZPlantEntityRuntimeHost>();
                oldPlant.Board = _board;
                newPlant.Board = _board;
                Assert.IsTrue(oldPlant.SetGridPosition(2, 1));
                Assert.IsTrue(newPlant.SetGridPosition(2, 1));

                int removed = 0;
                int died = 0;
                oldPlant.Removed += delegate { removed++; };
                oldPlant.Died += delegate { died++; };

                Assert.IsTrue(_board.TryRetireReplacedPlant(oldPlant, newPlant));

                Assert.IsTrue(oldPlant.IsRemoved);
                Assert.IsFalse(oldPlant.IsDead);
                Assert.AreEqual(1, removed);
                Assert.AreEqual(0, died);
                PVZPlantEntityRuntimeHost found;
                Assert.IsTrue(_board.TryGetPlantAtCell(2, 1, out found));
                Assert.AreSame(newPlant, found);
            }
            finally
            {
                Object.DestroyImmediate(newObject);
                Object.DestroyImmediate(oldObject);
            }
        }

        [Test]
        public void TryRetireReplacedPlant_RejectsUnregisteredReplacementWithoutRetiringOldPlant()
        {
            GameObject oldObject = new GameObject("replaced-plant-old-unregistered-test");
            GameObject newObject = new GameObject("replaced-plant-new-unregistered-test");
            try
            {
                PVZPlantEntityRuntimeHost oldPlant = oldObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZPlantEntityRuntimeHost newPlant = newObject.AddComponent<PVZPlantEntityRuntimeHost>();
                oldPlant.Board = _board;
                Assert.IsTrue(oldPlant.SetGridPosition(2, 1));

                Assert.IsFalse(_board.TryRetireReplacedPlant(oldPlant, newPlant));
                Assert.IsFalse(oldPlant.IsRemoved);
                PVZPlantEntityRuntimeHost found;
                Assert.IsTrue(_board.TryGetPlantAtCell(2, 1, out found));
                Assert.AreSame(oldPlant, found);
            }
            finally
            {
                Object.DestroyImmediate(newObject);
                Object.DestroyImmediate(oldObject);
            }
        }

        [Test]
        public void PlantLookup_UnknownPlantTypeKeepsAnchorOnlyCompatibility()
        {
            GameObject plantObject = new GameObject("unknown-plant-footprint-test");
            try
            {
                PVZPlantEntityRuntimeHost plant = plantObject.AddComponent<PVZPlantEntityRuntimeHost>();
                plant.Board = _board;
                Assert.IsTrue(plant.SetGridPosition(3, 2));

                PVZPlantEntityRuntimeHost found;
                Assert.IsTrue(_board.TryGetPlantAtCell(3, 2, out found));
                Assert.IsFalse(_board.TryGetPlantAtCell(4, 2, out found));
            }
            finally
            {
                Object.DestroyImmediate(plantObject);
            }
        }

        [Test]
        public void InGame_ThreatAiZombie_TransitionsToDefeat()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            int callbacks = 0;
            _board.DefeatTransitionRequested += delegate { callbacks++; };

            Assert.IsTrue(_board.TryLoseFromZombie(_zombie));

            Assert.AreEqual(PVZBoardStatus.Defeat, _board.Status);
            Assert.AreEqual(1, callbacks);
        }

        [Test]
        public void InGame_ExecutesDefeatSideEffectsInRecoveredNativeOrder()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            System.Collections.Generic.List<string> calls =
                new System.Collections.Generic.List<string>();
            _board.DefeatEffects = new PVZBoardDefeatTransitionEffects
            {
                ResetBoardInput = delegate { calls.Add("input"); },
                PauseScaledTime = delegate { calls.Add("time"); },
                DisposeHealthDisplay = delegate { calls.Add("health"); },
                PauseMusic = delegate { calls.Add("music"); },
                NotifyLevelDataOfLoss = delegate { calls.Add("level"); },
                PopAllMenus = delegate { calls.Add("pop"); },
                PushLoseMenu = delegate { calls.Add("push"); },
                BindLoseMenuToBoard = delegate { calls.Add("bind"); },
                PlayRollInSound = delegate { calls.Add("sound"); }
            };

            Assert.IsTrue(_board.TryLoseFromZombie(_zombie));

            CollectionAssert.AreEqual(new[]
            {
                "input", "time", "health", "music", "level",
                "pop", "push", "bind", "sound"
            }, calls);
            Assert.AreEqual(PVZBoardStatus.Defeat, _board.Status);
        }

        [Test]
        public void AlreadyDefeatedBoard_DoesNotRepeatDefeatSideEffects()
        {
            _board.SetRuntimeState(PVZBoardStatus.Defeat, false);
            int calls = 0;
            _board.DefeatEffects = new PVZBoardDefeatTransitionEffects
            {
                ResetBoardInput = delegate { calls++; }
            };

            Assert.IsTrue(_board.TryLoseFromZombie(_zombie));
            Assert.AreEqual(0, calls);
        }

        [Test]
        public void DefaultDefeatEffects_ResetBoardInputToNone()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            Assert.IsTrue(_board.BoardInput.ChangeInputType(PVZBoardInputType.Planting, null));
            Assert.AreEqual(PVZBoardInputType.Planting, _board.BoardInput.CurrentInputType);

            Assert.IsTrue(_board.TryLoseFromZombie(_zombie));

            Assert.AreEqual(PVZBoardInputType.None, _board.BoardInput.CurrentInputType);
        }

        [Test]
        public void BoardInput_UnsupportedModesAreRejectedWithoutChangingState()
        {
            PVZBoardInputRuntime input = new PVZBoardInputRuntime();
            Assert.IsFalse(input.ChangeInputType(PVZBoardInputType.Planting, null));
            Assert.AreEqual(PVZBoardInputType.None, input.CurrentInputType);
        }


        private sealed class RecordingLevelData : PVZLevelDataRuntime
        {
            public PVZBoardRuntimeHost ReceivedBoard;
            public int Calls;

            public override void OnBoardLose(PVZBoardRuntimeHost board)
            {
                ReceivedBoard = board;
                Calls++;
            }
        }

        [Test]
        public void DefaultDefeatEffects_DispatchLevelDataLossCallback()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            RecordingLevelData levelData = new RecordingLevelData();
            _board.LevelData = levelData;

            Assert.IsTrue(_board.TryLoseFromZombie(_zombie));

            Assert.AreEqual(1, levelData.Calls);
            Assert.AreSame(_board, levelData.ReceivedBoard);
        }

        [Test]
        public void DefaultDefeatEffects_PauseUnityScaledTime()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            Time.timeScale = 1f;

            Assert.IsTrue(_board.TryLoseFromZombie(_zombie));

            Assert.AreEqual(0f, Time.timeScale);
        }


        [Test]
        public void BoardAudioRuntime_RejectsMissingAudioReferences()
        {
            GameObject audioObject = new GameObject("board-audio-runtime-test");
            try
            {
                PVZBoardAudioRuntime audio = audioObject.AddComponent<PVZBoardAudioRuntime>();
                Assert.IsFalse(audio.PauseMusic());
                Assert.IsFalse(audio.PlayRollInSound());
            }
            finally
            {
                Object.DestroyImmediate(audioObject);
            }
        }


        private sealed class RecordingHealthTarget : IPVZBoardHealthDisplayTargetRuntime
        {
            public int HideCalls;
            public int DetachCalls;
            public string CallOrder;
            public void Hide() { HideCalls++; CallOrder = (CallOrder == null ? "" : CallOrder + ",") + "Hide"; }
            public void Detach() { DetachCalls++; CallOrder = (CallOrder == null ? "" : CallOrder + ",") + "Detach"; }
        }


        private sealed class RecordingPlantHealthView : MonoBehaviour, IPVZPlantHealthViewRuntime
        {
            public int HideCalls;
            public void Hide() { HideCalls++; }
        }

        [Test]
        public void BoardHealthDisplayRuntime_RejectsDuplicateEntityAndTargetRegistrations()
        {
            GameObject ownerObject = new GameObject("health-display-duplicate-owner");
            RecordingHealthTarget first = new RecordingHealthTarget();
            RecordingHealthTarget second = new RecordingHealthTarget();
            object entity = new object();
            object otherEntity = new object();
            try
            {
                PVZBoardHealthDisplayRuntime owner =
                    ownerObject.AddComponent<PVZBoardHealthDisplayRuntime>();
                Assert.IsTrue(owner.RegisterTarget(entity, first));
                Assert.IsFalse(owner.RegisterTarget(entity, second),
                    "An entity must not replace its existing target.");
                Assert.IsFalse(owner.RegisterTarget(otherEntity, first),
                    "A target must not be owned by two entities.");
                Assert.AreEqual(1, owner.TargetCount);

                owner.Dispose();
                Assert.AreEqual(1, first.DetachCalls);
                Assert.AreEqual(1, first.HideCalls);
                Assert.AreEqual(0, second.DetachCalls);
                Assert.AreEqual(0, second.HideCalls);
            }
            finally
            {
                Object.DestroyImmediate(ownerObject);
            }
        }

        [Test]
        public void BoardHealthDisplayRuntime_RejectsDuplicateTypedRegistrationBeforeBinding()
        {
            GameObject ownerObject = new GameObject("health-display-typed-owner");
            GameObject entityObject = new GameObject("health-display-typed-entity");
            GameObject firstTargetObject = new GameObject("health-display-first-target");
            GameObject secondTargetObject = new GameObject("health-display-second-target");
            try
            {
                PVZBoardHealthDisplayRuntime owner =
                    ownerObject.AddComponent<PVZBoardHealthDisplayRuntime>();
                PVZPlantEntityRuntimeHost plant =
                    entityObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZHealthComponentRuntime health =
                    entityObject.AddComponent<PVZHealthComponentRuntime>();
                Assert.IsTrue(health.RefreshArmor());
                PVZBoardHealthDisplayTargetRuntime first =
                    firstTargetObject.AddComponent<PVZBoardHealthDisplayTargetRuntime>();
                PVZBoardHealthDisplayTargetRuntime second =
                    secondTargetObject.AddComponent<PVZBoardHealthDisplayTargetRuntime>();

                Assert.IsTrue(owner.RegisterTarget(plant, first, null, null));
                Assert.IsFalse(owner.RegisterTarget(plant, second, null, null));
                Assert.IsFalse(second.IsRegistered);
                Assert.AreEqual(1, owner.TargetCount);
                Assert.AreEqual(0, owner.DirtyCount);

                plant.NotifyMoved(Vector3.right);
                Assert.AreEqual(1, owner.DirtyCount);
                IPVZBoardHealthDisplayTargetRuntime dirty;
                Assert.IsTrue(owner.TryDequeueDirty(out dirty));
                Assert.AreSame(first, dirty);
                owner.Dispose();
            }
            finally
            {
                Object.DestroyImmediate(secondTargetObject);
                Object.DestroyImmediate(firstTargetObject);
                Object.DestroyImmediate(entityObject);
                Object.DestroyImmediate(ownerObject);
            }
        }

        [Test]
        public void BoardHealthDisplayRuntime_UnregistersTargetAndDropsPendingRefresh()
        {
            GameObject ownerObject = new GameObject("health-display-unregister-owner");
            RecordingHealthTarget target = new RecordingHealthTarget();
            object entity = new object();
            try
            {
                PVZBoardHealthDisplayRuntime owner =
                    ownerObject.AddComponent<PVZBoardHealthDisplayRuntime>();
                Assert.IsTrue(owner.RegisterTarget(entity, target));
                Assert.IsTrue(owner.MarkDirty(target));

                Assert.IsTrue(owner.UnregisterTarget(entity));
                Assert.IsFalse(owner.UnregisterTarget(entity));
                Assert.AreEqual(0, owner.TargetCount);
                Assert.AreEqual(0, owner.DirtyCount);
                Assert.AreEqual(1, target.DetachCalls);
                Assert.AreEqual(1, target.HideCalls);
                Assert.AreEqual("Detach,Hide", target.CallOrder);
            }
            finally
            {
                Object.DestroyImmediate(ownerObject);
            }
        }

        public void BoardHealthDisplayTarget_QueuesRefreshAndUnsubscribesOnDispose()
        {
            GameObject entityObject = new GameObject("health-target-entity");
            GameObject targetObject = new GameObject("health-target-runtime");
            GameObject viewObject = new GameObject("health-target-view");
            GameObject textObject = new GameObject("health-target-zombie-text");
            try
            {
                PVZPlantEntityRuntimeHost plant = entityObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZHealthComponentRuntime health = entityObject.AddComponent<PVZHealthComponentRuntime>();
                PVZFirstArmorComponentRuntime armor = entityObject.AddComponent<PVZFirstArmorComponentRuntime>();
                PVZSecondArmorComponentRuntime shield = entityObject.AddComponent<PVZSecondArmorComponentRuntime>();
                Assert.IsTrue(health.RefreshArmor());

                RecordingPlantHealthView view = viewObject.AddComponent<RecordingPlantHealthView>();
                PVZBoardHealthDisplayTargetRuntime target =
                    targetObject.AddComponent<PVZBoardHealthDisplayTargetRuntime>();
                PVZBoardHealthDisplayRuntime owner = targetObject.AddComponent<PVZBoardHealthDisplayRuntime>();
                Assert.IsTrue(owner.RegisterTarget(plant, target, view, textObject));
                Assert.AreEqual(1, owner.TargetCount);
                Assert.IsTrue(target.IsRegistered);

                plant.NotifyMoved(Vector3.right);
                plant.NotifyMoved(Vector3.left);
                Assert.AreEqual(1, owner.DirtyCount, "Repeated movement notifications must be coalesced.");
                IPVZBoardHealthDisplayTargetRuntime dirty;
                Assert.IsTrue(owner.TryDequeueDirty(out dirty));
                Assert.AreSame(target, dirty);
                Assert.AreEqual(0, owner.DirtyCount);

                health.ApplyDamage(5f);
                health.ApplyDamage(5f);
                Assert.AreEqual(1, owner.DirtyCount, "Health and armor changes must coalesce to one pending target.");
                owner.Dispose();
                Assert.IsFalse(target.IsRegistered);
                Assert.AreEqual(1, view.HideCalls);
                Assert.IsFalse(textObject.activeSelf);
                Assert.AreEqual(0, owner.DirtyCount);

                int afterDispose = owner.DirtyCount;
                plant.NotifyMoved(Vector3.right);
                health.ApplyDamage(5f);
                Assert.AreEqual(afterDispose, owner.DirtyCount);
            }
            finally
            {
                Object.DestroyImmediate(targetObject);
                Object.DestroyImmediate(viewObject);
                Object.DestroyImmediate(textObject);
                Object.DestroyImmediate(entityObject);
            }
        }

        [Test]
        public void BoardHealthDisplayRuntime_DisposesTargetsPoolsAndUiParentOnce()
        {
            GameObject owner = new GameObject("board-health-display-owner");
            GameObject parent = new GameObject("board-health-display-ui");
            RecordingHealthTarget target = new RecordingHealthTarget();
            object entity = new object();
            try
            {
                PVZBoardHealthDisplayRuntime runtime = owner.AddComponent<PVZBoardHealthDisplayRuntime>();
                runtime.Configure(parent.transform);
                Assert.IsTrue(runtime.RegisterTarget(entity, target));
                Assert.IsTrue(runtime.MarkDirty(target));
                Assert.IsTrue(runtime.PushPlantView(new object()));
                Assert.IsTrue(runtime.PushZombieText(new object()));

                runtime.Dispose();

                Assert.IsTrue(runtime.IsDisposed);
                Assert.AreEqual(1, target.HideCalls);
                Assert.AreEqual(1, target.DetachCalls);
                Assert.AreEqual("Detach,Hide", target.CallOrder);
                Assert.AreEqual(0, runtime.TargetCount);
                Assert.AreEqual(0, runtime.DirtyCount);
                Assert.AreEqual(0, runtime.PlantPoolCount);
                Assert.AreEqual(0, runtime.ZombiePoolCount);
                Assert.IsTrue(parent == null);
                runtime.Dispose();
                Assert.AreEqual(1, target.HideCalls);
                Assert.AreEqual(1, target.DetachCalls);
            }
            finally
            {
                if (owner != null) Object.DestroyImmediate(owner);
                if (parent != null) Object.DestroyImmediate(parent);
            }
        }


        [Test]
        public void BoardDefeatTransition_DisposesBoundHealthDisplayRuntime()
        {
            GameObject runtimeObject = new GameObject("board-health-display-runtime-binding");
            GameObject parent = new GameObject("board-health-display-runtime-parent");
            try
            {
                PVZBoardHealthDisplayRuntime runtime = runtimeObject.AddComponent<PVZBoardHealthDisplayRuntime>();
                runtime.Configure(parent.transform);
                _board.BindHealthDisplayRuntime(runtime);
                _board.SetRuntimeState(PVZBoardStatus.InGame, false);

                Assert.IsTrue(_board.TryLoseFromZombie(_zombie));

                Assert.IsTrue(runtime.IsDisposed);
                Assert.IsTrue(parent == null);
            }
            finally
            {
                if (runtimeObject != null) Object.DestroyImmediate(runtimeObject);
                if (parent != null) Object.DestroyImmediate(parent);
            }
        }

        private sealed class RecordingRefreshConsumer : MonoBehaviour, IPVZBoardHealthDisplayRefreshConsumer
        {
            public int Calls;
            public bool Accept = true;
            public IPVZBoardHealthDisplayTargetRuntime LastTarget;
            public PVZBoardHealthDisplayRuntime Owner;
            public object Entity;
            public bool UnregisterDuringRefresh;

            public bool Refresh(IPVZBoardHealthDisplayTargetRuntime target)
            {
                Calls++;
                LastTarget = target;
                if (UnregisterDuringRefresh && Owner != null)
                    Owner.UnregisterTarget(Entity);
                return Accept;
            }
        }

        [Test]
        public void BoardHealthDisplayRuntime_DispatchesDirtyTargetsThroughBoundedRefreshConsumer()
        {
            GameObject ownerObject = new GameObject("health-display-dispatch-owner");
            GameObject consumerObject = new GameObject("health-display-dispatch-consumer");
            RecordingHealthTarget target = new RecordingHealthTarget();
            try
            {
                PVZBoardHealthDisplayRuntime owner =
                    ownerObject.AddComponent<PVZBoardHealthDisplayRuntime>();
                RecordingRefreshConsumer consumer =
                    consumerObject.AddComponent<RecordingRefreshConsumer>();
                owner.ConfigureRefreshConsumer(consumer, 1);
                Assert.IsTrue(owner.RegisterTarget(new object(), target));
                Assert.IsTrue(owner.MarkDirty(target));

                Assert.AreEqual(1, owner.ProcessDirtyQueue(1));
                Assert.AreEqual(1, consumer.Calls);
                Assert.AreSame(target, consumer.LastTarget);
                Assert.AreEqual(0, owner.DirtyCount);
            }
            finally
            {
                Object.DestroyImmediate(ownerObject);
                Object.DestroyImmediate(consumerObject);
            }
        }

        [Test]
        public void BoardHealthDisplayRuntime_DoesNotRequeueTargetUnregisteredDuringRefresh()
        {
            GameObject ownerObject = new GameObject("health-display-unregister-during-refresh-owner");
            GameObject consumerObject = new GameObject("health-display-unregister-during-refresh-consumer");
            RecordingHealthTarget target = new RecordingHealthTarget();
            object entity = new object();
            try
            {
                PVZBoardHealthDisplayRuntime owner =
                    ownerObject.AddComponent<PVZBoardHealthDisplayRuntime>();
                RecordingRefreshConsumer consumer =
                    consumerObject.AddComponent<RecordingRefreshConsumer>();
                consumer.Owner = owner;
                consumer.Entity = entity;
                consumer.UnregisterDuringRefresh = true;
                consumer.Accept = false;
                owner.ConfigureRefreshConsumer(consumer, 8);
                Assert.IsTrue(owner.RegisterTarget(entity, target));
                Assert.IsTrue(owner.MarkDirty(target));

                Assert.AreEqual(0, owner.ProcessDirtyQueue(8));
                Assert.AreEqual(0, owner.TargetCount);
                Assert.AreEqual(0, owner.DirtyCount);
                Assert.AreEqual(1, target.DetachCalls);
                Assert.AreEqual(1, target.HideCalls);
                Assert.IsFalse(owner.MarkDirty(target));
            }
            finally
            {
                Object.DestroyImmediate(ownerObject);
                Object.DestroyImmediate(consumerObject);
            }
        }

        [Test]
        public void BoardHealthDisplayRuntime_RetainsDirtyTargetWhenConsumerCannotRefresh()
        {
            GameObject ownerObject = new GameObject("health-display-retry-owner");
            GameObject consumerObject = new GameObject("health-display-retry-consumer");
            RecordingHealthTarget target = new RecordingHealthTarget();
            try
            {
                PVZBoardHealthDisplayRuntime owner =
                    ownerObject.AddComponent<PVZBoardHealthDisplayRuntime>();
                RecordingRefreshConsumer consumer =
                    consumerObject.AddComponent<RecordingRefreshConsumer>();
                consumer.Accept = false;
                owner.ConfigureRefreshConsumer(consumer, 8);
                Assert.IsTrue(owner.RegisterTarget(new object(), target));
                Assert.IsTrue(owner.MarkDirty(target));

                Assert.AreEqual(0, owner.ProcessDirtyQueue(8));
                Assert.AreEqual(1, owner.DirtyCount);
                Assert.AreEqual(1, consumer.Calls);
            }
            finally
            {
                Object.DestroyImmediate(ownerObject);
                Object.DestroyImmediate(consumerObject);
            }
        }

        [Test]
        public void BoardHealthDisplayRuntime_RejectsRegistrationAfterDispose()
        {
            GameObject owner = new GameObject("board-health-display-disposed");
            try
            {
                PVZBoardHealthDisplayRuntime runtime = owner.AddComponent<PVZBoardHealthDisplayRuntime>();
                runtime.Dispose();
                Assert.IsFalse(runtime.RegisterTarget(new object(), new RecordingHealthTarget()));
                Assert.IsFalse(runtime.MarkDirty(new RecordingHealthTarget()));
                Assert.IsFalse(runtime.PushPlantView(new object()));
                Assert.IsFalse(runtime.PushZombieText(new object()));
            }
            finally
            {
                Object.DestroyImmediate(owner);
            }
        }

        [Test]
        public void BoardMenuRuntime_PushesBindsAndPopsLoseMenu()
        {
            GameObject canvasObject = new GameObject("board-menu-canvas");
            GameObject prefab = new GameObject("lose-menu-prefab");
            GameObject managerObject = new GameObject("board-menu-manager");
            GameObject boardObject = new GameObject("board-menu-board");
            try
            {
                prefab.AddComponent<PVZLoseMenuRuntime>();
                PVZBoardMenuRuntime manager = managerObject.AddComponent<PVZBoardMenuRuntime>();
                PVZBoardRuntimeHost board = boardObject.AddComponent<PVZBoardRuntimeHost>();
                manager.Configure(canvasObject.transform, prefab);

                Assert.IsTrue(manager.TryPushLoseMenu());
                Assert.IsTrue(manager.BindCurrentLoseMenu(board));
                Assert.AreSame(board, manager.CurrentLoseMenu.BoundBoard);
                Assert.AreEqual(1, manager.MenuCount);

                manager.PopAll();
                Assert.AreEqual(0, manager.MenuCount);
                Assert.IsNull(manager.CurrentLoseMenu);
            }
            finally
            {
                Object.DestroyImmediate(managerObject);
                Object.DestroyImmediate(boardObject);
                Object.DestroyImmediate(canvasObject);
                Object.DestroyImmediate(prefab);
            }
        }

        [Test]
        public void BoardMenuRuntime_RejectsMissingPrefabWithoutCreatingFakeMenu()
        {
            GameObject canvasObject = new GameObject("board-menu-canvas-missing");
            GameObject managerObject = new GameObject("board-menu-manager-missing");
            try
            {
                PVZBoardMenuRuntime manager = managerObject.AddComponent<PVZBoardMenuRuntime>();
                manager.Configure(canvasObject.transform, null);
                Assert.IsFalse(manager.TryPushLoseMenu());
                Assert.AreEqual(0, manager.MenuCount);
            }
            finally
            {
                Object.DestroyImmediate(managerObject);
                Object.DestroyImmediate(canvasObject);
            }
        }

        [Test]
        public void ExitingBoard_RejectsLoss()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, true);

            Assert.IsFalse(_board.TryLoseFromZombie(_zombie));
            Assert.AreEqual(PVZBoardStatus.InGame, _board.Status);
        }

        [Test]
        public void PlayerZombie_RejectsLoss()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            _zombie.Team = PVZEntityTeam.Player;

            Assert.IsFalse(_board.TryLoseFromZombie(_zombie));
            Assert.AreEqual(PVZBoardStatus.InGame, _board.Status);
        }

        [Test]
        public void NonThreatZombie_RejectsLoss()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            _zombie.ThreatPredicate = delegate { return false; };

            Assert.IsFalse(_board.TryLoseFromZombie(_zombie));
            Assert.AreEqual(PVZBoardStatus.InGame, _board.Status);
        }

        [Test]
        public void LostHeadZombie_DoesNotInvokeUnresolvedThreatPredicate()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            bool predicateCalled = false;
            _zombie.ThreatPredicate = delegate
            {
                predicateCalled = true;
                return true;
            };
            Assert.IsTrue(_zombie.SetZombieRuntimeState(
                0, null, false, false, 0.1f, false, true));

            Assert.IsFalse(_board.TryLoseFromZombie(_zombie));
            Assert.IsFalse(predicateCalled);
        }

        [Test]
        public void AlreadyDefeatedBoard_ReturnsTrueWithoutTransitionCallback()
        {
            _board.SetRuntimeState(PVZBoardStatus.Defeat, false);
            int callbacks = 0;
            _board.DefeatTransitionRequested += delegate { callbacks++; };

            Assert.IsTrue(_board.TryLoseFromZombie(_zombie));
            Assert.AreEqual(0, callbacks);
        }

        [Test]
        public void OtherBoardStatuses_DoNotTransitionToDefeat()
        {
            _board.SetRuntimeState(PVZBoardStatus.Pause, false);

            Assert.IsFalse(_board.TryLoseFromZombie(_zombie));
            Assert.AreEqual(PVZBoardStatus.Pause, _board.Status);
        }
    }
}
