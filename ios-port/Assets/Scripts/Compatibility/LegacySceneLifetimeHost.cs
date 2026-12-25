using System;
using UnityEngine;

namespace PVZFusion.IOSPort
{
    /// <summary>
    /// Holds the legacy save callback and guarantees at-most-once invocation
    /// when both application-quit and object-destroy notifications occur.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class LegacySceneLifetimeHost : MonoBehaviour
    {
        private Action _savePlayerData;
        private bool _saveAttempted;

        public void Configure(Action savePlayerData)
        {
            _savePlayerData = savePlayerData;
            _saveAttempted = false;
        }

        private void OnApplicationQuit()
        {
            SaveOnce();
        }

        private void OnDestroy()
        {
            SaveOnce();
        }

        private void SaveOnce()
        {
            if (_saveAttempted)
                return;

            _saveAttempted = true;
            Action callback = _savePlayerData;
            _savePlayerData = null;

            if (callback == null)
                return;

            try
            {
                callback.Invoke();
            }
            catch (Exception exception)
            {
                Debug.LogException(exception, this);
            }
        }
    }
}
