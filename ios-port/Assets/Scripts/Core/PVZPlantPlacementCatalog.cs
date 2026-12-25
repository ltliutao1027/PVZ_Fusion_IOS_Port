using System;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side mirror of the recovered NewPVZ.PlaceLayer enum.
    /// Numeric values match the Android IL2CPP enum.
    /// </summary>
    public enum PVZPlaceLayer
    {
        Land = 0,
        Water = 1,
        Pumpkin = 2,
        Pot = 3,
        Fly = 4,
        LilyPad = 5
    }

    /// <summary>
    /// Evidence-backed helpers recovered from NewPVZ.PlantPlacementRules and Grid.
    /// This is not the complete Grid placement decision tree.
    /// </summary>
    public static class PVZPlantPlacementCatalog
    {
        /// <summary>
        /// CobCannon (47) spans two columns; all other observed types span one.
        /// </summary>
        public static int GetColumnSpan(int plantType)
        {
            return plantType == 47 ? 2 : 1;
        }

        public const int NormalPlantLayer = 0;
        public const int PumpkinLayer = 2;
        public const int PotLayer = 3;
        public const int LilyPadLayer = 5;

        /// <summary>
        /// GetSupportPlant queries LilyPad first, then Pot. Return a fresh array
        /// so callers cannot mutate shared catalog state.
        /// </summary>
        public static int[] GetSupportLayerPriority()
        {
            return new[] { LilyPadLayer, PotLayer };
        }

        /// <summary>
        /// Exact switch behavior recovered from PlantPlacementRules.GetPlaceLayer
        /// (RVA 0x3EFB2E4). Notably CoffeeBean (35) is Fly, while Cattail (43)
        /// is Water; do not infer layers from display names.
        /// </summary>
        public static PVZPlaceLayer GetPlaceLayer(int plantType)
        {
            switch (plantType)
            {
                case 16: return PVZPlaceLayer.LilyPad;
                case 19:
                case 24:
                case 43: return PVZPlaceLayer.Water;
                case 30: return PVZPlaceLayer.Pumpkin;
                case 33: return PVZPlaceLayer.Pot;
                case 35: return PVZPlaceLayer.Fly;
                default: return PVZPlaceLayer.Land;
            }
        }

        /// <summary>
        /// Exact native CanPlaceInCell bitmask set for the GridType == 2 branch:
        /// IDs 16, 19, 24, and 39. This is distinct from PlaceLayer mapping.
        /// </summary>
        public static bool IsSpecialGridTypeTwoPlant(int plantType)
        {
            return plantType == 16 || plantType == 19 ||
                   plantType == 24 || plantType == 39;
        }

        /// <summary>
        /// Recovered Grid.CanRepair predicate. The Board feature flag is an
        /// independent prerequisite; callers must pass its current value.
        /// </summary>
        public static bool CanRepair(
            bool wallnutFirstAidEnabled,
            int incomingPlantType,
            int occupantPlantType,
            bool isBeingGrabbed,
            float currentHealth,
            float maxHealth)
        {
            if (!wallnutFirstAidEnabled ||
                isBeingGrabbed ||
                incomingPlantType != occupantPlantType)
                return false;

            if (incomingPlantType != 3 &&
                incomingPlantType != 1020 &&
                incomingPlantType != 30)
                return false;

            if (maxHealth <= 0f)
                return false;

            float repairThreshold = (float)Math.Floor((2f * maxHealth) / 3f);
            return currentHealth < repairThreshold;
        }

        /// <summary>
        /// Exact ID set decoded from PlantPlacementRules.IsMushroom
        /// (RVA 0x3EFAFC8): 8, 9, 10, 12-15, 24, 31, and 42.
        /// </summary>
        public static bool IsMushroom(int plantType)
        {
            switch (plantType)
            {
                case 8:
                case 9:
                case 10:
                case 12:
                case 13:
                case 14:
                case 15:
                case 24:
                case 31:
                case 42:
                    return true;
                default:
                    return false;
            }
        }
    }
}
