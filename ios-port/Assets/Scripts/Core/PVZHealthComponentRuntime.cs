using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Reconstructed health component for port-side plant entities.
    /// Damage/healing rules are intentionally generic until plant-specific
    /// armor, damage types, and death effects are recovered.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZHealthComponentRuntime : PVZEntityComponentRuntime
    {
        [SerializeField, Min(1f)] private float _maxHealth = 100f;
        [SerializeField, Min(0f)] private float _currentHealth = 100f;

        public float CurrentHealth { get { return _currentHealth; } }
        public float MaxHealth { get { return _maxHealth; } }
        public bool IsAlive { get { return _currentHealth > 0f && Entity != null && !Entity.IsDead; } }

        private void Awake()
        {
            if (Entity == null)
            {
                PVZPlantEntityRuntimeHost host =
                    GetComponent<PVZPlantEntityRuntimeHost>();
                if (host != null)
                    host.AttachComponent(this);
            }
            if (!IsFinite(_maxHealth) || _maxHealth <= 0f)
                _maxHealth = 100f;
            if (!IsFinite(_currentHealth))
                _currentHealth = _maxHealth;
            _currentHealth = Mathf.Clamp(_currentHealth, 0f, _maxHealth);
            PublishHealth();
        }

        public bool Initialize(float maxHealth, float currentHealth)
        {
            if (!IsFinite(maxHealth) || !IsFinite(currentHealth) || maxHealth <= 0f || currentHealth < 0f || Entity == null || Entity.IsRemoved)
                return false;
            _maxHealth = maxHealth;
            _currentHealth = Mathf.Clamp(currentHealth, 0f, maxHealth);
            PublishHealth();
            if (_currentHealth <= 0f)
                Entity.NotifyDeath();
            return true;
        }

        public bool ApplyDamage(float amount)
        {
            PVZPlantEntityRuntimeHost host = Entity;
            if (!IsFinite(amount) || amount <= 0f || host == null || host.IsRemoved || host.IsDead ||
                _currentHealth <= 0f)
                return false;

            _currentHealth = Mathf.Max(0f, _currentHealth - amount);
            PublishHealth();
            if (_currentHealth <= 0f)
                host.NotifyDeath();
            return true;
        }

        public bool Heal(float amount)
        {
            if (!IsFinite(amount) || amount <= 0f || Entity == null || Entity.IsRemoved ||
                Entity.IsDead || _currentHealth <= 0f)
                return false;

            float healed = Mathf.Min(_maxHealth, _currentHealth + amount);
            if (Mathf.Approximately(healed, _currentHealth))
                return false;
            _currentHealth = healed;
            PublishHealth();
            return true;
        }

        public bool SetMaxHealth(float maxHealth, bool preserveHealthRatio)
        {
            if (!IsFinite(maxHealth) || maxHealth <= 0f || Entity == null || Entity.IsRemoved)
                return false;

            float ratio = _maxHealth > 0f ? _currentHealth / _maxHealth : 1f;
            _maxHealth = maxHealth;
            _currentHealth = preserveHealthRatio
                ? Mathf.Clamp(maxHealth * ratio, 0f, maxHealth)
                : Mathf.Clamp(_currentHealth, 0f, maxHealth);
            PublishHealth();
            if (_currentHealth <= 0f && !Entity.IsDead)
                Entity.NotifyDeath();
            return true;
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }

        private void PublishHealth()
        {
            if (Entity != null && !Entity.IsRemoved)
                Entity.SetHealthSnapshot(true, _currentHealth, _maxHealth);
        }

        protected override void OnAttached()
        {
            PublishHealth();
        }

        protected override void OnDetached()
        {
            if (Entity != null && !Entity.IsRemoved)
                Entity.SetHealthSnapshot(false, 0f, 0f);
        }
    }
}
