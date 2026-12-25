using System;
using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side lifecycle/event host for a reconstructed plant entity.
    /// This deliberately does not claim to be the original NewPVZ.PlantEntity.
    /// It reproduces only the observed event contracts and state snapshot inputs.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZPlantEntityRuntimeHost : MonoBehaviour
    {
        public event Action<Vector3> Moved;
        public event Action<PVZPlantEntityRuntimeHost> Removed;
        public event Action<PVZPlantEntityRuntimeHost> StateChanged;
        public event Action<PVZPlantEntityRuntimeHost> Died;

        public bool IsDead { get; private set; }
        public bool IsAsleep { get; private set; }
        public bool IsWakingUp { get; private set; }
        public bool IsBeingGrabbed { get; private set; }
        public bool IsOffGround { get; private set; }
        public bool NativeState80 { get; private set; }
        public bool NativeState81 { get; private set; }
        public bool NativeState82 { get; private set; }
        public bool HasHealthComponent { get; private set; }
        public float CurrentHealth { get; private set; }
        public float MaxHealth { get; private set; }
        public bool IsRemoved { get { return _removed; } }
        public int ComponentCount { get { return _components.Count; } }

        private readonly List<PVZEntityComponentRuntime> _components =
            new List<PVZEntityComponentRuntime>();
        private bool _removed;
        private bool _deathNotified;

        private void Awake()
        {
            PVZEntityComponentRuntime[] attached =
                GetComponents<PVZEntityComponentRuntime>();
            for (int i = 0; i < attached.Length; i++)
                AttachComponent(attached[i]);
        }

        public bool AttachComponent(PVZEntityComponentRuntime component)
        {
            if (_removed || component == null || _components.Contains(component))
                return false;
            if (!component.AttachTo(this))
                return false;
            _components.Add(component);
            return true;
        }

        public bool DetachComponent(PVZEntityComponentRuntime component)
        {
            if (component == null || !_components.Remove(component))
                return false;
            component.DetachFrom(this);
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

        public bool SetHealthSnapshot(bool hasHealthComponent, float currentHealth, float maxHealth)
        {
            if (_removed || !IsFinite(currentHealth) || !IsFinite(maxHealth) ||
                currentHealth < 0f || maxHealth < 0f ||
                (hasHealthComponent && (maxHealth <= 0f || currentHealth > maxHealth)))
                return false;
            HasHealthComponent = hasHealthComponent;
            CurrentHealth = currentHealth;
            MaxHealth = maxHealth;
            PublishStateChanged();
            return true;
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }

        private void PublishStateChanged()
        {
            Action<PVZPlantEntityRuntimeHost> callback = StateChanged;
            if (callback != null)
                callback(this);
        }

        /// <summary>
        /// Called by the reconstructed movement controller after Transform
        /// has been updated. The argument retains the observed offset signature.
        /// </summary>
        public void NotifyMoved(Vector3 movementOffset)
        {
            if (_removed)
                return;
            Action<Vector3> callback = Moved;
            if (callback != null)
                callback(movementOffset);
        }

        /// <summary>
        /// Updates state copied from the reconstructed entity/components.
        /// NativeState80..82 remain neutral until their semantics are proven.
        /// </summary>
        public bool SetRuntimeState(
            bool isAsleep,
            bool isWakingUp,
            bool isBeingGrabbed,
            bool isOffGround,
            bool nativeState80,
            bool nativeState81,
            bool nativeState82,
            bool hasHealthComponent,
            float currentHealth,
            float maxHealth)
        {
            if (_removed || !IsFinite(currentHealth) || !IsFinite(maxHealth) ||
                currentHealth < 0f || maxHealth < 0f ||
                (hasHealthComponent && (maxHealth <= 0f || currentHealth > maxHealth)))
                return false;

            IsAsleep = isAsleep;
            IsWakingUp = isWakingUp;
            IsBeingGrabbed = isBeingGrabbed;
            IsOffGround = isOffGround;
            NativeState80 = nativeState80;
            NativeState81 = nativeState81;
            NativeState82 = nativeState82;
            HasHealthComponent = hasHealthComponent;
            CurrentHealth = currentHealth;
            MaxHealth = maxHealth;

            PublishStateChanged();
            return true;
        }

        /// <summary>
        /// Mirrors the recovered high-level order: mark death, dispatch the
        /// at-most-once Removed event, then emit the PlantDied notification.
        /// Board/Grid removal is performed by the subscribed bridge.
        /// </summary>
        public bool NotifyDeath()
        {
            if (_removed || _deathNotified)
                return false;

            _deathNotified = true;
            IsDead = true;
            DispatchRemoved();

            Action<PVZPlantEntityRuntimeHost> died = Died;
            Died = null;
            if (died != null)
                died(this);
            return true;
        }

        /// <summary>
        /// Mirrors NotifyRemoved's at-most-once delegate clearing. OnDestroy
        /// also enters this path, but cannot dispatch a second Removed event.
        /// </summary>
        public bool NotifyRemoved()
        {
            if (_removed)
                return false;
            DispatchRemoved();
            return true;
        }

        private void DispatchRemoved()
        {
            if (_removed)
                return;

            _removed = true;
            for (int i = _components.Count - 1; i >= 0; i--)
            {
                PVZEntityComponentRuntime component = _components[i];
                _components.RemoveAt(i);
                if (component != null)
                    component.DetachFrom(this);
            }
            Action<PVZPlantEntityRuntimeHost> callback = Removed;
            Removed = null;
            Moved = null;
            StateChanged = null;
            if (callback != null)
                callback(this);
        }

        private void OnDestroy()
        {
            NotifyRemoved();
        }
    }
}
