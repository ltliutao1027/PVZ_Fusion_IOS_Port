using System;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// The six independent values consumed by the native non-plant health text
    /// path. Armor and shield are not folded into health.
    /// </summary>
    public struct PVZBoardHealthDisplayHealthSnapshot : IEquatable<PVZBoardHealthDisplayHealthSnapshot>
    {
        public readonly float Health;
        public readonly float MaxHealth;
        public readonly float Armor;
        public readonly float MaxArmor;
        public readonly float Shield;
        public readonly float MaxShield;

        public int DisplayHealth { get { return ToNativeDisplayInteger(Health); } }
        public int DisplayMaxHealth { get { return ToNativeDisplayInteger(MaxHealth); } }
        public int DisplayArmor { get { return ToNativeDisplayInteger(Armor); } }
        public int DisplayMaxArmor { get { return ToNativeDisplayInteger(MaxArmor); } }
        public int DisplayShield { get { return ToNativeDisplayInteger(Shield); } }
        public int DisplayMaxShield { get { return ToNativeDisplayInteger(MaxShield); } }

        public PVZBoardHealthDisplayHealthSnapshot(
            float health, float maxHealth,
            float armor, float maxArmor,
            float shield, float maxShield)
        {
            Health = health;
            MaxHealth = maxHealth;
            Armor = armor;
            MaxArmor = maxArmor;
            Shield = shield;
            MaxShield = maxShield;
        }

        /// <summary>
        /// Mirrors ARM64 FCVTPS display conversion: finite values round toward
        /// positive infinity. The recovered native path explicitly maps
        /// infinities to INT_MIN; NaN is also kept out of unsafe CLR casts.
        /// </summary>
        public static int ToNativeDisplayInteger(float value)
        {
            if (float.IsNaN(value) || float.IsInfinity(value))
                return int.MinValue;

            double rounded = Math.Ceiling((double)value);
            if (rounded >= int.MaxValue) return int.MaxValue;
            if (rounded <= int.MinValue) return int.MinValue;
            return (int)rounded;
        }

        /// <summary>
        /// Native Target.UpdateHealthText compares all six converted integers
        /// and skips TMP setters when none of them changed.
        /// </summary>
        public bool HasSameDisplayValues(PVZBoardHealthDisplayHealthSnapshot other)
        {
            return DisplayHealth == other.DisplayHealth &&
                   DisplayMaxHealth == other.DisplayMaxHealth &&
                   DisplayArmor == other.DisplayArmor &&
                   DisplayMaxArmor == other.DisplayMaxArmor &&
                   DisplayShield == other.DisplayShield &&
                   DisplayMaxShield == other.DisplayMaxShield;
        }

        public bool Equals(PVZBoardHealthDisplayHealthSnapshot other)
        {
            return HasSameDisplayValues(other);
        }

        public override bool Equals(object obj)
        {
            return obj is PVZBoardHealthDisplayHealthSnapshot &&
                   Equals((PVZBoardHealthDisplayHealthSnapshot)obj);
        }

        public override int GetHashCode()
        {
            unchecked
            {
                int hash = DisplayHealth;
                hash = (hash * 397) ^ DisplayMaxHealth;
                hash = (hash * 397) ^ DisplayArmor;
                hash = (hash * 397) ^ DisplayMaxArmor;
                hash = (hash * 397) ^ DisplayShield;
                hash = (hash * 397) ^ DisplayMaxShield;
                return hash;
            }
        }
    }
}