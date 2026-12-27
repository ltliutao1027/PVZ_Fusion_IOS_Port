using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Values recovered from NewPVZ.ZombieDeathReason. The host remains a
    /// port-side contract; original death effects and FinishDeath timing
    /// have not been reproduced.
    /// </summary>
    public enum PVZZombieDeathReason
    {
        Normal = 0,
        Ash = 1,
        InstantDisappear = 2
    }

    /// <summary>
    /// Port-side data/lifecycle adapter for the recovered ZombieEntity shape.
    /// Field concepts and enum values are grounded in IL2CPP dump declarations.
    /// Native method behavior is deliberately not inferred from signatures.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZZombieEntityRuntimeHost : PVZGameEntityRuntimeHost
    {
        public event Action<PVZZombieEntityRuntimeHost> ZombieStateChanged;

        /// <summary>
        /// Supplies the unresolved native threat helper (RVA 0x497FCE8).
        /// The verified dying/head-loss guards are applied before this delegate.
        /// A missing delegate is conservative and reports no threat.
        /// </summary>
        public Func<PVZZombieEntityRuntimeHost, bool> ThreatPredicate { get; set; }

        public bool IsThreat
        {
            get
            {
                if (IsDead || HasLostHead || ThreatPredicate == null)
                    return false;
                return ThreatPredicate(this);
            }
        }

        public int ZombieTypeId { get; private set; }
        public Collider2D DamageCollider { get; private set; }
        public bool IsAirborne { get; private set; }
        public bool IgnoresGroundMines { get; private set; }
        public float DeathFallbackDelay { get; private set; }
        public bool HasDeathReason { get; private set; }
        public PVZZombieDeathReason DeathReason { get; private set; }
        public bool HasLostArm { get; private set; }
        public bool HasLostHead { get; private set; }

        public bool SetZombieRuntimeState(
            int zombieTypeId,
            Collider2D damageCollider,
            bool isAirborne,
            bool ignoresGroundMines,
            float deathFallbackDelay,
            bool hasLostArm,
            bool hasLostHead)
        {
            if (IsRemoved || zombieTypeId < -1 ||
                float.IsNaN(deathFallbackDelay) ||
                float.IsInfinity(deathFallbackDelay) ||
                deathFallbackDelay < 0.1f)
                return false;

            ZombieTypeId = zombieTypeId;
            DamageCollider = damageCollider;
            IsAirborne = isAirborne;
            IgnoresGroundMines = ignoresGroundMines;
            DeathFallbackDelay = deathFallbackDelay;
            HasLostArm = hasLostArm;
            HasLostHead = hasLostHead;
            PublishZombieStateChanged();
            return true;
        }

        /// <summary>
        /// Records the recovered death-reason value and enters the shared
        /// port-side removal path. This does not emulate native Die/OnDeath/
        /// FinishDeath effects or their scheduling.
        /// </summary>
        public bool NotifyZombieDeath(PVZZombieDeathReason reason)
        {
            if (IsRemoved || IsDead || !IsValidDeathReason(reason))
                return false;

            DeathReason = reason;
            HasDeathReason = true;
            PublishZombieStateChanged();
            return NotifyDeath();
        }

        private void PublishZombieStateChanged()
        {
            Action<PVZZombieEntityRuntimeHost> callback = ZombieStateChanged;
            if (callback != null)
                callback(this);
        }

        private static bool IsValidDeathReason(PVZZombieDeathReason reason)
        {
            return reason == PVZZombieDeathReason.Normal ||
                   reason == PVZZombieDeathReason.Ash ||
                   reason == PVZZombieDeathReason.InstantDisappear;
        }

        protected override void OnDestroy()
        {
            ZombieStateChanged = null;
            ThreatPredicate = null;
            base.OnDestroy();
        }
    }
}