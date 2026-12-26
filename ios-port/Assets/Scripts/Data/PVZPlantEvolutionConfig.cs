using System;

namespace PVZFusion.IOSPort.Data
{
    /// <summary>DTO mapped from Assets/Resources/PlantEvolutionData.bytes.</summary>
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
        public string basePlant;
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
        public string plantType;
        public int attackDamage;
        public float attackInterval;
        public int maxHealth;
        public float attackSpeedAdder;
    }
}
