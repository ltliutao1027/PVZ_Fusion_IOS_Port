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
        /// Native Grid.OccupiesCell: an entity occupies a cell only while
        /// present, not dying, and not off-ground.
        /// </summary>
        public static bool OccupiesCell(bool hasPlant, bool isDying, bool isOffGround)
        {
            return hasPlant && !isDying && !isOffGround;
        }

        /// <summary>
        /// Native GetPlantOnLayer predicate: excludes both the ignored and
        /// moving entities, requires cell occupancy, then compares place layer.
        /// </summary>
        public static bool MatchesLayerOccupant(
            int plantType, int targetLayer, bool isIgnored, bool isMoving,
            bool hasPlant, bool isDying, bool isOffGround)
        {
            return !isIgnored && !isMoving &&
                OccupiesCell(hasPlant, isDying, isOffGround) &&
                (int)GetPlaceLayer(plantType) == targetLayer;
        }

        /// <summary>
        /// Native GetNormalPlant predicate accepts Land and Water layers only.
        /// </summary>
        public static bool MatchesNormalPlantOccupant(
            int plantType, bool isIgnored, bool isMoving,
            bool hasPlant, bool isDying, bool isOffGround)
        {
            int layer = (int)GetPlaceLayer(plantType);
            return !isIgnored && !isMoving &&
                OccupiesCell(hasPlant, isDying, isOffGround) && layer < 2;
        }

        /// <summary>
        /// Native GetSupportPlant checks LilyPad layer first, then Pot layer.
        /// </summary>
        public static int GetFirstSupportLayer() { return 5; }
        public static int GetSecondSupportLayer() { return 3; }

        /// <summary>
        /// Native IsMushroom exact ID set: 8, 9, 10, 12-15, 24, 31, 42.
        /// GraveBuster (11) is explicitly excluded.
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
