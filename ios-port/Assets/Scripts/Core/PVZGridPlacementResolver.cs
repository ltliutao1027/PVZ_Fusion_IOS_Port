using System;
using System.Collections.Generic;
using PVZFusion.IOSPort.Data;

namespace PVZFusion.IOSPort.Core
{
    public enum PVZGridPlacementStatus
    {
        RejectedOutOfBounds,
        RejectedByRecoveredTerrainGate,
        RejectedMissingGrave,
        RequiresSpecialPlantRule,
        RequiresLayerCompatibility,
        RequiresAdjacentCellValidation
    }

    /// <summary>
    /// Snapshot of the recovered Grid terrain fields. GridType numeric meanings
    /// are preserved as raw values until the complete enum is confirmed.
    /// </summary>
    public sealed class PVZGridPlacementCellState
    {
        public int Row { get; set; }
        public int Column { get; set; }
        public int GridType { get; set; }
        public bool HasGrave { get; set; }
        public bool HasCrater { get; set; }
        public bool HasIce { get; set; }
        public bool HasVase { get; set; }
        public IList<PVZGridPlacementOccupant> Occupants { get; private set; }

        public PVZGridPlacementCellState(int row, int column)
        {
            Row = row;
            Column = column;
            Occupants = new List<PVZGridPlacementOccupant>();
        }

        public bool HasAnyRecoveredTerrainFlag
        {
            get { return HasGrave || HasCrater || HasIce || HasVase; }
        }
    }

    /// <summary>
    /// Evidence-oriented occupant snapshot. Health is optional because only
    /// repairable occupants need it; grabbed/dead/off-ground state is explicit.
    /// </summary>
    public sealed class PVZGridPlacementOccupant
    {
        public int PlantType { get; private set; }
        public bool IsUnityObjectNull { get; set; }
        public bool IsDead { get; set; }
        public bool IsOffGround { get; set; }
        public bool IsBeingGrabbed { get; set; }
        public bool HasHealthComponent { get; set; }
        public float CurrentHealth { get; set; }
        public float MaxHealth { get; set; }

        public PVZGridPlacementOccupant(int plantType)
        {
            PlantType = plantType;
        }

        public PVZPlaceLayer PlaceLayer
        {
            get { return PVZPlantPlacementCatalog.GetPlaceLayer(PlantType); }
        }

        /// <summary>
        /// Mirrors Grid.OccupiesCell: dead and off-ground entities do not
        /// occupy the cell. Grabbed state is intentionally not part of this test.
        /// </summary>
        public bool IsLiveCellOccupant
        {
            get { return !IsUnityObjectNull && !IsDead && !IsOffGround; }
        }
    }

    public sealed class PVZGridPlacementResult
    {
        public PVZGridPlacementStatus Status { get; internal set; }
        public int IncomingPlantType { get; internal set; }
        public int ResolvedPlantType { get; internal set; }
        public int RequiredColumnSpan { get; internal set; }
        public PVZGridPlacementOccupant FusionTarget { get; internal set; }
        public PVZGridPlacementOccupant RepairTarget { get; internal set; }
        public PVZGridPlacementOccupant ReplacedOccupant { get; internal set; }
        public string EvidenceNote { get; internal set; }
    }

    /// <summary>
    /// Conservative port-side reconstruction of the front half of Grid placement.
    /// It resolves recipe fusion and recovered geometry/terrain gates, then reports
    /// unresolved special/layer branches instead of guessing that placement succeeds.
    /// This class deliberately does not claim full parity with CanPlaceInCell.
    /// </summary>
    public sealed class PVZGridPlacementResolver
    {
        private readonly PVZGridModel _grid;
        private readonly PVZGridFusionTargetResolver _fusionTargets;

