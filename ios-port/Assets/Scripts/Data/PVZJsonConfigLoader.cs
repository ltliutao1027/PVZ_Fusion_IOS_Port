using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Data
{
    /// <summary>Validated JSON loaders for TextAsset-backed extracted configs.</summary>
    public static class PVZJsonConfigLoader
    {
        public static bool TryLoadLevel(TextAsset source, out PVZLevelConfig config, out string error)
        {
            config = null;
            if (!ValidateSource(source, out error)) return false;
            try { config = JsonUtility.FromJson<PVZLevelConfig>(source.text); }
            catch (Exception ex) { error = "Level JSON parse failed: " + ex.Message; return false; }
            if (config == null) { error = "Level JSON produced an empty object."; return false; }
            return config.Validate(out error);
        }

        public static bool TryLoadIZLevel(TextAsset source, out PVZIZLevelConfig config, out string error)
        {
            config = null;
            if (!ValidateSource(source, out error)) return false;
            try { config = JsonUtility.FromJson<PVZIZLevelConfig>(source.text); }
            catch (Exception ex) { error = "IZ level JSON parse failed: " + ex.Message; return false; }
            if (config == null) { error = "IZ level JSON produced an empty object."; return false; }
            return config.Validate(out error);
        }

        public static bool TryLoadEvolution(TextAsset source, out PVZPlantEvolutionConfig config, out string error)
        {
            config = null;
            if (!ValidateSource(source, out error)) return false;
            try { config = JsonUtility.FromJson<PVZPlantEvolutionConfig>(source.text); }
            catch (Exception ex) { error = "Evolution JSON parse failed: " + ex.Message; return false; }
            if (config == null || config.plants == null)
            {
                error = "Evolution JSON is missing the plants array.";
                return false;
            }
            for (int i = 0; i < config.plants.Length; i++)
            {
                PVZPlantEvolutionEntry entry = config.plants[i];
                if (entry == null || entry.value == null)
                {
                    error = "Evolution entry " + i + " has no value object.";
                    return false;
                }
                if (entry.value.routes == null) entry.value.routes = Array.Empty<PVZPlantEvolutionRoute>();
            }
            error = null;
            return true;
        }

        public static bool TryLoadFusionRecipes(TextAsset source, out PVZFusionRecipeConfig config, out string error)
        {
            config = null;
            if (!ValidateSource(source, out error)) return false;
            try { config = JsonUtility.FromJson<PVZFusionRecipeConfig>(source.text); }
            catch (Exception ex) { error = "Fusion recipe JSON parse failed: " + ex.Message; return false; }
            if (config == null || config.recipes == null)
            {
                error = "Fusion recipe JSON is missing the recipes array.";
                return false;
            }
            for (int i = 0; i < config.recipes.Length; i++)
            {
                PVZFusionRecipe recipe = config.recipes[i];
                if (recipe == null || recipe.result < 0 || recipe.incoming < 0 || recipe.existing < 0)
                {
                    error = "Fusion recipe " + i + " has invalid plant type IDs.";
                    return false;
                }
                if (recipe.unordered != 0 && recipe.unordered != 1)
                {
                    error = "Fusion recipe " + i + " has an unknown unordered flag.";
                    return false;
                }
            }
            error = null;
            return true;
        }

        private static bool ValidateSource(TextAsset source, out string error)
        {
            if (source == null) { error = "Configuration TextAsset is not assigned."; return false; }
            if (string.IsNullOrWhiteSpace(source.text))
            {
                error = "Configuration TextAsset is empty: " + source.name;
                return false;
            }
            error = null;
            return true;
        }
    }
}
