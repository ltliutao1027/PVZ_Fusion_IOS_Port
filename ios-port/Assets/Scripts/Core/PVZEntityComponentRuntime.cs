using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Base class for reconstructed components owned by a port-side GameEntity.
    /// It is intentionally separate from the unavailable original EntityComponent.
    /// </summary>
    public abstract class PVZEntityComponentRuntime : MonoBehaviour
    {
        public PVZGameEntityRuntimeHost Entity { get; private set; }

        private readonly HashSet<int> _noticeSubscriptions = new HashSet<int>();

        internal bool CanAttachTo(PVZGameEntityRuntimeHost entity)
        {
            return entity != null && Entity == null;
        }

        internal void SetOwner(PVZGameEntityRuntimeHost entity)
        {
            Entity = entity;
        }

        internal void InitializeAfterAttach()
        {
            OnAttached();
        }

        internal void TickUpdate(float deltaTime)
        {
            OnUpdate(deltaTime);
        }

        internal void TickFixedUpdate(float deltaTime)
        {
            OnFixedUpdate(deltaTime);
        }

        internal bool HandlesNotice(int noticeType)
        {
            return _noticeSubscriptions.Contains(noticeType);
        }

        internal void DispatchNotice(int noticeType)
        {
            if (HandlesNotice(noticeType))
                OnNotice(noticeType);
        }

        /// <summary>Subscribes this attached component to one recovered raw notice value.</summary>
        protected bool RegisterNotice(int noticeType)
        {
            if (Entity == null) return false;
            return _noticeSubscriptions.Add(noticeType);
        }

        /// <summary>Removes one notice subscription; duplicate removals are harmless.</summary>
        protected bool UnregisterNotice(int noticeType)
        {
            return _noticeSubscriptions.Remove(noticeType);
        }

        internal void DetachFrom(PVZGameEntityRuntimeHost entity)
        {
            if (Entity != entity)
                return;
            try
            {
                OnDetached();
            }
            finally
            {
                // Subscriptions cannot outlive ownership, even when cleanup fails.
                _noticeSubscriptions.Clear();
                Entity = null;
            }
        }

        protected virtual void OnAttached() { }
        protected virtual void OnDetached() { }
        protected virtual void OnUpdate(float deltaTime) { }
        protected virtual void OnFixedUpdate(float deltaTime) { }
        protected virtual void OnNotice(int noticeType) { }

        protected virtual void OnDestroy()
        {
            if (Entity != null)
                Entity.DetachComponent(this);
        }
    }
}
