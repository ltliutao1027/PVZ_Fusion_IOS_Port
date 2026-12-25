using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Base class for reconstructed components owned by a port-side GameEntity.
    /// It is intentionally separate from the unavailable original EntityComponent.
    /// </summary>
    public abstract class PVZEntityComponentRuntime : MonoBehaviour
    {
        public PVZPlantEntityRuntimeHost Entity { get; private set; }

        internal bool AttachTo(PVZPlantEntityRuntimeHost entity)
        {
            if (entity == null || Entity != null)
                return false;
            Entity = entity;
            OnAttached();
            return true;
        }

        internal void DetachFrom(PVZPlantEntityRuntimeHost entity)
        {
            if (Entity != entity)
                return;
            OnDetached();
            Entity = null;
        }

        protected virtual void OnAttached() { }
        protected virtual void OnDetached() { }

        protected virtual void OnDestroy()
        {
            if (Entity != null)
                Entity.DetachComponent(this);
        }
    }
}
