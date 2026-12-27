using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZMovementComponentRuntimeTests
    {
        private GameObject _root;
        private Rigidbody2D _body;
        private PVZMovementComponentRuntime _movement;

        [SetUp]
        public void SetUp()
        {
            _root = new GameObject("movement-runtime-test");
            _body = _root.AddComponent<Rigidbody2D>();
            _movement = _root.AddComponent<PVZMovementComponentRuntime>();
            _movement.Body = _body;
        }

        [TearDown]
        public void TearDown()
        {
            if (_root != null)
                Object.DestroyImmediate(_root);
        }

        [Test]
        public void TryMove_AddsDeltaDirectlyToRigidbodyPosition()
        {
            _body.position = new Vector2(2f, 3f);

            Assert.IsTrue(_movement.TryMove(new Vector2(1.5f, -2f)));

            Assert.AreEqual(new Vector2(3.5f, 1f), _body.position);
        }

        [Test]
        public void TryMove_WhenCanMoveIsFalse_DoesNotChangePosition()
        {
            _body.position = new Vector2(2f, 3f);
            _movement.CanMove = false;

            Assert.IsFalse(_movement.TryMove(new Vector2(5f, 7f)));

            Assert.AreEqual(new Vector2(2f, 3f), _body.position);
        }

        [Test]
        public void TryMove_WhenBodyIsMissing_ReturnsFalse()
        {
            _movement.Body = null;

            Assert.IsFalse(_movement.TryMove(new Vector2(1f, 1f)));
        }

        [Test]
        public void TryMove_ZeroDeltaSucceedsWithoutChangingPosition()
        {
            _body.position = new Vector2(-4f, 6f);

            Assert.IsTrue(_movement.TryMove(Vector2.zero));

            Assert.AreEqual(new Vector2(-4f, 6f), _body.position);
        }
        
        [Test]
        public void AdvanceFixedStep_IntegratesAccelerationAndPublishesVelocity()
        {
            _movement.Velocity = new Vector2(2f, -1f);
            _movement.Acceleration = new Vector2(3f, 4f);

            Assert.IsTrue(_movement.AdvanceFixedStep(0.5f));

            Assert.AreEqual(new Vector2(3.5f, 1f), _movement.Velocity);
            Assert.AreEqual(new Vector2(3.5f, 1f), _body.velocity);
        }

        [Test]
        public void AdvanceFixedStep_WhenMovementDisabled_StopsBodyWithoutChangingStoredVelocity()
        {
            _movement.Velocity = new Vector2(2f, 3f);
            _movement.Acceleration = new Vector2(5f, 7f);
            _body.velocity = new Vector2(8f, 9f);
            _movement.CanMove = false;

            Assert.IsTrue(_movement.AdvanceFixedStep(1f));

            Assert.AreEqual(new Vector2(2f, 3f), _movement.Velocity);
            Assert.AreEqual(Vector2.zero, _body.velocity);
        }

        [Test]
        public void AdvanceFixedStep_WhenBodyIsMissing_ReturnsFalse()
        {
            _movement.Body = null;

            Assert.IsFalse(_movement.AdvanceFixedStep(0.02f));
        }
    }
}
