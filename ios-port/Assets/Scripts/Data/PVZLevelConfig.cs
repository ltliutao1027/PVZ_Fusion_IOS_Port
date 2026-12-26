using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Data
{
    /// <summary>DTO mapped from observed leveldata JSON keys.</summary>
    [Serializable]
    public sealed class PVZLevelConfig
    {
        public int level;
        public int sceneType;
        public int maxWave;
        public int[] zombiesToAppear;
        public PVZPresetPlant[] prePlant;
        public int[] usePlant;
        public bool convay;
        public float convayTimer;
        public float gloveCD;
        public string tips;
        public int theSun;
        public float zombieHealthMultiplier;
        public float zombieSpeedAdder;
        public float nextWaveInterval;
        public float firstWaveCountdown;
        public int levelType;
        public int levelNumber;

        public int ResolvedLevelNumber { get { return level != 0 ? level : levelNumber; } }

        public bool Validate(out string error)
        {
            if (maxWave < 0) { error = "maxWave cannot be negative."; return false; }
            if (theSun < 0) { error = "theSun cannot be negative."; return false; }
            if (zombiesToAppear == null) { error = "zombiesToAppear is missing."; return false; }
            error = null;
            return true;
        }
    }

    [Serializable]
    public sealed class PVZPresetPlant
    {
        public int thePlantType;
        public int theColumn;
        public int theRow;
    }

    /// <summary>DTO mapped from observed izleveldata JSON keys.</summary>
    [Serializable]
    public sealed class PVZIZLevelConfig
    {
        public PVZIZPlant[] plants;
        public int theSun;
        public int[] zombietTypes;
        public int dropSunPerPlant;
        public int recommendDifficulty;
        public int redlineColumn;
        public int sceneType;
        public string tips;

        public bool Validate(out string error)
        {
            if (plants == null) { error = "IZ plants array is missing."; return false; }
            if (zombietTypes == null) { error = "IZ zombietTypes array is missing."; return false; }
            error = null;
            return true;
        }
    }

    [Serializable]
    public sealed class PVZIZPlant
    {
        public int thePlantColumn;
        public int thePlantRow;
        public int thePlantType;
        public int thePlantHealth;
        public int theLilyType;
        public int thePlantStage;
        public int theAttributeCount;
        public int theLevel;
        public bool imitatless;
        public int towards;
        public int upgradeType;
    }
}
