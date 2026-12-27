using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side adapter for the verified native MovementComponent operations.
    /// Fixed-step velocity integration mirrors the recovered native instructions.
    /// Native grid-cell synchronization delegates to the owning entity's raw boundary policy.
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

        [SerializeField] private Vector2 _velocity;
        [SerializeField] private Vector2 _acceleration;

        public Vector2 Velocity
        {
            get { return _velocity; }
            set { _velocity = value; }
        }

        public Vector2 Acceleration
        {
            get { return _acceleration; }
            set { _acceleration = value; }
        }

        protected override void OnAttached()
        {
            if (_rigidbody == null)
                _rigidbody = GetComponent<Rigidbody2D>();

            if (_rigidbody == null)
                return;

            // Recovered from native MovementComponent.InitComponent:
            // acquire the entity Rigidbody2D, enable it, make it kinematic,
            // and disable gravity.
            _rigidbody.isKinematic = true;
            _rigidbody.gravityScale = 0f;
            _rigidbody.simulated = true;
            _rigidbody.velocity = Vector2.zero;
        }

        protected override void OnFixedUpdate(float deltaTime)
        {
            if (!AdvanceFixedStep(deltaTime) || !_canMove || Entity == null)
                return;

            // Native OnFixedUpdate assigns velocity, then immediately projects
            // the body's current position into GridManager row/column coordinates.
            Entity.TryProcessRawGridPosition(_rigidbody.position);
        }

        /// <summary>
        /// Mirrors MovementComponent.OnFixedUpdate: integrate acceleration into
        /// the stored velocity, then publish it to Rigidbody2D. When movement is
        /// disabled, the native branch publishes a zero velocity.
        /// </summary>
        public bool AdvanceFixedStep(float deltaTime)
        {
            if (_rigidbody == null)
                return false;

            if (!_canMove)
            {
                _rigidbody.velocity = Vector2.zero;
                return true;
            }

            _velocity += _acceleration * deltaTime;
            _rigidbody.velocity = _velocity;
            return true;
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
            if (Entity != null)
                Entity.TryProcessRawGridPosition(_rigidbody.position);
            return true;
        }
    }
}
