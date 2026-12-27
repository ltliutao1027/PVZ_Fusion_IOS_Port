using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side movement adapter for the verified native MovementComponent.Move
    /// operation. Velocity/acceleration ticking is intentionally not implemented
    /// until its native FixedUpdate semantics are fully recovered.
    /// </summary>
    public sealed class PVZMovementComponentRuntime : PVZEntityComponentRuntime
    {
        [SerializeField] private Rigidbody2D _rigidbody;
        [SerializeField] private bool _canMove = true;

        public Rigidbody2D Body
        {
            get { return _rigidbody; }
            set { _rigidbody = value; }
        }

        public bool CanMove
        {
            get { return _canMove; }
            set { _canMove = value; }
        }

        /// <summary>
        /// Mirrors the verified native Move(Vector2) gate and position update:
        /// reject when movement is disabled or the Rigidbody2D is unavailable,
        /// otherwise add the supplied delta to Rigidbody2D.position directly.
        /// </summary>
        public bool TryMove(Vector2 delta)
        {
            if (!_canMove || _rigidbody == null)
                return false;

            _rigidbody.position = _rigidbody.position + delta;
            return true;
        }
    }
}