        public PVZGridPlacementResolver(PVZGridModel grid, PVZFusionRecipeDatabase recipes)
        {
            if (grid == null) throw new ArgumentNullException("grid");
            if (recipes == null) throw new ArgumentNullException("recipes");
            _grid = grid;
            _fusionTargets = new PVZGridFusionTargetResolver(recipes);
        }

        /// <summary>
        /// Mirrors the compiler-generated predicate used by GetNormalPlant:
        /// skip ignored/moving entities, require OccupiesCell, then accept
        /// PlaceLayer values below 2 (Land or Water). Grabbed is not filtered.
        /// </summary>
        public static PVZGridPlacementOccupant FindNormalPlant(
            IList<PVZGridPlacementOccupant> occupants,
            PVZGridPlacementOccupant ignored,
            PVZGridPlacementOccupant moving)
        {
            if (occupants == null) return null;
            for (int i = 0; i < occupants.Count; i++)
            {
                PVZGridPlacementOccupant candidate = occupants[i];
                if (candidate == null ||
                    ReferenceEquals(candidate, ignored) ||
                    ReferenceEquals(candidate, moving) ||
                    !candidate.IsLiveCellOccupant)
                    continue;

                if ((int)candidate.PlaceLayer < 2)
                    return candidate;
            }
            return null;
        }

        /// <summary>
        /// Mirrors the compiler-generated predicate used by GetPlantOnLayer:
        /// skip ignored/moving entities, require OccupiesCell, then require
        /// exact PlaceLayer equality. Grabbed is not filtered by this query.
        /// </summary>
        public static PVZGridPlacementOccupant FindPlantOnLayer(
            IList<PVZGridPlacementOccupant> occupants,
            PVZPlaceLayer layer,
            PVZGridPlacementOccupant ignored,
            PVZGridPlacementOccupant moving)
        {
            if (occupants == null) return null;
            for (int i = 0; i < occupants.Count; i++)
            {
                PVZGridPlacementOccupant candidate = occupants[i];
                if (candidate == null ||
                    ReferenceEquals(candidate, ignored) ||
                    ReferenceEquals(candidate, moving) ||
                    !candidate.IsLiveCellOccupant)
                    continue;

                if (candidate.PlaceLayer == layer)
                    return candidate;
            }
            return null;
        }

        /// <summary>
        /// Mirrors GetSupportPlant: return the first LilyPad occupant if any;
        /// otherwise return the first Pot occupant.
        /// </summary>
        public static PVZGridPlacementOccupant FindSupportPlant(
            IList<PVZGridPlacementOccupant> occupants,
            PVZGridPlacementOccupant ignored,
            PVZGridPlacementOccupant moving)
        {
            PVZGridPlacementOccupant support = FindPlantOnLayer(
                occupants, PVZPlaceLayer.LilyPad, ignored, moving);
            return support ?? FindPlantOnLayer(
                occupants, PVZPlaceLayer.Pot, ignored, moving);
        }

        /// <summary>
        /// Mirrors the final conjunction in Grid.CanPlaceCobCannon. The caller
        /// must obtain neighborCellPlacementAccepted by running the native
        /// CanPlaceInCell(47, ...) equivalent on the adjacent Grid; this helper
        /// only combines the verified prerequisites and support comparison.
        /// </summary>
        public static bool CanCompleteCobCannonPair(
            bool adjacentGridExists,
            bool adjacentCellPlacementAccepted,
            PVZGridPlacementOccupant firstSupport,
            PVZGridPlacementOccupant secondSupport)
        {
            return adjacentGridExists &&
                   adjacentCellPlacementAccepted &&
                   HasEquivalentSupportOccupant(firstSupport, secondSupport);
        }

        /// <summary>
        /// Mirrors the final support comparison in Grid.CanPlaceCobCannon:
        /// both cells must either have no support occupant, or have the same
        /// support PlantType. Callers must pass the result of GetSupportPlant
        /// (LilyPad first, then Pot), not an arbitrary occupant.
        /// </summary>
        public static bool HasEquivalentSupportOccupant(
            PVZGridPlacementOccupant firstSupport,
            PVZGridPlacementOccupant secondSupport)
        {
            if (firstSupport == null || secondSupport == null)
                return firstSupport == null && secondSupport == null;

            return firstSupport.PlantType == secondSupport.PlantType;
        }

