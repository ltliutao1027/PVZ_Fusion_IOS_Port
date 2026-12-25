using System;

namespace PVZFusion.IOSPort.Data
{
    /// <summary>Runtime queries over the recovered fusion recipe list.</summary>
    public sealed class PVZFusionRecipeDatabase
    {
        private readonly PVZFusionRecipe[] _recipes;

        public PVZFusionRecipeDatabase(PVZFusionRecipeConfig config)
        {
            if (config == null || config.recipes == null)
                throw new ArgumentException("A populated fusion recipe config is required.", "config");
            _recipes = config.recipes;
        }

        public int Count { get { return _recipes.Length; } }

        public bool TryResolve(int incomingPlantType, int existingPlantType, out int resultPlantType)
        {
            for (int i = 0; i < _recipes.Length; i++)
            {
                PVZFusionRecipe recipe = _recipes[i];
                if (recipe == null) continue;

                bool direct = recipe.incoming == incomingPlantType &&
                              recipe.existing == existingPlantType;
                bool reversed = recipe.unordered == 1 &&
                                recipe.incoming == existingPlantType &&
                                recipe.existing == incomingPlantType;
                if (direct || reversed)
                {
                    resultPlantType = recipe.result;
                    return true;
                }
            }

            resultPlantType = -1;
            return false;
        }
    }

    /// <summary>Runtime lookup for a base plant's named evolution routes.</summary>
    public sealed class PVZPlantEvolutionDatabase
    {
        private readonly PVZPlantEvolutionEntry[] _plants;

        public PVZPlantEvolutionDatabase(PVZPlantEvolutionConfig config)
        {
            if (config == null || config.plants == null)
                throw new ArgumentException("A populated evolution config is required.", "config");
            _plants = config.plants;
        }

        public bool TryGetRoutes(string basePlant, out PVZPlantEvolutionRoute[] routes)
        {
            for (int i = 0; i < _plants.Length; i++)
            {
                PVZPlantEvolutionEntry entry = _plants[i];
                if (entry == null || entry.value == null) continue;
                string key = string.IsNullOrEmpty(entry.value.basePlant) ? entry.key : entry.value.basePlant;
                if (string.Equals(key, basePlant, StringComparison.OrdinalIgnoreCase))
                {
                    routes = entry.value.routes ?? Array.Empty<PVZPlantEvolutionRoute>();
                    return true;
                }
            }
            routes = Array.Empty<PVZPlantEvolutionRoute>();
            return false;
        }
    }
}
