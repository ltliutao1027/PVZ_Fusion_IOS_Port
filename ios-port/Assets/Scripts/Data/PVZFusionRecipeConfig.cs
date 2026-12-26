using System;

namespace PVZFusion.IOSPort.Data
{
    /// <summary>Exact serialized PlantFusionRecipes recipe fields recovered from Unity assets.</summary>
    [Serializable]
    public sealed class PVZFusionRecipeConfig { public PVZFusionRecipe[] recipes; }

    [Serializable]
    public sealed class PVZFusionRecipe
    {
        public int incoming;
        public int existing;
        public int result;
        public int unordered;
    }
}