        public bool CanPlaceOrRepair(
            PVZGridPlacementOccupant occupant,
            int incomingPlantType,
            bool allowRepair,
            bool wallnutFirstAidEnabled,
            out PVZGridPlacementOccupant replacedOccupant)
        {
            replacedOccupant = null;
            if (occupant == null)
                return true;

            if (!allowRepair || !occupant.HasHealthComponent)
                return false;

            if (!PVZPlantPlacementCatalog.CanRepair(
                wallnutFirstAidEnabled,
                incomingPlantType,
                occupant.PlantType,
                occupant.IsBeingGrabbed,
                occupant.CurrentHealth,
                occupant.MaxHealth))
                return false;

            replacedOccupant = occupant;
            return true;
        }

        public PVZGridPlacementResult Analyze(
            int row,
            int column,
            int incomingPlantType,
            PVZGridPlacementCellState cell,
            PVZGridPlacementOccupant movingOccupant,
            bool wallnutFirstAidEnabled)
        {
            PVZGridPlacementResult result = new PVZGridPlacementResult
            {
                IncomingPlantType = incomingPlantType,
                ResolvedPlantType = incomingPlantType,
                RequiredColumnSpan = PVZPlantPlacementCatalog.GetColumnSpan(incomingPlantType)
            };

            if (!_grid.IsInBounds(row, column) ||
                cell == null ||
                cell.Row != row ||
                cell.Column != column ||
                column + result.RequiredColumnSpan > _grid.ColumnCount)
            {
                result.Status = PVZGridPlacementStatus.RejectedOutOfBounds;
                result.EvidenceNote = "Grid coordinates or recovered plant column span exceed the configured board.";
                return result;
            }

            // Reuse the already recovered first-match fusion semantics. The
            // placement snapshot is converted without changing source order.
            List<PVZPlantOccupant> fusionCandidates = new List<PVZPlantOccupant>();
            List<PVZGridPlacementOccupant> sourceCandidates = new List<PVZGridPlacementOccupant>();
            PVZPlantOccupant moving = null;
            for (int i = 0; i < cell.Occupants.Count; i++)
            {
                PVZGridPlacementOccupant occupant = cell.Occupants[i];
                if (occupant == null) continue;
                PVZPlantOccupant candidate = new PVZPlantOccupant(occupant.PlantType)
                {
                    IsDead = occupant.IsDead,
                    IsOffGround = occupant.IsOffGround,
                    IsBeingGrabbed = occupant.IsBeingGrabbed
                };
                fusionCandidates.Add(candidate);
                sourceCandidates.Add(occupant);
                if (ReferenceEquals(occupant, movingOccupant))
                    moving = candidate;
            }

            PVZPlantOccupant fusionTarget;
            int fusionResult;
            if (_fusionTargets.TryFindTarget(
                fusionCandidates, moving, incomingPlantType,
                out fusionTarget, out fusionResult))
            {
                result.ResolvedPlantType = fusionResult;
                for (int i = 0; i < fusionCandidates.Count; i++)
                {
                    if (ReferenceEquals(fusionCandidates[i], fusionTarget))
                    {
                        result.FusionTarget = sourceCandidates[i];
                        break;
                    }
                }
            }

            int type = result.ResolvedPlantType;
            result.RequiredColumnSpan = PVZPlantPlacementCatalog.GetColumnSpan(type);
            if (column + result.RequiredColumnSpan > _grid.ColumnCount)
            {
                result.Status = PVZGridPlacementStatus.RejectedOutOfBounds;
                result.EvidenceNote = "The resolved fusion result does not fit its recovered column span.";
                return result;
            }

            if (type == 47)
            {
                result.Status = PVZGridPlacementStatus.RequiresAdjacentCellValidation;
                result.EvidenceNote = "CobCannon requires a second-cell CanPlaceInCell check and support-layer equivalence check.";
                return result;
            }

            if (type == 11)
            {
                if (!cell.HasGrave)
                {
                    result.Status = PVZGridPlacementStatus.RejectedMissingGrave;
                    result.EvidenceNote = "GraveBuster (11) enters a dedicated branch gated by Grid.hasGrave.";
                    return result;
                }

                result.Status = PVZGridPlacementStatus.RequiresSpecialPlantRule;
                result.EvidenceNote = "GraveBuster passed the grave gate; its remaining CanPlaceOrRepair outcome is not fully modeled.";
                return result;
            }

            if (type == 35)
            {
                result.Status = PVZGridPlacementStatus.RequiresSpecialPlantRule;
                result.EvidenceNote = "CoffeeBean (35) uses a dedicated layer-4 occupant branch; target eligibility and replacement semantics remain to be modeled.";
                return result;
            }

            // These four exact IDs are selected by the native bit mask in CanPlaceInCell
            // and require GridType == 2 after the common terrain-flag checks.
            if (PVZPlantPlacementCatalog.IsSpecialGridTypeTwoPlant(type))
            {
                if (cell.HasAnyRecoveredTerrainFlag || cell.GridType != 2)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredTerrainGate;
                    result.EvidenceNote = "The recovered CanPlaceInCell branch rejects terrain flags and requires GridType 2 for IDs 16, 19, 24, and 39.";
                    return result;
                }

                result.Status = PVZGridPlacementStatus.RequiresLayerCompatibility;
                result.EvidenceNote = "GridType 2 gate passed; existing support/normal occupants still require the remaining layer checks.";
                return result;
            }

