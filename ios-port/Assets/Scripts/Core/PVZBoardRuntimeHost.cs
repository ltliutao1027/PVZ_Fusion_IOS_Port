using System;
using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Values recovered from NewPVZ.BoardStatus.
    /// </summary>
    public enum PVZBoardStatus
    {
        Cutscene = 0,
        Selecting = 1,
        InGame = 2,
        Pause = 3,
        Victory = 4,
        Defeat = 5
    }

    /// <summary>
    /// Port-side Board loss-policy adapter. It reproduces verified guards,
    /// status write, and ordered injectable native defeat side effects.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZBoardRuntimeHost : MonoBehaviour
    {
        public event Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost>
            DefeatTransitionRequested;
        public event Action<PVZBoardRuntimeHost, PVZPlantEntityRuntimeHost>
            PlantMoveCommitted;

        [Header("NewPVZ grid projection (recovered from level1 scene data)")]
        [SerializeField] private Vector3 gridStart = Vector3.zero;
        [SerializeField] private Vector3 columnDirection = Vector3.right;
        [SerializeField] private Vector3 rowDirection = Vector3.down;
        [SerializeField] private Vector2Int gridSize = new Vector2Int(10, 5);
        [SerializeField] private float columnWidth = 1f;
        [SerializeField] private float rowWidth = 1.2f;

        [SerializeField] private PVZBoardDefeatServiceAdapter defeatServiceAdapter;
        [SerializeField] private PVZBoardAudioRuntime audioRuntime;
        [SerializeField] private PVZBoardHealthDisplayRuntime healthDisplayRuntime;
        [SerializeField] private PVZBoardMenuRuntime menuRuntime;

        public PVZBoardDefeatTransitionEffects DefeatEffects { get; set; }
        public PVZBoardInputRuntime BoardInput { get; private set; }
        public PVZGridSpatialLayout GridLayout { get; private set; }
        public PVZLevelDataRuntime LevelData { get; set; }

        private readonly List<PVZPlantEntityRuntimeHost> _plantRuntimeEntities =
            new List<PVZPlantEntityRuntimeHost>();
        private readonly List<PVZBulletEntityRuntimeHost> _bulletEntities =
            new List<PVZBulletEntityRuntimeHost>();

        public IReadOnlyList<PVZBulletEntityRuntimeHost> BulletEntities
        {
            get { return _bulletEntities.AsReadOnly(); }
        }

        public void RegisterBulletRuntime(PVZBulletEntityRuntimeHost bullet)
        {
            if (bullet != null && !_bulletEntities.Contains(bullet))
                _bulletEntities.Add(bullet);
        }

        public void UnregisterBulletRuntime(PVZBulletEntityRuntimeHost bullet)
        {
            if (bullet != null) _bulletEntities.Remove(bullet);
        }

        private readonly List<PVZZombieEntityRuntimeHost> _zombieEntities =
            new List<PVZZombieEntityRuntimeHost>();

        /// <summary>Snapshot of the Board.zombies collection used by native proximity scans.</summary>
        public IReadOnlyList<PVZZombieEntityRuntimeHost> ZombieEntities
        {
            get { return _zombieEntities.AsReadOnly(); }
        }

        public void RegisterZombieRuntime(PVZZombieEntityRuntimeHost zombie)
        {
            if (zombie != null && !_zombieEntities.Contains(zombie))
                _zombieEntities.Add(zombie);
        }

        public void UnregisterZombieRuntime(PVZZombieEntityRuntimeHost zombie)
        {
            if (zombie != null) _zombieEntities.Remove(zombie);
        }

        public PVZBoardStatus Status { get; private set; }
        public bool IsExiting { get; private set; }
        public int ColumnBoundary { get; private set; }
        public bool HasColumnBoundary { get; private set; }

        protected void Awake()
        {
            BuildGridLayout();

            if (BoardInput == null)
                BoardInput = new PVZBoardInputRuntime();

            if (DefeatEffects == null)
                DefeatEffects = PVZBoardDefeatTransitionEffects.CreateUnityDefaults();

            if (defeatServiceAdapter != null)
                BindDefeatServiceAdapter(defeatServiceAdapter);

            if (healthDisplayRuntime != null)
                BindHealthDisplayRuntime(healthDisplayRuntime);

            if (audioRuntime != null)
            {
                DefeatEffects.PauseMusic = delegate { audioRuntime.PauseMusic(); };
                DefeatEffects.PlayRollInSound = delegate { audioRuntime.PlayRollInSound(); };
            }

            if (menuRuntime != null)
            {
                DefeatEffects.PopAllMenus = delegate { menuRuntime.PopAll(); };
                DefeatEffects.PushLoseMenu = delegate { menuRuntime.TryPushLoseMenu(); };
                DefeatEffects.BindLoseMenuToBoard = delegate { menuRuntime.BindCurrentLoseMenu(this); };
            }

        }

        public void ConfigureGridLayout(
            Vector3 start,
            Vector3 columns,
            Vector3 rows,
            Vector2Int size,
            float widthX,
            float widthY)
        {
            gridStart = start;
            columnDirection = columns;
            rowDirection = rows;
            gridSize = size;
            columnWidth = widthX;
            rowWidth = widthY;
            BuildGridLayout();
        }

        private void BuildGridLayout()
        {
            GridLayout = new PVZGridSpatialLayout(
                gridStart, columnDirection, rowDirection,
                gridSize.x, gridSize.y, columnWidth, rowWidth);
        }

        public void RegisterPlantRuntime(PVZPlantEntityRuntimeHost plant)
        {
            if (plant != null && !_plantRuntimeEntities.Contains(plant))
                _plantRuntimeEntities.Add(plant);
            if (plant != null)
                plant.GridLayout = GridLayout;
        }

        public void UnregisterPlantRuntime(PVZPlantEntityRuntimeHost plant)
        {
            if (plant != null)
                _plantRuntimeEntities.Remove(plant);
        }

        /// <summary>
        /// Retires a replaced plant only after its replacement has been created
        /// and registered by the caller. This deliberately does not destroy the
        /// Unity object; prefab ownership and replacement construction remain a
        /// separate, not-yet-recovered part of the native CreateResolvedPlant path.
        /// </summary>
        public bool TryRetireReplacedPlant(
            PVZPlantEntityRuntimeHost replaced,
            PVZPlantEntityRuntimeHost replacement)
        {
            if (replaced == null || replacement == null || replaced == replacement ||
                replaced.Board != this || replacement.Board != this ||
                replaced.IsRemoved || replaced.IsDead ||
                replacement.IsRemoved || replacement.IsDead ||
                !_plantRuntimeEntities.Contains(replaced) ||
                !_plantRuntimeEntities.Contains(replacement))
                return false;

            return replaced.NotifyRemoved();
        }

        public bool TryGetPlantAtCell(int column, int row, out PVZPlantEntityRuntimeHost plant)
        {
            for (int i = _plantRuntimeEntities.Count - 1; i >= 0; i--)
            {
                PVZPlantEntityRuntimeHost candidate = _plantRuntimeEntities[i];
                if (candidate == null || candidate.IsRemoved || candidate.IsDead || candidate.Board != this)
                {
                    _plantRuntimeEntities.RemoveAt(i);
                    continue;
                }
                int span = candidate.PlantType < 0
                    ? 1
                    : PVZPlantPlacementCatalog.GetColumnSpan(candidate.PlantType);
                if (candidate.TheRow == row &&
                    column >= candidate.TheColumn &&
                    column < candidate.TheColumn + span)
                {
                    plant = candidate;
                    return true;
                }
            }
            plant = null;
            return false;
        }

        /// <summary>
        /// Port-side equivalent of the native EntityManager.TryResolvePlantMove
        /// source-entity gate. Destination legality remains a preview policy.
        /// </summary>
        public bool TryResolvePlantMove(PVZPlantEntityRuntimeHost plant)
        {
            if (plant == null || plant.IsRemoved || plant.IsDead || plant.IsOffGround ||
                plant.Board != this || Status != PVZBoardStatus.InGame ||
                GridLayout == null || !GridLayout.ContainsGrid(plant.TheColumn, plant.TheRow))
                return false;

            return _plantRuntimeEntities.Contains(plant);
        }

        /// <summary>
        /// Applies a committed move to the board registry, logical cell and
        /// Unity transform. This is a local port adapter, not native movement
        /// animation/EntityManager parity.
        /// </summary>
        public bool TryMovePlantToGrid(PVZPlantEntityRuntimeHost plant, Vector2Int destination)
        {
            if (!TryResolvePlantMove(plant) || !plant.IsBeingGrabbed ||
                (destination.x == plant.TheColumn && destination.y == plant.TheRow) ||
                !CanOccupyPlantFootprint(plant, destination))
                return false;

            Vector3 oldPosition = plant.transform.position;
            Vector3 newPosition = GridLayout.GetCellCenter(destination.x, destination.y);
            if (!plant.SetGridPosition(destination.x, destination.y))
                return false;

            plant.transform.position = newPosition;
            plant.GridLayout = GridLayout;

            // A committed drag ends the grabbed state. Failed previews leave it
            // untouched so the caller can continue dragging or choose another cell.
            if (!plant.SetBeingGrabbed(false))
                return false;

            plant.NotifyMoved(newPosition - oldPosition);
            Action<PVZBoardRuntimeHost, PVZPlantEntityRuntimeHost> callback =
                PlantMoveCommitted;
            if (callback != null)
                callback(this, plant);
            return true;
        }

        private bool CanOccupyPlantFootprint(
            PVZPlantEntityRuntimeHost movingPlant, Vector2Int anchor)
        {
            if (movingPlant == null || GridLayout == null)
                return false;

            int span = movingPlant.PlantType < 0
                ? 1
                : PVZPlantPlacementCatalog.GetColumnSpan(movingPlant.PlantType);
            if (span <= 0)
                return false;

            for (int offset = 0; offset < span; offset++)
            {
                int column = anchor.x + offset;
                if (!GridLayout.ContainsGrid(column, anchor.y))
                    return false;

                PVZPlantEntityRuntimeHost occupant;
                if (TryGetPlantAtCell(column, anchor.y, out occupant) &&
                    occupant != movingPlant)
                    return false;
            }

            return true;
        }

        public bool TryGetGridFromScreenPoint(Camera camera, Vector2 screenPoint, out Vector2Int grid)
        {
            if (GridLayout == null)
            {
                grid = new Vector2Int(-1, -1);
                return false;
            }
            return PVZGridScreenProjection.TryGetGridFromScreenPoint(camera, screenPoint, GridLayout, out grid);
        }

        public void BindHealthDisplayRuntime(PVZBoardHealthDisplayRuntime runtime)
        {
            healthDisplayRuntime = runtime;
            if (DefeatEffects == null)
                DefeatEffects = PVZBoardDefeatTransitionEffects.CreateUnityDefaults();
            DefeatEffects.DisposeHealthDisplay = runtime == null
                ? null
                : delegate { runtime.Dispose(); };
        }

        public void BindDefeatServiceAdapter(PVZBoardDefeatServiceAdapter adapter)
        {
            if (adapter == null)
                throw new ArgumentNullException("adapter");

            if (DefeatEffects == null)
                DefeatEffects = PVZBoardDefeatTransitionEffects.CreateUnityDefaults();

            DefeatEffects.ResetBoardInput = adapter.ResetBoardInput;
            DefeatEffects.DisposeHealthDisplay = adapter.DisposeHealthDisplay;
            DefeatEffects.PauseMusic = adapter.PauseMusic;
            DefeatEffects.NotifyLevelDataOfLoss = adapter.NotifyLevelDataOfLoss;
            DefeatEffects.PopAllMenus = adapter.PopAllMenus;
            DefeatEffects.PushLoseMenu = adapter.PushLoseMenu;
            DefeatEffects.BindLoseMenuToBoard = adapter.BindLoseMenuToBoard;
            DefeatEffects.PlayRollInSound = adapter.PlayRollInSound;
        }

        public void SetRuntimeState(PVZBoardStatus status, bool isExiting)
        {
            Status = status;
            IsExiting = isExiting;
        }

        public bool SetColumnBoundary(int boundary)
        {
            if (boundary < 0) return false;
            ColumnBoundary = boundary;
            HasColumnBoundary = true;
            return true;
        }

        /// <summary>
        /// Mirrors the verified TryLoseFromZombie guards:
        /// not exiting, non-null threat zombie, AI team, then InGame -> Defeat.
        /// An already-defeated board returns true; other statuses return false.
        /// The event represents native follow-up side effects, not their completion.
        /// </summary>
        public bool TryLoseFromZombie(PVZZombieEntityRuntimeHost zombie)
        {
            if (IsExiting || zombie == null || !zombie.IsThreat ||
                zombie.Team != PVZEntityTeam.AI)
                return false;

            if (Status == PVZBoardStatus.Defeat)
                return true;

            if (Status != PVZBoardStatus.InGame)
                return false;

            Status = PVZBoardStatus.Defeat;
            if (DefeatEffects != null)
                DefeatEffects.Execute(this, zombie);
            Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> callback =
                DefeatTransitionRequested;
            if (callback != null)
                callback(this, zombie);
            return Status == PVZBoardStatus.Defeat;
        }

        protected void OnDestroy()
        {
            DefeatTransitionRequested = null;
            PlantMoveCommitted = null;
            DefeatEffects = null;
            _plantRuntimeEntities.Clear();
            _zombieEntities.Clear();
            _bulletEntities.Clear();
            BoardInput = null;
            GridLayout = null;
            LevelData = null;
            defeatServiceAdapter = null;
            audioRuntime = null;
            healthDisplayRuntime = null;
            menuRuntime = null;
        }
    }
}
