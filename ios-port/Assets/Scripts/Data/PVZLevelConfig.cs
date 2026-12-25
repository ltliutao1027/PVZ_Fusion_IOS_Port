using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Data
{
    /// <summary>
    /// DTO for fields observed in exported leveldata/izleveldata JSON.
    /// IDs remain integers; no undocumented enum mapping is applied.
    /// </summary>
    [Serializable]
    public sealed class PVZLevelConfig
    {
        public int level;
        public int levelNumber;
        public int levelType;
        public int sceneType;
        public int maxWave;
        public int theSun;
        public int[] zombiesToAppear;
        public int[] zombietTypes;
        public int[] usePlant;
        public PVZPresetPlant[] prePlant;
        public PVZPresetPlant[] plants;
        public float zombieHealthMultiplier;
        public float zombieSpeedAdder;

        public int ResolvedLevelNumber
        {
            get { return level != 0 ? level : levelNumber; }
        }

        public int[] ResolvedZombieTypeIds
        {
            get { return zombiesToAppear != null ? zombiesToAppear :
                (zombietTypes ?? Array.Empty<int>()); }
        }

        public PVZPresetPlant[] ResolvedPresetPlants
        {
            get { return prePlant != null ? prePlant :
                (plants ?? Array.Empty<PVZPresetPlant>()); }
        }

        public bool Validate(out string error)
        {
            if (maxWave < 0)
            {
                error = "maxWave cannot be negative.";
                return false;
            }
            if (theSun < 0)
            {
                error = "theSun cannot be negative.";
                return false;
            }
            if (ResolvedZombieTypeIds == null)
            {
                error = "Zombie type list is missing.";
                return false;
            }
            error = null;
            return true;
        }
    }

    [Serializable]
    public sealed class PVZPresetPlant
    {
        public int thePlantType;
        public int plantType;
        public int row;
        public int column;
        public int x;
        public int y;

        public int ResolvedPlantTypeId
        {
            get { return thePlantType != 0 ? thePlantType : plantType; }
        }
    }
}