            // Common branch: all four serialized terrain flags must be clear;
            // GridType must be in 0..3 and cannot equal 1.
            if (cell.HasAnyRecoveredTerrainFlag ||
                cell.GridType < 0 ||
                cell.GridType > 3 ||
                cell.GridType == 1)
            {
                result.Status = PVZGridPlacementStatus.RejectedByRecoveredTerrainGate;
                result.EvidenceNote = "The recovered common CanPlaceInCell branch rejects hasGrave/hasCrater/hasIce/hasVase and GridType outside 0..3 or equal to 1.";
                return result;
            }

            // Repair is an independent candidate and only succeeds with the
            // Board feature flag, exact type match, non-grabbed occupant and
            // HealthComponent threshold proven in Grid.CanRepair.
            for (int i = 0; i < cell.Occupants.Count; i++)
            {
                PVZGridPlacementOccupant occupant = cell.Occupants[i];
                if (occupant == null ||
                    ReferenceEquals(occupant, movingOccupant) ||
                    ReferenceEquals(occupant, result.FusionTarget) ||
                    occupant.PlaceLayer != PVZPlaceLayer.Land ||
                    !occupant.IsLiveCellOccupant ||
                    occupant.IsBeingGrabbed ||
                    !occupant.HasHealthComponent)
                    continue;

                if (PVZPlantPlacementCatalog.CanRepair(
                    wallnutFirstAidEnabled,
                    type,
                    occupant.PlantType,
                    occupant.IsBeingGrabbed,
                    occupant.CurrentHealth,
                    occupant.MaxHealth))
                {
                    result.RepairTarget = occupant;
                    break;
                }
            }

            result.Status = PVZGridPlacementStatus.RequiresLayerCompatibility;
            result.EvidenceNote = result.RepairTarget != null
                ? "A recovered repair candidate exists, but the full CanPlaceOrRepair and layer-priority return path is not yet integrated."
                : "Common terrain gate passed; normal/support/pumpkin occupant compatibility remains to be resolved.";
            return result;
        }
    }
}
