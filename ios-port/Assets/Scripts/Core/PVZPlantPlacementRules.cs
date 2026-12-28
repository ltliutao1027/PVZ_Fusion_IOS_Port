namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Exact scalar rules recovered from NewPVZ.PlantPlacementRules.
    /// Plant type values are the native NewPVZ.PlantType integer values.
    /// Grid occupancy, terrain and fusion resolution are handled separately.
    /// </summary>
    public static class PVZPlantPlacementRules
    {
        public enum PlaceLayer
        {
            Land = 0,
            Water = 1,
            Pumpkin = 2,
            Pot = 3,
            Fly = 4,
            LilyPad = 5
        }

        /// <summary>
        /// Native GetColumnSpan: only CobCannon (47) spans two columns.
        /// All other native plant type values return one.
        /// </summary>
        public static int GetColumnSpan(int plantType)
        {
            return plantType == 47 ? 2 : 1;
        }

        /// <summary>
        /// Native GetPlaceLayer lookup recovered from its ARM64 decision tree.
        /// Unknown and ordinary plant types default to Land.
        /// </summary>
        public static PlaceLayer GetPlaceLayer(int plantType)
        {
            switch (plantType)
            {
                case 16: // LilyPad
                    return PlaceLayer.LilyPad;
                case 19: // TangleKelp
                case 24: // SeaShroom
                case 43: // Cattail
                    return PlaceLayer.Water;
                case 30: // Pumpkin
                    return PlaceLayer.Pumpkin;
                case 33: // FlowerPot
                    return PlaceLayer.Pot;
                case 35: // CoffeeBean
                    return PlaceLayer.Fly;
                default:
                    return PlaceLayer.Land;
            }
        }

        /// <summary>
        /// Native IsMushroom: 8-15, plus 24, 31 and 42.
        /// </summary>
        public static bool IsMushroom(int plantType)
        {
            if (plantType >= 8 && plantType <= 15)
                return true;

            return plantType == 24 || plantType == 31 || plantType == 42;
        }
    }
}
