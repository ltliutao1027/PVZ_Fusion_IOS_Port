using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side armor health adapter. Numeric depletion and overflow follow
    /// recovered ArmorComponent.AbsorbDamage control flow; renderer/audio
    /// effects and concrete OnBroken side effects remain separate work.
    /// </summary>
    [DisallowMultipleComponent]
    public abstract class PVZArmorComponentRuntime : PVZEntityComponentRuntime
    {
        [SerializeField, Min(1f)] private float _maxHealth = 100f;
        [SerializeField, Min(0f)] private float _health = 100f;
        private bool _brokenDispatched;

        public float MaxHealth { get { return _maxHealth; } }
        public float Health { get { return _health; } }
        public event Action Changed;
        public event Action Broken;

        protected virtual void Awake()
        {
            if (Entity == null)
            {
                PVZGameEntityRuntimeHost host = GetComponent<PVZGameEntityRuntimeHost>();
                if (host != null) host.AttachComponent(this);
            }
            if (!IsFinite(_maxHealth) || _maxHealth <= 0f) _maxHealth = 100f;
            if (!IsFinite(_health)) _health = _maxHealth;
            _health = Mathf.Max(0f, _health);
        }

        public bool Initialize(float maxHealth, float health)
        {
            if (!IsFinite(maxHealth) || !IsFinite(health) ||
                maxHealth <= 0f || health < 0f ||
                Entity == null || Entity.IsRemoved) return false;
            _maxHealth = maxHealth;
            SetHealth(health);
            return true;
        }

        public float AbsorbDamage(float damage, bool overFlow = true)
        {
            if (!IsFinite(damage) || damage <= 0f || _health <= 0f)
                return damage;

            float absorbed = Mathf.Min(_health, damage);
            SetHealth(_health - absorbed);
            if (_health <= 0f && !_brokenDispatched)
            {
                _brokenDispatched = true;
                OnBroken();
                Action broken = Broken;
                if (broken != null) broken();
            }
            return overFlow ? Mathf.Max(0f, damage - absorbed) : 0f;
        }

        protected virtual void OnBroken() { }

        private void SetHealth(float value)
        {
            float next = Mathf.Max(0f, value);
            if (Mathf.Approximately(next, _health)) return;
            _health = next;
            Action changed = Changed;
            if (changed != null) changed();
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }

        protected override void OnDestroy()
        {
            Changed = null;
            Broken = null;
            base.OnDestroy();
        }
    }
}