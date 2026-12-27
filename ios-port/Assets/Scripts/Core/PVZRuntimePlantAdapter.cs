using System;
using System.Collections.Generic;
using UnityEngine;
using PVZFusion.IOSPort.Data;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// One port-side runtime record joining a stable plant identity token to
    /// the evidence-oriented placement snapshot. It is not PlantEntity.
    /// </summary>
    public sealed class PVZRuntimePlantRecord
    {
        public PVZBoardPlantHandle Handle { get; private set; }
        public PVZGridPlacementOccupant Placement { get; private set; }

        internal PVZRuntimePlantRecord(int plantType, int column, int row)
        {
            Handle = new PVZBoardPlantHandle(plantType, column, row);
            Placement = new PVZGridPlacementOccupant(plantType);
        }
    }

    /// <summary>
    /// Port-side bridge between spatial lookup, Board/Grid membership, and
    /// placement analysis. Scene code supplies recovered terrain metadata and
    /// refreshes runtime state; this adapter does not instantiate Unity plants.
    /// </summary>
    public sealed class PVZRuntimePlantAdapter
    {
        private readonly PVZBoardPlantRegistry _board;
        private readonly PVZGridSpatialLayout _layout;
        private readonly PVZGridPlacementResolver _placementResolver;
        private long _revision;
        private readonly Dictionary<PVZBoardPlantHandle, PVZRuntimePlantRecord> _records =
            new Dictionary<PVZBoardPlantHandle, PVZRuntimePlantRecord>();

        public PVZRuntimePlantAdapter(
            PVZBoardPlantRegistry board,
            PVZGridSpatialLayout layout,
            PVZFusionRecipeDatabase recipes)
        {
            if (board == null) throw new ArgumentNullException("board");
            if (layout == null) throw new ArgumentNullException("layout");
            if (recipes == null) throw new ArgumentNullException("recipes");
            if (board.RowCount != layout.RowCount || board.ColumnCount != layout.ColumnCount)
                throw new ArgumentException("Board registry and spatial layout dimensions must match.");
            _board = board;
            _layout = layout;
            _placementResolver = new PVZGridPlacementResolver(
                new PVZGridModel(board.RowCount, board.ColumnCount), recipes);
        }

        public int RegisteredPlantCount { get { return _records.Count; } }

        public bool TryCreateAndRegister(int plantType, Vector3 worldPosition, out PVZRuntimePlantRecord record)
        {
            record = null;
            Vector2Int cell;
            if (!_layout.TryGetGridFromPosition(worldPosition, out cell))
                return false;

            if (cell.x + PVZPlantPlacementCatalog.GetColumnSpan(plantType) > _board.ColumnCount)
                return false;

            PVZRuntimePlantRecord created = new PVZRuntimePlantRecord(plantType, cell.x, cell.y);
            if (!_board.RegisterPlant(created.Handle))
                return false;

            _records.Add(created.Handle, created);
            _revision++;
            record = created;
            return true;
        }

        public bool IsRecordAtWorldPosition(PVZRuntimePlantRecord record, Vector3 worldPosition)
        {
            if (!IsRegistered(record))
                return false;
            Vector2Int cell;
            return _layout.TryGetGridFromPosition(worldPosition, out cell) &&
                   cell.x == record.Handle.Column && cell.y == record.Handle.Row;
        }

        public bool TryMove(PVZRuntimePlantRecord record, Vector3 worldPosition)
        {
            if (!IsRegistered(record)) return false;
            Vector2Int cell;
            if (!_layout.TryGetGridFromPosition(worldPosition, out cell))
                return false;
            if (cell.x + PVZPlantPlacementCatalog.GetColumnSpan(record.Handle.PlantType) > _board.ColumnCount)
                return false;
            if (record.Handle.Column == cell.x && record.Handle.Row == cell.y)
                return true;
            if (!_board.MovePlant(record.Handle, cell.x, cell.y))
                return false;
            _revision++;
            return true;
        }

        public bool Unregister(PVZRuntimePlantRecord record)
        {
            if (!IsRegistered(record)) return false;
            bool removed = _board.UnregisterPlant(record.Handle);
            _records.Remove(record.Handle);
            if (removed) _revision++;
            return removed;
        }

        /// <summary>
        /// Refreshes the evidence-oriented state copied from a live Unity
        /// PlantEntity. Raw byte fields intentionally retain neutral names.
        /// </summary>
        public bool RefreshPlacementState(
            PVZRuntimePlantRecord record,
            bool isUnityObjectNull,
            bool isDead,
            bool isOffGround,
            bool isBeingGrabbed,
            bool nativeState80,
            bool nativeState81,
            bool nativeState82,
            bool hasHealthComponent,
            float currentHealth,
            float maxHealth)
        {
            if (!IsRegistered(record))
                return false;

            PVZGridPlacementOccupant state = record.Placement;
            state.IsUnityObjectNull = isUnityObjectNull;
            state.IsDead = isDead;
            state.IsOffGround = isOffGround;
            state.IsBeingGrabbed = isBeingGrabbed;
            state.NativeState80 = nativeState80;
            state.NativeState81 = nativeState81;
            state.NativeState82 = nativeState82;
            state.HasHealthComponent = hasHealthComponent;
            state.CurrentHealth = currentHealth;
            state.MaxHealth = maxHealth;
            _revision++;
            return true;
        }

        public bool TryGetRecord(PVZBoardPlantHandle handle, out PVZRuntimePlantRecord record)
        {
            if (handle == null)
            {
                record = null;
                return false;
            }
            return _records.TryGetValue(handle, out record);
        }

        /// <summary>
        /// Copies the registered cell membership into the placement snapshot,
        /// preserving Board/Grid list order and handle identity.
        /// Terrain flags and GridType must come from the reconstructed scene.
        /// </summary>
        public bool TryBuildCellState(
            int column,
            int row,
            int gridType,
            bool hasGrave,
            bool hasCrater,
            bool hasIce,
            bool hasVase,
            out PVZGridPlacementCellState cell)
        {
            cell = null;
            PVZBoardPlantHandle[] handles;
            if (!_board.TryGetGridPlants(column, row, out handles))
                return false;

            PVZGridPlacementCellState built = new PVZGridPlacementCellState(row, column)
            {
                GridType = gridType,
                HasGrave = hasGrave,
                HasCrater = hasCrater,
                HasIce = hasIce,
                HasVase = hasVase
            };

            for (int i = 0; i < handles.Length; i++)
            {
                PVZRuntimePlantRecord record;
                if (!_records.TryGetValue(handles[i], out record))
                    continue;
                built.Occupants.Add(record.Placement);
            }

            cell = built;
            return true;
        }

        public bool TryAnalyzePlacement(
            Vector3 worldPosition,
            int incomingPlantType,
            int gridType,
            bool hasGrave,
            bool hasCrater,
            bool hasIce,
            bool hasVase,
            PVZRuntimePlantRecord movingPlant,
            bool wallnutFirstAidEnabled,
            out PVZGridPlacementResult result)
        {
            result = null;
            Vector2Int cellPosition;
            if (!_layout.TryGetGridFromPosition(worldPosition, out cellPosition))
                return false;

            PVZGridPlacementCellState cell;
            if (!TryBuildCellState(cellPosition.x, cellPosition.y, gridType,
                hasGrave, hasCrater, hasIce, hasVase, out cell))
                return false;

            PVZGridPlacementOccupant moving = null;
            if (movingPlant != null)
            {
                if (!IsRegistered(movingPlant))
                    return false;
                moving = movingPlant.Placement;
            }

            result = _placementResolver.Analyze(
                cellPosition.y, cellPosition.x, incomingPlantType,
                cell, moving, wallnutFirstAidEnabled);
            result.SnapshotRevision = _revision;
            result.SnapshotOwner = this;
            return true;
        }

        /// <summary>
        /// Commits a previously analyzed placement to Board/Grid membership.
        /// Fusion target takes precedence over a repair target. CobCannon
        /// requires this adapter's successful adjacent-cell and support-equivalence validation.
        /// Inventory, sun, animation, and Unity GameObject replacement remain
        /// caller-owned responsibilities.
        /// </summary>
        public bool TryCommitPlacement(
            Vector3 worldPosition,
            PVZGridPlacementResult analysis,
            out PVZRuntimePlantRecord committedRecord)
        {
            committedRecord = null;
            if (analysis == null || analysis.IsCommitted ||
                !ReferenceEquals(analysis.SnapshotOwner, this) ||
                analysis.SnapshotRevision != _revision)
                return false;

            bool accepted = analysis.Status == PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule;
            bool cobNeedsPair = analysis.Status == PVZGridPlacementStatus.RequiresAdjacentCellValidation;
            if (!accepted && !(cobNeedsPair && analysis.CobCannonPairValidated))
                return false;

            Vector2Int cell;
            if (!_layout.TryGetGridFromPosition(worldPosition, out cell))
                return false;
            if (cell.y != analysis.AnalyzedRow || cell.x != analysis.AnalyzedColumn)
                return false;

            int resultType = analysis.ResolvedPlantType;
            if (cell.x + PVZPlantPlacementCatalog.GetColumnSpan(resultType) > _board.ColumnCount)
                return false;

            PVZGridPlacementOccupant replacedSnapshot =
                analysis.FusionTarget ?? analysis.RepairTarget;
            PVZRuntimePlantRecord replacedRecord = null;
            if (replacedSnapshot != null)
            {
                foreach (KeyValuePair<PVZBoardPlantHandle, PVZRuntimePlantRecord> pair in _records)
                {
                    if (ReferenceEquals(pair.Value.Placement, replacedSnapshot))
                    {
                        replacedRecord = pair.Value;
                        break;
                    }
                }
                // A replacement candidate must still be registered. This also
                // prevents committing an analysis whose target was already removed.
                if (replacedRecord == null || !IsRegistered(replacedRecord))
                    return false;
            }

            PVZRuntimePlantRecord created = new PVZRuntimePlantRecord(resultType, cell.x, cell.y);
            if (replacedRecord != null)
            {
                if (!_board.UnregisterPlant(replacedRecord.Handle))
                    return false;
                _records.Remove(replacedRecord.Handle);

                if (!_board.RegisterPlant(created.Handle))
                {
                    _board.RegisterPlant(replacedRecord.Handle);
                    _records.Add(replacedRecord.Handle, replacedRecord);
                    return false;
                }
            }
            else if (!_board.RegisterPlant(created.Handle))
            {
                return false;
            }

            _records.Add(created.Handle, created);
            analysis.IsCommitted = true;
            _revision++;
            committedRecord = created;
            return true;
        }

        /// <summary>
        /// Rolls back the most recent committed replacement when Unity object
        /// creation or lifecycle binding fails. The committed result must still
        /// be registered; a replaced record, when supplied, is restored.
        /// </summary>
        public bool TryRollbackCommittedPlacement(
            PVZRuntimePlantRecord committedRecord,
            PVZRuntimePlantRecord replacedRecord)
        {
            if (!IsRegistered(committedRecord))
                return false;
            if (replacedRecord != null &&
                (IsRegistered(replacedRecord) ||
                 replacedRecord.Handle.Column != committedRecord.Handle.Column ||
                 replacedRecord.Handle.Row != committedRecord.Handle.Row))
                return false;

            if (!_board.UnregisterPlant(committedRecord.Handle))
                return false;
            _records.Remove(committedRecord.Handle);

            if (replacedRecord != null)
            {
                if (!_board.RegisterPlant(replacedRecord.Handle))
                {
                    _board.RegisterPlant(committedRecord.Handle);
                    _records.Add(committedRecord.Handle, committedRecord);
                    return false;
                }
                _records.Add(replacedRecord.Handle, replacedRecord);
            }

            _revision++;
            return true;
        }

        /// <summary>
        /// Performs the second-cell CanPlaceInCell(47) check and final support
        /// equivalence test for a CobCannon. The adjacent cell is the next
        /// column in the same row, matching the recovered two-column span.
        /// </summary>
        public bool TryValidateCobCannonPair(
            PVZGridPlacementResult primaryAnalysis,
            int adjacentGridType,
            bool adjacentHasGrave,
            bool adjacentHasCrater,
            bool adjacentHasIce,
            bool adjacentHasVase,
            PVZRuntimePlantRecord movingPlant,
            bool wallnutFirstAidEnabled)
        {
            if (primaryAnalysis == null || !ReferenceEquals(primaryAnalysis.SnapshotOwner, this))
                return false;
            primaryAnalysis.CobCannonPairValidated = false;
            if (primaryAnalysis.Status != PVZGridPlacementStatus.RequiresAdjacentCellValidation ||
                primaryAnalysis.ResolvedPlantType != 47 ||
                primaryAnalysis.SnapshotRevision != _revision)
                return false;

            if (movingPlant != null && !IsRegistered(movingPlant))
                return false;

            int adjacentColumn = primaryAnalysis.AnalyzedColumn + 1;
            PVZGridPlacementCellState adjacentCell;
            if (!TryBuildCellState(adjacentColumn, primaryAnalysis.AnalyzedRow,
                adjacentGridType, adjacentHasGrave, adjacentHasCrater,
                adjacentHasIce, adjacentHasVase, out adjacentCell))
                return false;

            PVZGridPlacementResult adjacentAnalysis =
                _placementResolver.AnalyzeCobCannonAdjacent(
                    primaryAnalysis.AnalyzedRow,
                    adjacentColumn,
                    adjacentCell,
                    primaryAnalysis.FusionTarget,
                    movingPlant == null ? null : movingPlant.Placement,
                    wallnutFirstAidEnabled);

            bool adjacentCellAccepted =
                adjacentAnalysis.Status == PVZGridPlacementStatus.RequiresAdjacentCellValidation;

            bool pairAccepted = PVZGridPlacementResolver.CanCompleteCobCannonPair(
                true,
                adjacentCellAccepted,
                primaryAnalysis.SupportPlant,
                adjacentAnalysis.SupportPlant);
            primaryAnalysis.CobCannonPairValidated = pairAccepted;
            return pairAccepted;
        }

        private bool IsRegistered(PVZRuntimePlantRecord record)
        {
            if (record == null) return false;
            PVZRuntimePlantRecord current;
            return _records.TryGetValue(record.Handle, out current) &&
                   ReferenceEquals(current, record);
        }
    }
}
