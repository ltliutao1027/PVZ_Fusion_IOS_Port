using System;

namespace PVZFusion.IOSPort.Data
{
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
