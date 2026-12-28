using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Shared NewPVZ plant-target tool path for Shovel and Fertilizer.
    /// Target lookup and fertilizer effects are injected because the reconstructed
    /// scene does not yet contain the original GridManager/PlantEffect prefabs.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZBoardToolInputDispatcher : MonoBehaviour
    {
        [SerializeField] private PVZBoardRuntimeHost board;
        [SerializeField] private Camera worldCamera;
        [SerializeField] private EventSystem eventSystem;

        public Func<Vector2Int, PVZPlantEntityRuntimeHost> TargetResolver { get; set; }
        public Func<Vector2, bool> PointerOverBlockingUIOverride { get; set; }
        public Action<PVZPlantEntityRuntimeHost> ShovelUsed { get; set; }
        public Func<PVZPlantEntityRuntimeHost, bool> FertilizerUse { get; set; }

        private readonly List<RaycastResult> _uiHits = new List<RaycastResult>();
        private PointerEventData _pointerData;
        private EventSystem _pointerEventSystem;

        public PVZBoardRuntimeHost Board
        {
            get { return board; }
            set { board = value; }
        }

        public Camera WorldCamera
        {
            get { return worldCamera; }
            set { worldCamera = value; }
        }

        public EventSystem EventSystem
        {
            get { return eventSystem; }
            set { eventSystem = value; }
        }

        private void Awake()
        {
            if (board == null)
                board = GetComponent<PVZBoardRuntimeHost>();
            if (worldCamera == null)
                worldCamera = Camera.main;
            if (eventSystem == null)
                eventSystem = EventSystem.current;
        }

        public bool Activate(PVZBoardInputType mode, object toolContext)
        {
            if (board == null || board.BoardInput == null ||
                (mode != PVZBoardInputType.Shovel && mode != PVZBoardInputType.Fertilizer))
                return false;
            return board.BoardInput.ChangeInputType(mode, toolContext);
        }

        public bool Cancel()
        {
            return board != null && board.BoardInput != null &&
                board.BoardInput.ChangeInputType(PVZBoardInputType.None, null);
        }

        public bool HandlePointerClick(Vector2 screenPosition)
        {
            if (board == null || board.BoardInput == null || worldCamera == null ||
                IsPointerOverBlockingUI(screenPosition))
                return false;

            PVZBoardInputType mode = board.BoardInput.CurrentInputType;
            if (mode != PVZBoardInputType.Shovel && mode != PVZBoardInputType.Fertilizer)
                return false;

            Vector2Int cell;
            if (!board.TryGetGridFromScreenPoint(worldCamera, screenPosition, out cell))
                return false;

            PVZPlantEntityRuntimeHost plant;
            if (TargetResolver != null)
                plant = TargetResolver(cell);
            else if (!board.TryGetPlantAtCell(cell.x, cell.y, out plant))
                return false;
            if (!IsValidPlantTarget(plant))
                return false;

            if (mode == PVZBoardInputType.Fertilizer)
            {
                if (!CanFertilize(plant) || FertilizerUse == null)
                    return false;

                // Native Input_Fertilizer exits its input mode before starting the effect.
                if (!Cancel())
                    return false;
                return FertilizerUse(plant);
            }

            // Native Input_Shovel exits its input mode before PlantEntity.Die().
            if (!Cancel())
                return false;
            bool removed = plant.NotifyDeath();
            if (removed && ShovelUsed != null)
                ShovelUsed(plant);
            return removed;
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

        private bool IsValidPlantTarget(PVZPlantEntityRuntimeHost plant)
        {
            return plant != null && !plant.IsDead && !plant.IsRemoved &&
                plant.Board == board;
        }

        private bool CanFertilize(PVZPlantEntityRuntimeHost plant)
        {
            return IsValidPlantTarget(plant) && plant.HasHealthComponent &&
                plant.CurrentHealth > 0f && plant.MaxHealth > 0f;
        }

        private void OnDestroy()
        {
            _uiHits.Clear();
            _pointerData = null;
            _pointerEventSystem = null;
            TargetResolver = null;
            PointerOverBlockingUIOverride = null;
            ShovelUsed = null;
            FertilizerUse = null;
        }
    }
}
