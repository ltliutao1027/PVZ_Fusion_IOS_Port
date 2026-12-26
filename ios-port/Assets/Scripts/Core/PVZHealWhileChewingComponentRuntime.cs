using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side reconstruction of HealWhileChewingComponent's whole-second
    /// accumulator. Despite the native component name, its recovered call path
    /// feeds positive values into RecoverNative, which decreases health.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZHealWhileChewingComponentRuntime : PVZEntityComponentRuntime
    {
        [SerializeField, Min(0f)] private float _healthPerSecond;
        private int _processedSeconds;

        private void Awake()
        {
            if (Entity == null)
            {
                PVZGameEntityRuntimeHost host = GetComponent<PVZGameEntityRuntimeHost>();
                if (host != null) host.AttachComponent(this);
            }
            if (!IsFinite(_healthPerSecond) || _healthPerSecond < 0f)
                _healthPerSecond = 0f;
        }

        public float HealthPerSecond
        {
            get { return _healthPerSecond; }
            set { _healthPerSecond = IsFinite(value) ? Mathf.Max(0f, value) : 0f; }
        }

        public int ProcessedSeconds { get { return _processedSeconds; } }

        /// <summary>
        /// elapsedSeconds is the accumulated elapsed time, not this frame's delta.
        /// Only newly completed whole seconds are processed.
        /// </summary>
        public bool ProcessElapsed(float elapsedSeconds)
        {
            if (!IsFinite(elapsedSeconds) || elapsedSeconds < 0f ||
                Entity == null || Entity.IsRemoved || Entity.IsDead)
                return false;

            int wholeSeconds = Mathf.FloorToInt(elapsedSeconds);
            if (wholeSeconds <= _processedSeconds)
                return false;

            PVZHealthComponentRuntime health =
                Entity.GetEntityComponent<PVZHealthComponentRuntime>();
            if (health == null)
                return false;

            int newlyProcessedSeconds = wholeSeconds - _processedSeconds;
            _processedSeconds = wholeSeconds;
            float recoverValue = _healthPerSecond * newlyProcessedSeconds;
            if (!IsFinite(recoverValue) || recoverValue <= 0f)
                return false;

            return health.RecoverNative(recoverValue);
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }
    }
}
