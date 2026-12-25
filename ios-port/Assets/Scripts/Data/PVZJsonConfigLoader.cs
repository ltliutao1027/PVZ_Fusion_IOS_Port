using System;
using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Data
{
    /// <summary>
    /// Loads TextAsset-backed JSON without inventing enum semantics.
    /// Put JSON files under a Resources folder or assign TextAssets explicitly.
    /// </summary>
    public static class PVZJsonConfigLoader
    {
        public static bool TryLoadLevel(TextAsset source, out PVZLevelConfig config,
            out string error)
        {
            config = null;
            if (!ValidateSource(source, out error))
                return false;

            try
            {
                config = JsonUtility.FromJson<PVZLevelConfig>(source.text);
            }
            catch (Exception exception)
            {
                error = "Level JSON parse failed: " + exception.Message;
                return false;
            }

            if (config == null)
            {
                error = "Level JSON produced an empty object.";
                return false;
            }
            return config.Validate(out error);
        }

        public static bool TryLoadEvolution(TextAsset source,
            out PVZPlantEvolutionConfig config, out string error)
        {
            config = null;
            if (!ValidateSource(source, out error))
                return false;

            try
            {
                config = JsonUtility.FromJson<PVZPlantEvolutionConfig>(source.text);
            }
            catch (Exception exception)
            {
                error = "Evolution JSON parse failed: " + exception.Message;
                return false;
            }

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
                if (entry.value.routes == null)
                    entry.value.routes = Array.Empty<PVZPlantEvolutionRoute>();
            }

            error = null;
            return true;
        }

        private static bool ValidateSource(TextAsset source, out string error)
        {
            if (source == null)
            {
                error = "Configuration TextAsset is not assigned.";
                return false;
            }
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
