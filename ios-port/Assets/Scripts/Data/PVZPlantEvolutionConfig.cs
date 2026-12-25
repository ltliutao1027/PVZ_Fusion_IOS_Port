using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Data
{
    /// <summary>
    /// Mirrors the observed PlantEvolutionData -> plants -> value -> routes shape.
    /// Plant and stage identifiers are retained as strings/integers without enum guesses.
    /// </summary>
    [Serializable]
    public sealed class PVZPlantEvolutionConfig
    {
        public PVZPlantEvolutionEntry[] plants;
    }

    [Serializable]
    public sealed class PVZPlantEvolutionEntry
    {
        public string key;
        public PVZPlantEvolutionValue value;
    }

    [Serializable]
    public sealed class PVZPlantEvolutionValue
    {
        public int basePlant;
        public PVZPlantEvolutionRoute[] routes;
    }

    [Serializable]
    public sealed class PVZPlantEvolutionRoute
    {
        public string routeName;
        public int[] stageCost;
        public PVZPlantEvolutionStage[] stages;
    }

    [Serializable]
    public sealed class PVZPlantEvolutionStage
    {
        public int plantType;
        public int plant;
        public int cost;
        public int sunCost;
    }
}
