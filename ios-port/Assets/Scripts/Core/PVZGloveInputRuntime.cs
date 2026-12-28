using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Separate Glove grab/move state machine. Native move eligibility,
    /// PlacementPreview creation/grid validation, and EntityManager move are
    /// explicit adapters because those original runtime objects are not present
    /// in the reconstructed Unity project yet.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZGloveInputRuntime : MonoBehaviour
    {
        public enum GloveState
        {
            Idle = 0,
            HoldingPlant = 1,
            PlacementReady = 2
        }

        [SerializeField] private PVZBoardRuntimeHost board;
        [SerializeField] private Camera worldCamera;
        [SerializeField] private EventSystem eventSystem;

        public Func<PVZPlantEntityRuntimeHost, bool> CanResolvePlantMove { get; set; }
        public Func<PVZPlantEntityRuntimeHost, GameObject> CreatePlacementPreview { get; set; }
        public Func<GameObject, Vector2Int, bool> UpdatePlacementPreview { get; set; }
        public Func<PVZPlantEntityRuntimeHost, Vector2Int, bool> CommitPlantMove { get; set; }
        public Action<PVZPlantEntityRuntimeHost> PlantGrabbed { get; set; }
        public Action<PVZPlantEntityRuntimeHost> PlantMoveCancelled { get; set; }
        public Action<GameObject> PreviewDisposed { get; set; }
        public Func<Vector2, bool> PointerOverBlockingUIOverride { get; set; }

        public GloveState State { get; private set; }
        public PVZPlantEntityRuntimeHost GrabbedPlant { get; private set; }
        public Vector2Int PreviewGrid { get; private set; }
        public bool HasValidPreview { get; private set; }

        private readonly List<RaycastResult> _uiHits = new List<RaycastResult>();
        private PointerEventData _pointerData;
        private EventSystem _pointerEventSystem;
        private GameObject _preview;

        public PVZBoardRuntimeHost Board { get { return board; } set { board = value; } }
        public Camera WorldCamera { get { return worldCamera; } set { worldCamera = value; } }
        public EventSystem EventSystem { get { return eventSystem; } set { eventSystem = value; } }

        private void Awake()
        {
            if (board == null) board = GetComponent<PVZBoardRuntimeHost>();
            if (worldCamera == null) worldCamera = Camera.main;
            if (eventSystem == null) eventSystem = EventSystem.current;
        }

        public bool Activate()
        {
            if (board == null || board.BoardInput == null || worldCamera == null ||
                board.GridLayout == null)
                return false;
            if (State != GloveState.Idle)
                Cancel();
            State = GloveState.Idle;
            GrabbedPlant = null;
            HasValidPreview = false;
            return board.BoardInput.ChangeInputType(PVZBoardInputType.Glove, this);
        }

        public bool HandlePointerDown(Vector2 screenPosition)
        {
            if (!IsGloveActive() || IsPointerOverBlockingUI(screenPosition))
                return false;

            if (State == GloveState.Idle)
                return TryGrabPlant(screenPosition);

            return TryCommitPlacement(screenPosition);
        }

        public bool HandlePointerMove(Vector2 screenPosition)
        {
            if (!IsGloveActive() || State == GloveState.Idle ||
                IsPointerOverBlockingUI(screenPosition))
                return false;

            Vector2Int grid;
            if (!board.TryGetGridFromScreenPoint(worldCamera, screenPosition, out grid))
            {
                HasValidPreview = false;
                State = GloveState.HoldingPlant;
                return false;
            }

            HasValidPreview = UpdatePlacementPreview != null
                ? UpdatePlacementPreview(_preview, grid)
                : UpdateDefaultPlacementPreview(_preview, grid);
            if (HasValidPreview)
            {
                PreviewGrid = grid;
                State = GloveState.PlacementReady;
            }
            else
            {
                State = GloveState.HoldingPlant;
            }
            return HasValidPreview;
        }

        public bool HandleCancel()
        {
            return Cancel();
        }

        public bool Cancel()
        {
            if (GrabbedPlant != null && !GrabbedPlant.IsRemoved)
            {
                GrabbedPlant.SetBeingGrabbed(false);
                if (PlantMoveCancelled != null)
                    PlantMoveCancelled(GrabbedPlant);
            }
            DisposePreview();
            GrabbedPlant = null;
            HasValidPreview = false;
            State = GloveState.Idle;
            return ExitInputModeIfOwned();
        }

        public bool IsPointerOverBlockingUI(Vector2 screenPosition)
        {
            if (PointerOverBlockingUIOverride != null)
                return PointerOverBlockingUIOverride(screenPosition);
            if (eventSystem == null)
                return false;
            if (_pointerData == null || _pointerEventSystem != eventSystem)
            {
                _pointerData = new PointerEventData(eventSystem);
                _pointerEventSystem = eventSystem;
            }
            _pointerData.Reset();
            _pointerData.position = screenPosition;
            _uiHits.Clear();
            eventSystem.RaycastAll(_pointerData, _uiHits);
            for (int i = 0; i < _uiHits.Count; i++)
            {
                GameObject hit = _uiHits[i].gameObject;
                if (hit != null && hit.layer == 5)
                    return true;
            }
            return false;
        }

        private bool TryGrabPlant(Vector2 screenPosition)
        {
            Vector2Int cell;
            if (!board.TryGetGridFromScreenPoint(worldCamera, screenPosition, out cell))
                return false;

            PVZPlantEntityRuntimeHost plant;
            if (!board.TryGetPlantAtCell(cell.x, cell.y, out plant) ||
                plant == null || plant.IsDead || plant.IsRemoved ||
                plant.Board != board || plant.IsBeingGrabbed ||
                !CanResolvePlantMoveDefault(plant))
                return false;

            GameObject preview = CreatePlacementPreview != null
                ? CreatePlacementPreview(plant)
                : new GameObject("PVZ Glove Placement Preview");
            if (preview == null || !plant.SetBeingGrabbed(true))
            {
                if (preview != null)
                    DisposePreviewObject(preview);
                return false;
            }

            GrabbedPlant = plant;
            _preview = preview;
            HasValidPreview = false;
            State = GloveState.HoldingPlant;
            if (PlantGrabbed != null)
                PlantGrabbed(plant);
            return true;
        }

        private bool TryCommitPlacement(Vector2 screenPosition)
        {
            if (GrabbedPlant == null || GrabbedPlant.IsDead || GrabbedPlant.IsRemoved ||
                GrabbedPlant.Board != board)
            {
                Cancel();
                return false;
            }

            if (!HandlePointerMove(screenPosition) || !HasValidPreview)
                return false;
            bool moved = CommitPlantMove != null
                ? CommitPlantMove(GrabbedPlant, PreviewGrid)
                : board.TryMovePlantToGrid(GrabbedPlant, PreviewGrid);
            if (!moved)
                return false;

            if (CommitPlantMove != null)
                GrabbedPlant.SetGridPosition(PreviewGrid.x, PreviewGrid.y);
            GrabbedPlant.SetBeingGrabbed(false);
            DisposePreview();
            GrabbedPlant = null;
            HasValidPreview = false;
            State = GloveState.Idle;
            return ExitInputModeIfOwned();
        }

        private bool CanResolvePlantMoveDefault(PVZPlantEntityRuntimeHost plant)
        {
            return CanResolvePlantMove != null
                ? CanResolvePlantMove(plant)
                : board != null && board.TryResolvePlantMove(plant);
        }

        private bool UpdateDefaultPlacementPreview(GameObject preview, Vector2Int grid)
        {
            if (preview == null || board == null || board.GridLayout == null ||
                GrabbedPlant == null ||
                (grid.x == GrabbedPlant.TheColumn && grid.y == GrabbedPlant.TheRow) ||
                !board.GridLayout.ContainsGrid(grid.x, grid.y))
                return false;

            preview.transform.position = board.GridLayout.GetCellCenter(grid.x, grid.y);
            return true;
        }

        private bool ExitInputModeIfOwned()
        {
            if (board == null || board.BoardInput == null)
                return false;
            if (board.BoardInput.CurrentInputType != PVZBoardInputType.Glove ||
                board.BoardInput.CurrentContext != this)
                return true;
            return board.BoardInput.ChangeInputType(PVZBoardInputType.None, null);
        }

        private bool IsGloveActive()
        {
            return board != null && board.BoardInput != null &&
                board.BoardInput.CurrentInputType == PVZBoardInputType.Glove &&
                board.BoardInput.CurrentContext == this;
        }

        private void DisposePreview()
        {
            if (_preview != null)
                DisposePreviewObject(_preview);
            _preview = null;
        }

        private void DisposePreviewObject(GameObject preview)
        {
            if (PreviewDisposed != null)
                PreviewDisposed(preview);
            else
                Destroy(preview);
        }

        private void OnDestroy()
        {
            Cancel();
            DisposePreview();
            _uiHits.Clear();
            _pointerData = null;
            _pointerEventSystem = null;
            GrabbedPlant = null;
            CanResolvePlantMove = null;
            CreatePlacementPreview = null;
            UpdatePlacementPreview = null;
            CommitPlantMove = null;
            PlantGrabbed = null;
            PlantMoveCancelled = null;
            PreviewDisposed = null;
            PointerOverBlockingUIOverride = null;
        }
    }
}
