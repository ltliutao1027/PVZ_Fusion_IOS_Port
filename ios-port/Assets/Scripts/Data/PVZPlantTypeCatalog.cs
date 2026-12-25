using System;

namespace PVZFusion.IOSPort.Data
{
    /// <summary>
    /// Numeric PlantType values recovered from NewPVZ TypeDefIndex 14315.
    /// Names are source enum identifiers, not localized display labels.
    /// </summary>
    public static class PVZPlantTypeCatalog
    {
        public static bool TryGetName(int id, out string name)
        {
            switch (id)
            {
                case 0: name = "Peashooter"; return true;
                case 1: name = "Sunflower"; return true;
                case 2: name = "CherryBomb"; return true;
                case 3: name = "Wallnut"; return true;
                case 4: name = "PotatoMine"; return true;
                case 5: name = "Chomper"; return true;
                case 1000: name = "PeaSunFlower"; return true;
                case 1001: name = "TwinSunflower"; return true;
                case 1002: name = "CherryShooter"; return true;
                case 1003: name = "PeaNut"; return true;
                case 1004: name = "PeaMine"; return true;
                case 1005: name = "PeaChomper"; return true;
                case 1006: name = "SunBomb"; return true;
                case 1007: name = "SunNut"; return true;
                case 1008: name = "SunMine"; return true;
                case 1009: name = "SunChomper"; return true;
                case 1010: name = "CherryNut"; return true;
                case 1011: name = "CherryMine"; return true;
                case 1012: name = "CherryChomper"; return true;
                case 1013: name = "PotatoNut"; return true;
                case 1014: name = "NutChomper"; return true;
                case 1015: name = "PotatoChomper"; return true;
                case 1016: name = "SuperGatling"; return true;
                case 1017: name = "SuperChomper"; return true;
                case 1018: name = "Repeater"; return true;
                case 1019: name = "GatlingPea"; return true;
                case 1020: name = "Tallnut"; return true;
                case 5000: name = "LoonNut"; return true;
                case 5001: name = "LoonNut_explode"; return true;
                default: name = null; return false;
            }
        }

        public static bool TryGetId(string name, out int id)
        {
            if (string.IsNullOrEmpty(name))
            {
                id = -1;
                return false;
            }

            for (int candidate = 0; candidate <= 5001; candidate++)
            {
                string candidateName;
                if (TryGetName(candidate, out candidateName) &&
                    string.Equals(candidateName, name, StringComparison.OrdinalIgnoreCase))
                {
                    id = candidate;
                    return true;
                }
            }

            id = -1;
            return false;
        }

        public static int KnownTypeCount { get { return 29; } }
    }
}
