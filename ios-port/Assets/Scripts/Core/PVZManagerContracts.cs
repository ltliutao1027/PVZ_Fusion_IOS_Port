using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side lifecycle contract. These are reconstruction interfaces,
    /// not recovered original C# signatures.
    /// </summary>
    public enum PVZManagerId
    {
        Grid,
        Input,
        Camera,
        UI,
        Cursor,
        Level,
        Audio
    }

    public abstract class PVZManagerBehaviour : MonoBehaviour
    {
        [SerializeField] private PVZManagerId managerId;

        public PVZManagerId ManagerId { get { return managerId; } }

        /// <summary>
        /// Initialize runtime state and acquire dependencies.
        /// Implementations must fail loudly when required scene references are absent.
        /// </summary>
        public abstract bool Initialize(out string error);

        /// <summary>
        /// Release resources acquired by Initialize. Must be safe after partial initialization.
        /// </summary>
        public abstract void Shutdown();
    }
}
