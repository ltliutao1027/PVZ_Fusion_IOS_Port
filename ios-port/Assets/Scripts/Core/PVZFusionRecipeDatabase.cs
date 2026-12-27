using System;
using System.Collections.Generic;
using PVZFusion.IOSPort.Data;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Runtime lookup for recovered PlantFusionRecipes entries.
    /// Ordered recipes register only their authored direction; unordered
    /// recipes register both directions, matching EntityManager initialization.
    /// </summary>
    public sealed class PVZFusionRecipeDatabase
    {
        private readonly Dictionary<long, int> _results =
            new Dictionary<long, int>();

        public int Count { get; private set; }

        public PVZFusionRecipeDatabase(PVZFusionRecipeConfig config)
        {
            if (config == null)
                throw new ArgumentNullException("config");
            if (config.recipes == null)
                throw new ArgumentException("Fusion recipe list is missing.", "config");

            for (int i = 0; i < config.recipes.Length; i++)
            {
                PVZFusionRecipe recipe = config.recipes[i];
                if (recipe == null)
                    throw new ArgumentException("Fusion recipe " + i + " is null.", "config");
                if (recipe.incoming < 0 || recipe.existing < 0 || recipe.result < 0)
                    throw new ArgumentException("Fusion recipe " + i + " has a negative plant type.", "config");
                if (recipe.unordered != 0 && recipe.unordered != 1)
                    throw new ArgumentException("Fusion recipe " + i + " has an invalid unordered flag.", "config");

                Add(recipe.incoming, recipe.existing, recipe.result, i);
                if (recipe.unordered == 1 && recipe.incoming != recipe.existing)
                    Add(recipe.existing, recipe.incoming, recipe.result, i);
                Count++;
            }
        }

        public bool TryResolve(int incomingPlantType, int existingPlantType, out int resultPlantType)
        {
            if (incomingPlantType < 0 || existingPlantType < 0)
            {
                resultPlantType = -1;
                return false;
            }

            return _results.TryGetValue(MakeKey(incomingPlantType, existingPlantType), out resultPlantType);
        }

        private void Add(int incoming, int existing, int result, int recipeIndex)
        {
            long key = MakeKey(incoming, existing);
            if (_results.ContainsKey(key))
                throw new ArgumentException("Fusion recipe " + recipeIndex +
                    " duplicates an existing ordered pair (" + incoming + ", " + existing + ").");

            _results.Add(key, result);
        }

        private static long MakeKey(int incoming, int existing)
        {
            return ((long)incoming << 32) | (uint)existing;
        }
    }
}
