using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZBoardToolInputDispatcherTests
    {
        private GameObject _boardObject;
        private GameObject _cameraObject;
        private GameObject _dispatcherObject;
        private GameObject _plantObject;
        private PVZBoardRuntimeHost _board;
        private PVZBoardToolInputDispatcher _dispatcher;
        private PVZPlantEntityRuntimeHost _plant;
        private Camera _camera;

        [SetUp]
        public void SetUp()
        {
            _boardObject = new GameObject("Tool Test Board");
            _board = _boardObject.AddComponent<PVZBoardRuntimeHost>();
            _board.ConfigureGridLayout(Vector3.zero, Vector3.right, Vector3.down,
                new Vector2Int(10, 5), 1f, 1.2f);

            _cameraObject = new GameObject("Tool Test Camera");
            _camera = _cameraObject.AddComponent<Camera>();
            _camera.orthographic = true;
            _camera.orthographicSize = 4.5f;
            _camera.pixelRect = new Rect(0f, 0f, 100f, 100f);
            _cameraObject.transform.position = new Vector3(5f, -2.5f, -10f);

            _dispatcherObject = new GameObject("Tool Dispatcher");
            _dispatcher = _dispatcherObject.AddComponent<PVZBoardToolInputDispatcher>();
            _dispatcher.Board = _board;
            _dispatcher.WorldCamera = _camera;

            _plantObject = new GameObject("Target Plant");
            _plant = _plantObject.AddComponent<PVZPlantEntityRuntimeHost>();
            _plant.Board = _board;
            _plant.SetGridPosition(5, 2);
            _plant.SetHealthSnapshot(true, 50f, 100f);
            _dispatcher.TargetResolver = delegate(Vector2Int cell)
            {
                return cell == new Vector2Int(5, 2) ? _plant : null;
            };
            _dispatcher.PointerOverBlockingUIOverride = delegate { return false; };
        }

        [TearDown]
        public void TearDown()
        {
            Object.DestroyImmediate(_plantObject);
            Object.DestroyImmediate(_dispatcherObject);
            Object.DestroyImmediate(_cameraObject);
            Object.DestroyImmediate(_boardObject);
        }

        [Test]
        public void ShovelClick_ExitsModeAndNotifiesPlantDeath()
        {
            Assert.IsTrue(_dispatcher.Activate(PVZBoardInputType.Shovel, new object()));
            bool soundRequested = false;
            _dispatcher.ShovelUsed = delegate { soundRequested = true; };

            Assert.IsTrue(_dispatcher.HandlePointerClick(new Vector2(50f, 50f)));
            Assert.IsTrue(_plant.IsDead);
            Assert.IsTrue(_plant.IsRemoved);
            Assert.IsTrue(soundRequested);
            Assert.AreEqual(PVZBoardInputType.None, _board.BoardInput.CurrentInputType);
        }

        [Test]
        public void BoardRegistry_ResolvesLivePlantWithoutInjectedResolver()
        {
            _dispatcher.TargetResolver = null;
            Assert.IsTrue(_dispatcher.Activate(PVZBoardInputType.Shovel, null));
            Assert.IsTrue(_dispatcher.HandlePointerClick(new Vector2(50f, 50f)));
            Assert.IsTrue(_plant.IsDead);
        }

        [Test]
        public void FertilizerClick_RequiresEligiblePlantAndEffectHandler()
        {
            Assert.IsTrue(_dispatcher.Activate(PVZBoardInputType.Fertilizer, null));
            Assert.IsFalse(_dispatcher.HandlePointerClick(new Vector2(50f, 50f)));
            Assert.AreEqual(PVZBoardInputType.Fertilizer, _board.BoardInput.CurrentInputType);

            bool used = false;
            _dispatcher.FertilizerUse = delegate(PVZPlantEntityRuntimeHost target)
            {
                used = target == _plant;
                return used;
            };
            Assert.IsTrue(_dispatcher.HandlePointerClick(new Vector2(50f, 50f)));
            Assert.IsTrue(used);
            Assert.IsFalse(_plant.IsDead);
            Assert.AreEqual(PVZBoardInputType.None, _board.BoardInput.CurrentInputType);
        }

        [Test]
        public void PointerOverBlockingUi_PreventsTargetResolution()
        {
            Assert.IsTrue(_dispatcher.Activate(PVZBoardInputType.Shovel, null));
            bool resolved = false;
            _dispatcher.TargetResolver = delegate
            {
                resolved = true;
                return _plant;
            };
            _dispatcher.PointerOverBlockingUIOverride = delegate { return true; };

            Assert.IsFalse(_dispatcher.HandlePointerClick(new Vector2(50f, 50f)));
            Assert.IsFalse(resolved);
            Assert.IsFalse(_plant.IsDead);
            Assert.AreEqual(PVZBoardInputType.Shovel, _board.BoardInput.CurrentInputType);
        }

        [Test]
        public void CrossBoardPlant_IsRejected()
        {
            GameObject otherBoardObject = new GameObject("Other Board");
            try
            {
                PVZBoardRuntimeHost otherBoard = otherBoardObject.AddComponent<PVZBoardRuntimeHost>();
                _plant.Board = otherBoard;
                Assert.IsTrue(_dispatcher.Activate(PVZBoardInputType.Shovel, null));
                Assert.IsFalse(_dispatcher.HandlePointerClick(new Vector2(50f, 50f)));
                Assert.IsFalse(_plant.IsDead);
            }
            finally
            {
                Object.DestroyImmediate(otherBoardObject);
            }
        }

        [Test]
        public void Fertilizer_RejectsMissingHealthSnapshot()
        {
            _plant.SetHealthSnapshot(false, 0f, 0f);
            Assert.IsTrue(_dispatcher.Activate(PVZBoardInputType.Fertilizer, null));
            _dispatcher.FertilizerUse = delegate { return true; };
            Assert.IsFalse(_dispatcher.HandlePointerClick(new Vector2(50f, 50f)));
            Assert.IsFalse(_plant.IsDead);
        }

        [Test]
        public void Cancel_AlwaysReturnsToNone()
        {
            Assert.IsTrue(_dispatcher.Activate(PVZBoardInputType.Shovel, null));
            Assert.IsTrue(_dispatcher.Cancel());
            Assert.AreEqual(PVZBoardInputType.None, _board.BoardInput.CurrentInputType);
            Assert.IsNull(_board.BoardInput.CurrentContext);
        }
    }
}
