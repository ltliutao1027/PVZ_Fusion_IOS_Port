using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZGloveInputRuntimeTests
    {
        private GameObject _boardObject;
        private GameObject _cameraObject;
        private GameObject _gloveObject;
        private GameObject _plantObject;
        private PVZBoardRuntimeHost _board;
        private PVZGloveInputRuntime _glove;
        private PVZPlantEntityRuntimeHost _plant;
        private Camera _camera;
        private GameObject _preview;

        [SetUp]
        public void SetUp()
        {
            _boardObject = new GameObject("Glove Test Board");
            _board = _boardObject.AddComponent<PVZBoardRuntimeHost>();
            _board.ConfigureGridLayout(Vector3.zero, Vector3.right, Vector3.down,
                new Vector2Int(10, 5), 1f, 1.2f);
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);

            _cameraObject = new GameObject("Glove Test Camera");
            _camera = _cameraObject.AddComponent<Camera>();
            _camera.orthographic = true;
            _camera.orthographicSize = 4.5f;
            _camera.pixelRect = new Rect(0f, 0f, 100f, 100f);
            _cameraObject.transform.position = new Vector3(5f, -2.5f, -10f);

            _plantObject = new GameObject("Glove Target Plant");
            _plant = _plantObject.AddComponent<PVZPlantEntityRuntimeHost>();
            _plant.Board = _board;
            _plant.SetGridPosition(5, 2);

            _gloveObject = new GameObject("Glove Runtime");
            _glove = _gloveObject.AddComponent<PVZGloveInputRuntime>();
            _glove.Board = _board;
            _glove.WorldCamera = _camera;
            _glove.PointerOverBlockingUIOverride = delegate { return false; };
            _glove.CanResolvePlantMove = delegate(PVZPlantEntityRuntimeHost plant)
            {
                return plant == _plant;
            };
            _glove.CreatePlacementPreview = delegate
            {
                _preview = new GameObject("Placement Preview");
                return _preview;
            };
            _glove.UpdatePlacementPreview = delegate(GameObject preview, Vector2Int cell)
            {
                return preview != null && cell.x >= 0 && cell.y >= 0;
            };
            _glove.CommitPlantMove = delegate(PVZPlantEntityRuntimeHost plant, Vector2Int cell)
            {
                return plant == _plant && cell == new Vector2Int(6, 2);
            };
            _glove.PreviewDisposed = delegate(GameObject preview)
            {
                if (preview != null) Object.DestroyImmediate(preview);
                _preview = null;
            };
        }

        [TearDown]
        public void TearDown()
        {
            if (_preview != null) Object.DestroyImmediate(_preview);
            Object.DestroyImmediate(_gloveObject);
            Object.DestroyImmediate(_plantObject);
            Object.DestroyImmediate(_cameraObject);
            Object.DestroyImmediate(_boardObject);
        }

        [Test]
        public void GrabMoveAndCommit_UsesSeparatePreviewAndMoveAdapters()
        {
            Assert.IsTrue(_glove.Activate());
            Assert.IsTrue(_glove.HandlePointerDown(new Vector2(50f, 50f)));
            Assert.AreEqual(PVZGloveInputRuntime.GloveState.HoldingPlant, _glove.State);
            Assert.IsTrue(_plant.IsBeingGrabbed);

            Assert.IsTrue(_glove.HandlePointerMove(new Vector2(62f, 50f)));
            Assert.AreEqual(PVZGloveInputRuntime.GloveState.PlacementReady, _glove.State);
            Assert.AreEqual(new Vector2Int(6, 2), _glove.PreviewGrid);

            Assert.IsTrue(_glove.HandlePointerDown(new Vector2(62f, 50f)));
            Assert.IsFalse(_plant.IsBeingGrabbed);
            Assert.AreEqual(new Vector2Int(6, 2), new Vector2Int(_plant.TheColumn, _plant.TheRow));
            Assert.AreEqual(PVZBoardInputType.None, _board.BoardInput.CurrentInputType);
            Assert.IsNull(_preview);
        }

        [Test]
        public void DefaultPreview_RejectsMovingPlantSourceCell()
        {
            _glove.CanResolvePlantMove = null;
            _glove.CreatePlacementPreview = null;
            _glove.UpdatePlacementPreview = null;
            _glove.CommitPlantMove = null;

            Assert.IsTrue(_glove.Activate());
            Assert.IsTrue(_glove.HandlePointerDown(new Vector2(50f, 50f)));
            Assert.IsFalse(_glove.HandlePointerMove(new Vector2(50f, 50f)));
            Assert.AreEqual(PVZGloveInputRuntime.GloveState.HoldingPlant, _glove.State);
            Assert.IsFalse(_glove.HasValidPreview);
            Assert.IsFalse(_board.TryMovePlantToGrid(_plant, new Vector2Int(5, 2)));
            Assert.AreEqual(5, _plant.TheColumn);
            Assert.AreEqual(2, _plant.TheRow);
        }

        [Test]
        public void Cancel_ReleasesPlantAndDestroysPreview()
        {
            Assert.IsTrue(_glove.Activate());
            Assert.IsTrue(_glove.HandlePointerDown(new Vector2(50f, 50f)));
            Assert.IsTrue(_glove.Cancel());
            Assert.IsFalse(_plant.IsBeingGrabbed);
            Assert.IsNull(_glove.GrabbedPlant);
            Assert.IsNull(_preview);
            Assert.AreEqual(PVZBoardInputType.None, _board.BoardInput.CurrentInputType);
        }

        [Test]
        public void Cancel_DoesNotClearAnotherInputContext()
        {
            Assert.IsTrue(_glove.Activate());
            Assert.IsTrue(_glove.HandlePointerDown(new Vector2(50f, 50f)));
            object otherContext = new object();
            Assert.IsTrue(_board.BoardInput.ChangeInputType(PVZBoardInputType.Planting, otherContext));

            Assert.IsTrue(_glove.Cancel());
            Assert.IsFalse(_plant.IsBeingGrabbed);
            Assert.AreEqual(PVZBoardInputType.Planting, _board.BoardInput.CurrentInputType);
            Assert.AreSame(otherContext, _board.BoardInput.CurrentContext);
        }

        [Test]
        public void AlreadyGrabbedPlant_IsNotGrabbedAgain()
        {
            _plant.SetBeingGrabbed(true);
            Assert.IsTrue(_glove.Activate());
            Assert.IsFalse(_glove.HandlePointerDown(new Vector2(50f, 50f)));
            Assert.IsNull(_glove.GrabbedPlant);
        }

        [Test]
        public void UiBlockedPointer_DoesNotGrabPlant()
        {
            _glove.PointerOverBlockingUIOverride = delegate { return true; };
            Assert.IsTrue(_glove.Activate());
            Assert.IsFalse(_glove.HandlePointerDown(new Vector2(50f, 50f)));
            Assert.IsFalse(_plant.IsBeingGrabbed);
        }

        [Test]
        public void DefaultAdapters_ResolvePreviewAndCommitBoardMove()
        {
            _glove.CanResolvePlantMove = null;
            _glove.CreatePlacementPreview = null;
            _glove.UpdatePlacementPreview = null;
            _glove.CommitPlantMove = null;

            Assert.IsTrue(_glove.Activate());
            Assert.IsTrue(_glove.HandlePointerDown(new Vector2(50f, 50f)));
            Assert.IsTrue(_glove.HandlePointerMove(new Vector2(62f, 50f)));
            Assert.AreEqual(new Vector2Int(6, 2), _glove.PreviewGrid);
            Assert.IsTrue(_glove.HandlePointerDown(new Vector2(62f, 50f)));

            Assert.AreEqual(6, _plant.TheColumn);
            Assert.AreEqual(2, _plant.TheRow);
            Assert.AreEqual(_board.GridLayout.GetCellCenter(6, 2), _plant.transform.position);
            Assert.IsFalse(_plant.IsBeingGrabbed);
            Assert.AreEqual(PVZBoardInputType.None, _board.BoardInput.CurrentInputType);
        }
    }
}
