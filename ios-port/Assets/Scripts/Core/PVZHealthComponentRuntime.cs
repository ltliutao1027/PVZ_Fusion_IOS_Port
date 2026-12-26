using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    public enum PVZShieldDamageMode
    {
        Block = 0,
        Bypass = 1,
        HitBoth = 2
    }

    [DisallowMultipleComponent]
    public sealed class PVZHealthComponentRuntime : PVZEntityComponentRuntime
    {
        private float _maxHealth = 100f;
        [SerializeField, Min(0f)] private float _currentHealth = 100f;
        [SerializeField] private bool _unbreakable;

        public float CurrentHealth { get { return _currentHealth; } }
        public float MaxHealth { get { return _maxHealth; } }
        public float TotalHealth
        {
            get
            {
                return _currentHealth +
                    (FirstArmor != null ? FirstArmor.Health : 0f) +
                    (SecondArmor != null ? SecondArmor.Health : 0f);
            }
        }
        public PVZFirstArmorComponentRuntime FirstArmor { get; private set; }
        public PVZSecondArmorComponentRuntime SecondArmor { get; private set; }
        public bool FirstArmorActive { get { return FirstArmor != null && FirstArmor.Health > 0f; } }
        public bool SecondArmorActive { get { return SecondArmor != null && SecondArmor.Health > 0f; } }
        public bool IsUnbreakable { get { return _unbreakable; } set { _unbreakable = value; } }
        public bool IsAlive { get { return _currentHealth > 0f && Entity != null && !Entity.IsDead; } }

        public event Action<float> Damaged;
        public event Action Changed;

        private void Awake()
        {
            if (Entity == null)
            {
                PVZGameEntityRuntimeHost host = GetComponent<PVZGameEntityRuntimeHost>();
                if (host != null) host.AttachComponent(this);
            }
            if (!IsFinite(_currentHealth)) _currentHealth = 100f;
            _currentHealth = Mathf.Max(0f, _currentHealth);
            // Native HealthComponent.InitComponent initializes MaxHealth from
            // the serialized currentHealth value before resolving armor.
            _maxHealth = _currentHealth;
            RefreshArmor();
            PublishHealth();
        }

        public bool Initialize(float maxHealth, float currentHealth)
        {
            if (!IsFinite(maxHealth) || !IsFinite(currentHealth) ||
                maxHealth <= 0f || currentHealth < 0f ||
                Entity == null || Entity.IsRemoved) return false;
            _maxHealth = maxHealth;
            SetHealth(currentHealth);
            return true;
        }

        public bool RefreshArmor()
        {
            if (Entity == null || Entity.IsRemoved) return false;
            FirstArmor = Entity.GetEntityComponent<PVZFirstArmorComponentRuntime>();
            SecondArmor = Entity.GetEntityComponent<PVZSecondArmorComponentRuntime>();
            return true;
        }

        public bool TakeDamage(
            float amount,
            PVZZombieDeathReason deathReason = PVZZombieDeathReason.Normal,
            PVZShieldDamageMode shieldDamage = PVZShieldDamageMode.Block,
            bool overFlow = true)
        {
            PVZGameEntityRuntimeHost host = Entity;
            if (!IsFinite(amount) || amount <= 0f || host == null ||
                host.IsRemoved || host.IsDead || _currentHealth <= 0f ||
                _unbreakable || !IsValidShieldMode(shieldDamage))
                return false;

            float remaining = amount;
            if (shieldDamage != PVZShieldDamageMode.Bypass && SecondArmor != null)
            {
                float secondRemaining = SecondArmor.AbsorbDamage(remaining, overFlow);
                if (shieldDamage == PVZShieldDamageMode.Block)
                    remaining = secondRemaining;
            }

            if (FirstArmor != null)
                remaining = FirstArmor.AbsorbDamage(remaining, overFlow);

            float previousHealth = _currentHealth;
            if (remaining > 0f)
                SetHealth(Mathf.Max(0f, _currentHealth - remaining));

            float lostHealth = previousHealth - _currentHealth;
            if (_currentHealth <= 0f)
            {
                PVZZombieEntityRuntimeHost zombie = host as PVZZombieEntityRuntimeHost;
                if (zombie != null)
                    zombie.NotifyZombieDeath(deathReason);
                else
                    host.NotifyDeath();
            }

            // Native TakeDamage publishes Damaged after its entity notice/death path.
            if (lostHealth > 0f)
            {
                Action<float> damaged = Damaged;
                if (damaged != null) damaged(lostHealth);
            }
            return lostHealth > 0f || remaining <= 0f ||
                   (FirstArmor != null && FirstArmor.Health <= 0f) ||
                   (SecondArmor != null && SecondArmor.Health <= 0f);
        }

        public bool ApplyDamage(float amount)
        {
            return TakeDamage(amount, PVZZombieDeathReason.Normal,
                PVZShieldDamageMode.Block, true);
        }

        /// <summary>
        /// Reproduces the recovered native Recover(float) health arithmetic.
        /// Positive values reduce health by ten percent of MaxHealth per unit.
        /// Native visual/notice side effects are still handled separately.
        /// </summary>
        public bool RecoverNative(float value)
        {
            if (!IsFinite(value) || Entity == null || Entity.IsRemoved ||
                Entity.IsDead || _currentHealth <= 0f)
                return false;
            float nextHealth = _currentHealth + _maxHealth * -0.1f * value;
            nextHealth = Mathf.Max(0f, nextHealth);
            if (Mathf.Approximately(nextHealth, _currentHealth)) return false;
            SetHealth(nextHealth);
            return true;
        }

        // Compatibility helper for port-side UI/gameplay. Native Recover(float)
        // has additional percentage, notice and visual behavior not fully ported.
        public bool Heal(float amount)
        {
            if (!IsFinite(amount) || amount <= 0f || Entity == null ||
                Entity.IsRemoved || Entity.IsDead || _currentHealth <= 0f)
                return false;
            float healed = Mathf.Min(_maxHealth, _currentHealth + amount);
            if (Mathf.Approximately(healed, _currentHealth)) return false;
            SetHealth(healed);
            return true;
        }

        public bool SetMaxHealth(float maxHealth, bool preserveHealthRatio)
        {
            if (!IsFinite(maxHealth) || maxHealth <= 0f ||
                Entity == null || Entity.IsRemoved) return false;
            float ratio = _maxHealth > 0f ? _currentHealth / _maxHealth : 1f;
            _maxHealth = maxHealth;
            SetHealth(preserveHealthRatio
                ? Mathf.Max(0f, maxHealth * ratio)
                : Mathf.Min(_currentHealth, maxHealth));
            return true;
        }

        private void SetHealth(float value)
        {
            float next = Mathf.Max(0f, value);
            if (Mathf.Approximately(next, _currentHealth)) return;
            _currentHealth = next;
            PublishHealth();
            Action changed = Changed;
            if (changed != null) changed();
        }

        private void PublishHealth()
        {
            if (Entity != null && !Entity.IsRemoved)
                Entity.SetHealthSnapshot(true, _currentHealth, _maxHealth);
        }

        private static bool IsValidShieldMode(PVZShieldDamageMode mode)
        {
            return mode == PVZShieldDamageMode.Block ||
                   mode == PVZShieldDamageMode.Bypass ||
                   mode == PVZShieldDamageMode.HitBoth;
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }

        protected override void OnAttached()
        {
            RefreshArmor();
            PublishHealth();
        }

        protected override void OnDetached()
        {
            FirstArmor = null;
            SecondArmor = null;
        }

        protected override void OnDestroy()
        {
            Damaged = null;
            Changed = null;
            base.OnDestroy();
        }
    }
}