using System;
using PVZFusion.IOSPort.Data;

namespace PVZFusion.IOSPort.Core
{
    public enum PVZGridPlacementCommitStatus
    {
        Rejected,
        Committed,
        RequiresAdjacentCellValidation,
        SnapshotMismatch
    }

    public sealed class PVZGridPlacementCommitResult
    {
        public PVZGridPlacementCommitStatus Status { get; internal set; }
        public PVZGridPlacementResult Analysis { get; internal set; }
        public string Message { get; internal set; }
    }

    /// <summary>
    /// Applies accepted single-cell placement decisions to the data grid.
    /// The supplied cell snapshot must be an ordered projection of the same
    /// cell in PVZGridModel. CobCannon is deliberately deferred because its
    /// second-cell validation and scene-object ownership are not yet integrated.
    /// This is a port-side data transaction, not a Unity GridManager replacement.
    /// </summary>
    public sealed class PVZGridPlacementService
    {
        private readonly PVZGridModel _grid;
        private readonly PVZGridPlacementResolver _resolver;

        public PVZGridPlacementService(PVZGridModel grid, PVZFusionRecipeDatabase recipes)
        {
            if (grid == null) throw new ArgumentNullException("grid");
            if (recipes == null) throw new ArgumentNullException("recipes");
            _grid = grid;
            _resolver = new PVZGridPlacementResolver(grid, recipes);
        }

        public PVZGridPlacementCommitResult TryPlace(
            int row,
            int column,
            int incomingPlantType,
            PVZGridPlacementCellState cell,
            PVZGridPlacementOccupant movingOccupant,
            bool wallnutFirstAidEnabled)
        {
            PVZGridPlacementResult analysis = _resolver.Analyze(
                row, column, incomingPlantType, cell, movingOccupant, wallnutFirstAidEnabled);

            if (analysis.Status == PVZGridPlacementStatus.RequiresAdjacentCellValidation)
            {
                return new PVZGridPlacementCommitResult
                {
                    Status = PVZGridPlacementCommitStatus.RequiresAdjacentCellValidation,
                    Analysis = analysis,
                    Message = "Single-cell gate passed. CobCannon must be validated against its adjacent Grid before any model mutation."
                };
            }

            if (analysis.Status != PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule)
            {
                return new PVZGridPlacementCommitResult
                {
                    Status = PVZGridPlacementCommitStatus.Rejected,
                    Analysis = analysis,
                    Message = "Placement analysis rejected this cell; the model was not changed."
                };
            }

            if (!SnapshotMatchesModel(row, column, cell))
            {
                return new PVZGridPlacementCommitResult
                {
                    Status = PVZGridPlacementCommitStatus.SnapshotMismatch,
                    Analysis = analysis,
                    Message = "Cell snapshot and ordered grid model differ; refusing to mutate stale or ambiguous state."
                };
            }

            PVZGridPlacementOccupant replaced = analysis.RepairTarget ?? analysis.FusionTarget;
            int replacedIndex = -1;
            if (replaced != null)
            {
                for (int i = 0; i < cell.Occupants.Count; i++)
                {
                    if (ReferenceEquals(cell.Occupants[i], replaced))
                    {
                        replacedIndex = i;
                        break;
                    }
                }

                if (replacedIndex < 0)
                {
                    return new PVZGridPlacementCommitResult
                    {
                        Status = PVZGridPlacementCommitStatus.SnapshotMismatch,
                        Analysis = analysis,
                        Message = "The selected fusion/repair target is not present in the supplied cell snapshot."
                    };
                }
            }

            bool changed;
            if (replacedIndex >= 0)
            {
                changed = _grid.TryReplacePlantTypeAt(
                    row, column, replacedIndex, replaced.PlantType, analysis.ResolvedPlantType);
                if (!changed)
                {
                    return new PVZGridPlacementCommitResult
                    {
                        Status = PVZGridPlacementCommitStatus.SnapshotMismatch,
                        Analysis = analysis,
                        Message = "The expected model slot changed before commit."
                    };
                }

                cell.Occupants.RemoveAt(replacedIndex);
                cell.Occupants.Add(new PVZGridPlacementOccupant(analysis.ResolvedPlantType));
            }
            else
            {
                changed = _grid.TryAppendPlantType(row, column, analysis.ResolvedPlantType);
                if (!changed)
                {
                    return new PVZGridPlacementCommitResult
                    {
                        Status = PVZGridPlacementCommitStatus.SnapshotMismatch,
                        Analysis = analysis,
                        Message = "The target cell became unavailable before commit."
                    };
                }

                cell.Occupants.Add(new PVZGridPlacementOccupant(analysis.ResolvedPlantType));
            }

            return new PVZGridPlacementCommitResult
            {
                Status = PVZGridPlacementCommitStatus.Committed,
                Analysis = analysis,
                Message = "Accepted placement was applied to the ordered data-grid projection."
            };
        }

        private bool SnapshotMatchesModel(int row, int column, PVZGridPlacementCellState cell)
        {
            if (cell == null || !_grid.IsInBounds(row, column)) return false;

            int[] modelTypes;
            if (!_grid.TryGetPlantTypes(row, column, out modelTypes)) return false;
            if (modelTypes.Length != cell.Occupants.Count) return false;

            for (int i = 0; i < modelTypes.Length; i++)
            {
                PVZGridPlacementOccupant occupant = cell.Occupants[i];
                if (occupant == null || modelTypes[i] != occupant.PlantType)
                    return false;
            }
            return true;
        }
    }
}
