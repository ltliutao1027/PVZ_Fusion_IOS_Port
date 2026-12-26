using System;
using PVZFusion.IOSPort.Data;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Applies only recipe-backed fusion to the data grid.
    /// It does not spend sun, consume a seed packet, animate, or enforce terrain rules;
    /// those responsibilities belong to the reconstructed gameplay layer.
    /// </summary>
    public sealed class PVZPlantFusionService
    {
        private readonly PVZGridModel _grid;
        private readonly PVZFusionRecipeDatabase _recipes;

        public PVZPlantFusionService(PVZGridModel grid, PVZFusionRecipeDatabase recipes)
        {
            if (grid == null) throw new ArgumentNullException("grid");
            if (recipes == null) throw new ArgumentNullException("recipes");
            _grid = grid;
            _recipes = recipes;
        }

        /// <summary>
        /// Checks whether incomingPlantType can fuse with the explicitly selected
        /// existingPlantType in this cell, without changing the grid.
        /// </summary>
        public bool TryPreviewFusion(
            int row,
            int column,
            int incomingPlantType,
            int existingPlantType,
            out int resultPlantType)
        {
            resultPlantType = -1;
            if (!_grid.IsInBounds(row, column)) return false;

            int[] currentTypes;
            if (!_grid.TryGetPlantTypes(row, column, out currentTypes)) return false;

            bool existingFound = false;
            for (int i = 0; i < currentTypes.Length; i++)
            {
                if (currentTypes[i] == existingPlantType)
                {
                    existingFound = true;
                    break;
                }
            }

            if (!existingFound) return false;
            return _recipes.TryResolve(incomingPlantType, existingPlantType, out resultPlantType);
        }

        /// <summary>
        /// Replaces one matching existing plant type with the recipe result.
        /// The caller remains responsible for consuming/validating the incoming
        /// plant inventory item and applying any cost or placement restrictions.
        /// </summary>
        public bool TryCommitFusion(
            int row,
            int column,
            int incomingPlantType,
            int existingPlantType,
            out int resultPlantType)
        {
            if (!TryPreviewFusion(row, column, incomingPlantType, existingPlantType, out resultPlantType))
                return false;

            if (!_grid.TryRemovePlantType(row, column, existingPlantType))
            {
                resultPlantType = -1;
                return false;
            }

            if (_grid.TryAddPlantType(row, column, resultPlantType))
                return true;

            // Defensive rollback; an in-bounds add should normally succeed.
            _grid.TryAddPlantType(row, column, existingPlantType);
            resultPlantType = -1;
            return false;
        }
    }
}
