using System;
using System.Collections.Generic;
using PVZFusion.IOSPort.Data;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Minimal port-side view of a NewPVZ PlantEntity for cell fusion lookup.
    /// Runtime integration should populate these flags from the real entity.
    /// </summary>
    public sealed class PVZPlantOccupant
    {
        public int PlantType { get; private set; }
        public bool IsUnityObjectNull { get; set; }
        public bool IsDead { get; set; }
        public bool IsOffGround { get; set; }
        public bool IsBeingGrabbed { get; set; }

        public PVZPlantOccupant(int plantType)
        {
            PlantType = plantType;
        }

        /// <summary>
        /// Mirrors Grid.OccupiesCell plus FindFusionTarget's grabbed-state filter.
        /// </summary>
        public bool IsEligibleFusionOccupant
        {
            get { return !IsUnityObjectNull && !IsDead && !IsOffGround && !IsBeingGrabbed; }
        }
    }

    /// <summary>
    /// Evidence-backed first-match fusion target lookup for one Grid's plant list.
    /// Does not apply terrain/layer/repair rules; those are resolved by Grid placement.
    /// </summary>
    public sealed class PVZGridFusionTargetResolver
    {
        private readonly PVZFusionRecipeDatabase _recipes;

        public PVZGridFusionTargetResolver(PVZFusionRecipeDatabase recipes)
        {
            if (recipes == null) throw new ArgumentNullException("recipes");
            _recipes = recipes;
        }

        /// <summary>
        /// Searches occupants in their existing list order, skipping the moving
        /// plant and entities that do not currently occupy the cell. Returns the
        /// first candidate with a matching recovered fusion recipe.
        /// </summary>
        public bool TryFindTarget(
            IList<PVZPlantOccupant> occupants,
            PVZPlantOccupant moving,
            int incomingPlantType,
            out PVZPlantOccupant target,
            out int resultPlantType)
        {
            target = null;
            resultPlantType = -1;
            if (occupants == null) return false;

            for (int i = 0; i < occupants.Count; i++)
            {
                PVZPlantOccupant candidate = occupants[i];
                if (candidate == null || ReferenceEquals(candidate, moving))
                    continue;
                if (!candidate.IsEligibleFusionOccupant)
                    continue;

                int result;
                if (!_recipes.TryResolve(incomingPlantType, candidate.PlantType, out result))
                    continue;

                target = candidate;
                resultPlantType = result;
                return true;
            }

            return false;
        }
    }
}
