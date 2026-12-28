using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port adapter for the recovered AnimComponent root-motion and shoot-notice
    /// behavior. The native squared-distance threshold is not present in the
    /// available dump, so it must be supplied from verified runtime data.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZAnimComponentRuntime : PVZEntityComponentRuntime
    {
        private const int StartShootNoticeType = 3;
        private const string ShootTriggerName = "shoot";

        [SerializeField] private Animator _animator;
        [SerializeField] private Vector2 _accumulatedRootMotionDelta;
        [SerializeField] private float _rootMotionSquaredThreshold;
        [SerializeField] private bool _hasRootMotionThreshold;

        public Animator BoundAnimator { get { return _animator; } }
        public Vector2 AccumulatedRootMotionDelta
        {
            get { return _accumulatedRootMotionDelta; }
        }
        public bool HasRootMotionThreshold { get { return _hasRootMotionThreshold; } }

        public bool ConfigureRootMotionSquaredThreshold(float threshold)
        {
            if (float.IsNaN(threshold) || float.IsInfinity(threshold) || threshold < 0f)
                return false;
            _rootMotionSquaredThreshold = threshold;
            _hasRootMotionThreshold = true;
            return true;
        }

        protected override void OnAttached()
        {
            if (_animator == null)
                _animator = GetComponentInChildren<Animator>(true);
        }

        /// <summary>
        /// Entry point for the native OnAnimMove(Vector2) callback.
        /// </summary>
        public bool AccumulateRootMotionDelta(Vector2 delta)
        {
            if (float.IsNaN(delta.x) || float.IsInfinity(delta.x) ||
                float.IsNaN(delta.y) || float.IsInfinity(delta.y) ||
                Entity == null || Entity.IsRemoved)
                return false;
            _accumulatedRootMotionDelta += delta;
            return true;
        }

        /// <summary>
        /// Dispatches a recovered GameEntity notice. Native NoticeType value 3
        /// is StartShoot and drives Animator.SetTrigger("shoot").
        /// </summary>
        public bool HandleNotice(int noticeType)
        {
            if (noticeType != StartShootNoticeType || _animator == null)
                return false;
            _animator.SetTrigger(ShootTriggerName);
            return true;
        }

        protected override void OnFixedUpdate(float deltaTime)
        {
            if (!_hasRootMotionThreshold ||
                _accumulatedRootMotionDelta.sqrMagnitude < _rootMotionSquaredThreshold ||
                Entity == null)
                return;

            PVZMovementComponentRuntime movement =
                Entity.GetEntityComponent<PVZMovementComponentRuntime>();
            if (movement == null)
                return;

            // Native AnimComponent delegates the accumulated delta to
            // MovementComponent.Move, then clears the accumulator.
            movement.TryMove(_accumulatedRootMotionDelta);
            _accumulatedRootMotionDelta = Vector2.zero;
        }
    }
}
