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
        RejectedMissingNormalPlant,
        RejectedByRecoveredOccupancyGate,
        AcceptedByRecoveredSpecialRule,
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
        // Raw native state bytes at offsets 0x80..0x82; names remain neutral.
        public bool NativeState80 { get; set; }
        public bool NativeState81 { get; set; }
        public bool NativeState82 { get; set; }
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
        /// Mirrors Grid.OccupiesCell: destroyed/null, dead and off-ground
        /// entities do not occupy the cell. Grabbed is intentionally not tested.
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
        public PVZGridPlacementOccupant NormalPlant { get; internal set; }
        public PVZGridPlacementOccupant SupportPlant { get; internal set; }
        public bool IsLilyPadSupportUsable { get; internal set; }
        public bool IsFlowerPotSupportUsable { get; internal set; }
        public PVZGridPlacementOccupant PumpkinPlant { get; internal set; }
        public PVZGridPlacementOccupant FlyLayerPlant { get; internal set; }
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
                    IsUnityObjectNull = occupant.IsUnityObjectNull,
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

            // CanPlaceInCell performs these independent queries before entering
            // its plant-type branch tree. Preserve their first-match results.
            result.NormalPlant = FindNormalPlant(cell.Occupants, result.FusionTarget, movingOccupant);
            result.SupportPlant = FindSupportPlant(cell.Occupants, result.FusionTarget, movingOccupant);
            // Native branch derives separate non-grabbed predicates from the
            // selected SupportPlant when its PlantType is LilyPad (16) or
            // FlowerPot (33). The raw 0x82 byte is preserved without naming it.
            result.IsLilyPadSupportUsable = result.SupportPlant != null &&
                result.SupportPlant.PlantType == 16 &&
                !result.SupportPlant.NativeState82;
            result.IsFlowerPotSupportUsable = result.SupportPlant != null &&
                result.SupportPlant.PlantType == 33 &&
                !result.SupportPlant.NativeState82;
            result.PumpkinPlant = FindPlantOnLayer(cell.Occupants, PVZPlaceLayer.Pumpkin, result.FusionTarget, movingOccupant);
            result.RequiredColumnSpan = PVZPlantPlacementCatalog.GetColumnSpan(type);
            if (column + result.RequiredColumnSpan > _grid.ColumnCount)
            {
                result.Status = PVZGridPlacementStatus.RejectedOutOfBounds;
                result.EvidenceNote = "The resolved fusion result does not fit its recovered column span.";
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

                if (result.NormalPlant == null)
                {
                    result.Status = PVZGridPlacementStatus.RejectedMissingNormalPlant;
                    result.EvidenceNote = "Native GraveBuster branch returns Unity Object != null(GetNormalPlant result) after the hasGrave gate; a missing NormalPlant therefore rejects placement.";
                    return result;
                }

                result.Status = PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule;
                result.EvidenceNote = "Native GraveBuster branch requires hasGrave and a non-null GetNormalPlant result, then returns true.";
                return result;
            }

            if (type == 35)
            {
                result.FlyLayerPlant = FindPlantOnLayer(
                    cell.Occupants, PVZPlaceLayer.Fly, result.FusionTarget, movingOccupant);

                // Native CoffeeBean branch requires a Fly-layer occupant,
                // a NormalPlant in the exact IsMushroom set, and raw state
                // bytes [0x80]=1, [0x81]=0, [0x82]=0.
                if (result.FlyLayerPlant == null ||
                    result.NormalPlant == null ||
                    !PVZPlantPlacementCatalog.IsMushroom(result.NormalPlant.PlantType) ||
                    !result.NormalPlant.NativeState80 ||
                    result.NormalPlant.NativeState81 ||
                    result.NormalPlant.NativeState82)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "CoffeeBean requires a Fly-layer occupant plus a NormalPlant in the exact IsMushroom set with native state bytes 0x80=1, 0x81=0, 0x82=0.";
                    return result;
                }

                result.Status = PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule;
                result.EvidenceNote = "CoffeeBean passed its recovered Fly-layer, mushroom-type, and raw native-state gates. Raw state byte meanings remain unnamed pending metadata mapping.";
                return result;
            }

            // The native bitmask selects exactly IDs 16, 19, 24, and 43.
            // After terrain/GridType gates it requires NormalPlant != null
            // and SupportPlant == null, in that order.
            if (PVZPlantPlacementCatalog.IsSpecialGridTypeTwoPlant(type))
            {
                if (cell.HasAnyRecoveredTerrainFlag || cell.GridType != 2)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredTerrainGate;
                    result.EvidenceNote = "The recovered CanPlaceInCell branch rejects terrain flags and requires GridType 2 for IDs 16, 19, 24, and 43.";
                    return result;
                }

                if (result.NormalPlant == null)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "The GridType 2 special branch requires a non-null NormalPlant.";
                    return result;
                }

                if (result.SupportPlant != null)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "The GridType 2 special branch requires a null SupportPlant.";
                    return result;
                }

                result.Status = PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule;
                result.EvidenceNote = "The exact native ID set passed GridType 2, non-null NormalPlant, and null SupportPlant gates.";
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

            // PotatoMine shares the native Pumpkin-layer repair target used by the tail call.
            // A usable LilyPad is a hard rejection; otherwise the native tail
            // requires no ignored fusion target and permits repair only when
            // there is no moving occupant.
            if (type == 4)
            {
                if (result.IsLilyPadSupportUsable || result.FusionTarget != null)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "PotatoMine rejects usable LilyPad support and requires a null fusion target.";
                    return result;
                }

                PVZGridPlacementOccupant potatoRepairTarget;
                bool potatoCellAccepted = CanPlaceOrRepair(result.PumpkinPlant, type,
                    movingOccupant == null, wallnutFirstAidEnabled, out potatoRepairTarget);
                result.RepairTarget = potatoRepairTarget;
                if (!potatoCellAccepted)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "PotatoMine failed CanPlaceOrRepair on the Pumpkin layer with allowRepair = (moving occupant is null).";
                    return result;
                }

                result.Status = PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule;
                result.EvidenceNote = "PotatoMine passed its recovered LilyPad, fusion-target, and Pumpkin-layer repair gates.";
                return result;
            }

            // CobCannon's single-cell branch first rejects a Pumpkin-layer
            // occupant and tests CanPlaceOrRepair on that same layer. The
            // adjacent Grid/support pair is a separate caller-side condition.
            if (type == 47)
            {
                if (result.PumpkinPlant != null || result.FusionTarget != null)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "CobCannon rejects a Pumpkin-layer occupant or an ignored fusion target.";
                    return result;
                }

                PVZGridPlacementOccupant cobRepairTarget;
                bool cobCellAccepted = CanPlaceOrRepair(result.PumpkinPlant, type,
                    movingOccupant == null, wallnutFirstAidEnabled, out cobRepairTarget);
                result.RepairTarget = cobRepairTarget;
                if (!cobCellAccepted)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "CobCannon requires an empty Pumpkin-layer query and no ignored fusion target; CanPlaceOrRepair is evaluated on the Pumpkin-layer occupant.";
                    return result;
                }

                result.Status = PVZGridPlacementStatus.RequiresAdjacentCellValidation;
                result.EvidenceNote = "Single-cell CobCannon gate passed; adjacent-cell CanPlaceInCell and support equivalence are still required.";
                return result;
            }

            // Pumpkin has three support/GridType routes, then tests its
            // Pumpkin-layer occupant through CanPlaceOrRepair.
            if (type == 30)
            {
                if (!result.IsLilyPadSupportUsable && cell.GridType == 2 &&
                    (result.NormalPlant == null || result.NormalPlant.PlantType != 43))
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "Pumpkin on GridType 2 without a usable LilyPad requires NormalPlant type 43 (Cattail).";
                    return result;
                }

                if (cell.GridType == 3 && !result.IsFlowerPotSupportUsable)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "Pumpkin on GridType 3 requires a usable FlowerPot support (33).";
                    return result;
                }

                if ((result.NormalPlant != null && result.NormalPlant.PlantType == 47) ||
                    result.FusionTarget != null)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "Pumpkin rejects a CobCannon NormalPlant and requires no ignored fusion target.";
                    return result;
                }

                PVZGridPlacementOccupant pumpkinRepairTarget;
                bool pumpkinCellAccepted = CanPlaceOrRepair(result.PumpkinPlant, type,
                    movingOccupant == null, wallnutFirstAidEnabled, out pumpkinRepairTarget);
                result.RepairTarget = pumpkinRepairTarget;
                if (!pumpkinCellAccepted)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "Pumpkin failed CanPlaceOrRepair on the Pumpkin layer with allowRepair = (moving occupant is null).";
                    return result;
                }

                result.Status = PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule;
                result.EvidenceNote = "Pumpkin passed its support/GridType route and Pumpkin-layer CanPlaceOrRepair gate.";
                return result;
            }

            // FlowerPot (33) has a dedicated empty-cell route:
            // NormalPlant, SupportPlant, and Pumpkin-layer queries must all
            // be Unity-null. This is a null check, not an occupancy repair.
            if (type == 33)
            {
                if (result.NormalPlant != null ||
                    result.SupportPlant != null ||
                    result.PumpkinPlant != null)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "FlowerPot (33) requires NormalPlant, SupportPlant, and Pumpkin-layer query results all to be null.";
                    return result;
                }

                result.Status = PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule;
                result.EvidenceNote = "FlowerPot (33) passed its recovered three-query empty-cell branch.";
                return result;
            }

            if (type == 21 || type == 46)
            {
                if (cell.GridType != 0)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredTerrainGate;
                    result.EvidenceNote = "Spikeweed (21) and Spikerock (46) require GridType 0 (Grass) in their dedicated native branch.";
                    return result;
                }

                if (result.SupportPlant != null)
                {
                    result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                    result.EvidenceNote = "The native Spikeweed/Spikerock branch rejects a non-null GetSupportPlant result after the Grass gate.";
                    return result;
                }
            }

            // The shared native tail used by the remaining common-branch
            // plants checks that the ignored fusion-target argument is null,
            // then calls CanPlaceOrRepair with the Pumpkin-layer query and
            // allowRepair = (moving occupant is null).
            if (result.FusionTarget != null)
            {
                result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                result.EvidenceNote = "The common CanPlaceInCell tail rejects a non-null ignored fusion-target argument.";
                return result;
            }

            PVZGridPlacementOccupant commonRepairTarget;
            bool commonCellAccepted = CanPlaceOrRepair(result.PumpkinPlant, type,
                movingOccupant == null, wallnutFirstAidEnabled, out commonRepairTarget);
            result.RepairTarget = commonRepairTarget;
            if (!commonCellAccepted)
            {
                result.Status = PVZGridPlacementStatus.RejectedByRecoveredOccupancyGate;
                result.EvidenceNote = "The common CanPlaceInCell tail failed CanPlaceOrRepair on the Pumpkin layer.";
                return result;
            }

            result.Status = PVZGridPlacementStatus.AcceptedByRecoveredSpecialRule;
            result.EvidenceNote = "Recovered terrain, support, fusion-target, and Pumpkin-layer repair gates passed; no further common-tail condition remains.";
            return result;
        }
    }
}
