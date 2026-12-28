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

        internal void DispatchNotice(int noticeType)
        {
            OnNotice(noticeType);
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
                // Ownership must be cleared even when a component's cleanup hook fails.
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
