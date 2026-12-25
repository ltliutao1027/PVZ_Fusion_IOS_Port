using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Runs explicitly assigned manager adapters in Inspector order.
    /// No original manager initialization order is assumed here.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZManagerBootstrap : MonoBehaviour
    {
        [SerializeField] private List<PVZManagerBehaviour> managers =
            new List<PVZManagerBehaviour>();

        private readonly List<PVZManagerBehaviour> initialized =
            new List<PVZManagerBehaviour>();

        private bool started;
        private bool shuttingDown;

        private void Awake()
        {
            if (!ValidateConfiguration())
            {
                enabled = false;
                return;
            }

            for (int i = 0; i < managers.Count; i++)
            {
                PVZManagerBehaviour manager = managers[i];
                string error;
                bool success;

                try
                {
                    success = manager.Initialize(out error);
                }
                catch (System.Exception exception)
                {
                    error = exception.ToString();
                    success = false;
                }

                if (!success)
                {
                    Debug.LogError("[PVZ iOS] Manager initialization failed (" +
                        manager.ManagerId + "): " + error, manager);
                    ShutdownInitialized();
                    enabled = false;
                    return;
                }

                initialized.Add(manager);
                Debug.Log("[PVZ iOS] Initialized manager: " + manager.ManagerId, manager);
            }

            started = true;
        }

        private bool ValidateConfiguration()
        {
            HashSet<PVZManagerId> ids = new HashSet<PVZManagerId>();
            for (int i = 0; i < managers.Count; i++)
            {
                PVZManagerBehaviour manager = managers[i];
                if (manager == null)
                {
                    Debug.LogError("[PVZ iOS] Manager list contains a missing reference.", this);
                    return false;
                }

                if (!ids.Add(manager.ManagerId))
                {
                    Debug.LogError("[PVZ iOS] Duplicate manager ID: " +
                        manager.ManagerId, manager);
                    return false;
                }
            }

            return true;
        }

        private void OnDestroy()
        {
            if (started || initialized.Count > 0)
                ShutdownInitialized();
        }

        private void ShutdownInitialized()
        {
            if (shuttingDown)
                return;

            shuttingDown = true;
            for (int i = initialized.Count - 1; i >= 0; i--)
            {
                PVZManagerBehaviour manager = initialized[i];
                if (manager == null)
                    continue;

                try
                {
                    manager.Shutdown();
                }
                catch (System.Exception exception)
                {
                    Debug.LogException(exception, manager);
                }
            }

            initialized.Clear();
            started = false;
            shuttingDown = false;
        }
    }
}
