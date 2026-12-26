using System;
using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side reconstruction of the shared GameEntity ownership boundary.
    /// Board/row/column/dying/component concepts are grounded in the IL2CPP
    /// field layout; this class does not claim native runtime parity.
    /// </summary>
    [DisallowMultipleComponent]
    public class PVZGameEntityRuntimeHost : MonoBehaviour
    {
        public event Action<PVZGameEntityRuntimeHost> EntityRemoved;
        public event Action<PVZGameEntityRuntimeHost> EntityDied;
        public event Action<PVZGameEntityRuntimeHost> EntityStateChanged;

        public int TheColumn { get; private set; }
        public int TheRow { get; private set; }
        public bool IsDead { get; protected set; }
        public bool IsRemoved { get; private set; }
        public int ComponentCount { get { return _components.Count; } }
        public bool HasHealthComponent { get; private set; }
        public float CurrentHealth { get; private set; }
        public float MaxHealth { get; private set; }

        private readonly List<PVZEntityComponentRuntime> _components =
            new List<PVZEntityComponentRuntime>();

        protected virtual void Awake()
        {
            PVZEntityComponentRuntime[] attached =
                GetComponents<PVZEntityComponentRuntime>();
            for (int i = 0; i < attached.Length; i++)
                AttachComponent(attached[i]);
        }

        public bool SetGridPosition(int column, int row)
        {
            if (IsRemoved || column < 0 || row < 0)
                return false;
            TheColumn = column;
            TheRow = row;
            PublishEntityStateChanged();
            return true;
        }

        public bool AttachComponent(PVZEntityComponentRuntime component)
        {
            if (IsRemoved || component == null || _components.Contains(component))
                return false;
            if (!component.AttachTo(this))
                return false;
            _components.Add(component);
            // Component attachment callbacks run before ownership-list insertion.
            // Re-resolve armor references after the new component is registered.
            if (component is PVZArmorComponentRuntime)
            {
                PVZHealthComponentRuntime health =
                    GetEntityComponent<PVZHealthComponentRuntime>();
                if (health != null) health.RefreshArmor();
            }
            if (component is PVZHealthComponentRuntime)
            {
                PVZDamageSpriteComponentRuntime[] damageSprites =
                    GetComponents<PVZDamageSpriteComponentRuntime>();
                for (int i = 0; i < damageSprites.Length; i++)
                {
                    if (damageSprites[i] != null)
                    {
                        damageSprites[i].RefreshHealthBinding();
                        damageSprites[i].RefreshFromEntityHealth();
                    }
                }
            }
            return true;
        }

        public bool DetachComponent(PVZEntityComponentRuntime component)
        {
            if (component == null || !_components.Remove(component))
                return false;
            bool wasArmor = component is PVZArmorComponentRuntime;
            component.DetachFrom(this);
            if (wasArmor)
            {
                PVZHealthComponentRuntime health =
                    GetEntityComponent<PVZHealthComponentRuntime>();
                if (health != null) health.RefreshArmor();
            }
            return true;
        }

        public T GetEntityComponent<T>() where T : PVZEntityComponentRuntime
        {
            for (int i = 0; i < _components.Count; i++)
            {
                T match = _components[i] as T;
                if (match != null)
                    return match;
            }
            return null;
        }

        public virtual bool SetHealthSnapshot(bool hasHealthComponent, float currentHealth, float maxHealth)
        {
            if (IsRemoved || !IsFinite(currentHealth) || !IsFinite(maxHealth) ||
                currentHealth < 0f || maxHealth < 0f ||
                (hasHealthComponent && (maxHealth <= 0f || currentHealth > maxHealth)))
                return false;
            HasHealthComponent = hasHealthComponent;
            CurrentHealth = currentHealth;
            MaxHealth = maxHealth;
            PublishEntityStateChanged();
            return true;
        }

        public virtual bool NotifyDeath()
        {
            if (IsRemoved || IsDead)
                return false;
            IsDead = true;
            NotifyRemoved();
            DispatchEntityDied();
            return true;
        }

        public virtual bool NotifyRemoved()
        {
            if (!MarkRemoved())
                return false;
            DispatchEntityRemoved();
            return true;
        }

        protected bool MarkRemoved()
        {
            if (IsRemoved)
                return false;
            IsRemoved = true;
            for (int i = _components.Count - 1; i >= 0; i--)
            {
                PVZEntityComponentRuntime component = _components[i];
                _components.RemoveAt(i);
                bool wasArmor = component is PVZArmorComponentRuntime;
                if (component != null)
                    component.DetachFrom(this);
                if (wasArmor)
                {
                    PVZHealthComponentRuntime health =
                        GetEntityComponent<PVZHealthComponentRuntime>();
                    if (health != null) health.RefreshArmor();
                }
            }
            return true;
        }

        protected void DispatchEntityRemoved()
        {
            Action<PVZGameEntityRuntimeHost> callback = EntityRemoved;
            EntityRemoved = null;
            EntityStateChanged = null;
            if (callback != null)
                callback(this);
        }

        protected void DispatchEntityDied()
        {
            Action<PVZGameEntityRuntimeHost> callback = EntityDied;
            EntityDied = null;
            if (callback != null)
                callback(this);
        }

        protected void PublishEntityStateChanged()
        {
            Action<PVZGameEntityRuntimeHost> callback = EntityStateChanged;
            if (callback != null)
                callback(this);
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }

        protected virtual void OnDestroy()
        {
            NotifyRemoved();
        }
    }
}
