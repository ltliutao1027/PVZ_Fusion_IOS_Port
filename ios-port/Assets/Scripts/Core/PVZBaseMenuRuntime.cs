using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Runtime base for menu instances owned by PVZBoardMenuRuntime.
    /// </summary>
    public abstract class PVZBaseMenuRuntime : MonoBehaviour
    {
        public virtual void OnMenuPushed() { }
        public virtual void OnMenuPopped() { }
    }
}
