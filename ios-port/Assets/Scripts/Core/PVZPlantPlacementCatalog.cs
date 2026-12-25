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
    /// Small, evidence-backed subset of NewPVZ.PlantPlacementRules and Grid.CanRepair.
    /// This does not replace the full Grid placement/fusion algorithm.
    /// </summary>
    public static class PVZPlantPlacementCatalog
    {
        /// <summary>
        /// Recovered GetColumnSpan behavior: CobCannon (47) spans two columns;
        /// all other observed enum values span one.
        /// </summary>
        public static int GetColumnSpan(int plantType)
        {
            return plantType == 47 ? 2 : 1;
        }

        /// <summary>
        /// Recovered GetPlaceLayer mapping. Unlisted plant types use Land.
        /// </summary>
        public static PVZPlaceLayer GetPlaceLayer(int plantType)
        {
            switch (plantType)
            {
                case 16: return PVZPlaceLayer.LilyPad;
                case 19:
                case 24: return PVZPlaceLayer.Water;
                case 30: return PVZPlaceLayer.Pumpkin;
                case 33: return PVZPlaceLayer.Pot;
                case 43: return PVZPlaceLayer.Fly;
                default: return PVZPlaceLayer.Land;
            }
        }

        /// <summary>
        /// Recovered Grid.CanRepair predicate. The caller must already have
        /// resolved a non-null occupant and any surrounding placement conditions.
        /// </summary>
        public static bool CanRepair(
            int incomingPlantType,
            int occupantPlantType,
            bool isBeingGrabbed,
            float currentHealth,
            float maxHealth)
        {
            if (isBeingGrabbed || incomingPlantType != occupantPlantType)
                return false;

            if (incomingPlantType != 3 &&
                incomingPlantType != 1020 &&
                incomingPlantType != 30)
                return false;

            float repairThreshold = (float)Math.Floor((2f * maxHealth) / 3f);
            return currentHealth < repairThreshold;
        }
    }
}
