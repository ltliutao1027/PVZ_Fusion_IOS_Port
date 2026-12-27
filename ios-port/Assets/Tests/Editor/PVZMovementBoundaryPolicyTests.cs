using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZMovementBoundaryPolicyTests
    {
        private GameObject _boardObject, _entityObject;
        private PVZBoardRuntimeHost _board;
        private PVZGameEntityRuntimeHost _entity;
        private Rigidbody2D _body;
        private PVZMovementComponentRuntime _movement;

        [SetUp]
        public void SetUp()
        {
            _boardObject = new GameObject("boundary-board");
            _entityObject = new GameObject("boundary-entity");
            _entityObject.SetActive(false);
            _board = _boardObject.AddComponent<PVZBoardRuntimeHost>();
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            _board.SetColumnBoundary(4);
            _entity = _entityObject.AddComponent<PVZGameEntityRuntimeHost>();
            _entity.Board = _board;
            _entity.GridLayout = new PVZGridSpatialLayout(Vector3.zero, Vector3.right, Vector3.down, 5, 5, 1f, 1f);
            _body = _entityObject.AddComponent<Rigidbody2D>();
            _movement = _entityObject.AddComponent<PVZMovementComponentRuntime>();
            _movement.Body = _body;
            Assert.IsTrue(_entity.AttachComponent(_movement));
            _entityObject.SetActive(true);
        }

        [TearDown]
        public void TearDown()
        {
            if (_entityObject != null) Object.DestroyImmediate(_entityObject);
            if (_boardObject != null) Object.DestroyImmediate(_boardObject);
        }

        [Test]
        public void RawProjection_UpdatesColumnAndPredicateControlledRow()
        {
            _entity.SetGridPosition(1, 2);
            _entity.RowUpdatePredicate = delegate { return false; };
            _body.position = new Vector2(3.2f, -4.2f);
            Assert.IsTrue(_entity.TryProcessRawGridPosition(_body.position));
            Assert.AreEqual(3, _entity.TheColumn);
            Assert.AreEqual(2, _entity.TheRow);
        }

        [Test]
        public void RawProjection_UpdatesRowWhenPredicateAllows()
        {
            _entity.RowUpdatePredicate = delegate { return true; };
            _body.position = new Vector2(2.2f, -3.2f);
            Assert.IsTrue(_entity.TryProcessRawGridPosition(_body.position));
            Assert.AreEqual(2, _entity.TheColumn);
            Assert.AreEqual(3, _entity.TheRow);
        }

        [Test]
        public void RightBoundary_IsInclusiveAndRemovesOnlyAboveBoundary()
        {
            _body.position = new Vector2(4.2f, -1.2f);
            Assert.IsTrue(_entity.TryProcessRawGridPosition(_body.position));
            Assert.IsFalse(_entity.IsRemoved);
            _body.position = new Vector2(5.2f, -1.2f);
            Assert.IsTrue(_entity.TryProcessRawGridPosition(_body.position));
            Assert.IsTrue(_entity.IsRemoved);
        }

        [Test]
        public void NegativeColumn_RemovesNonZombieEntity()
        {
            _body.position = new Vector2(-0.2f, -1.2f);
            Assert.IsTrue(_entity.TryProcessRawGridPosition(_body.position));
            Assert.IsTrue(_entity.IsRemoved);
        }

        [Test]
        public void NullBoard_RequiresExplicitFallbackBoundary()
        {
            _entity.Board = null;
            _body.position = new Vector2(5.2f, -1.2f);
            Assert.IsTrue(_entity.TryProcessRawGridPosition(_body.position));
            Assert.IsFalse(_entity.IsRemoved);
            _entity.SetNullBoardRightBoundaryFallback(4);
            Assert.IsTrue(_entity.TryProcessRawGridPosition(_body.position));
            Assert.IsTrue(_entity.IsRemoved);
        }

        [Test]
        public void NegativeColumnThreatAiZombie_TransitionsBoardToDefeat()
        {
            GameObject zombieObject = new GameObject("boundary-zombie");
            try
            {
                PVZZombieEntityRuntimeHost zombie =
                    zombieObject.AddComponent<PVZZombieEntityRuntimeHost>();
                zombie.Board = _board;
                zombie.GridLayout = _entity.GridLayout;
                zombie.Team = PVZEntityTeam.AI;
                zombie.ThreatPredicate = delegate { return true; };
                zombieObject.AddComponent<Rigidbody2D>().position = new Vector2(-0.2f, -1.2f);

                Assert.IsTrue(zombie.TryProcessRawGridPosition(
                    zombieObject.GetComponent<Rigidbody2D>().position));
                Assert.AreEqual(PVZBoardStatus.Defeat, _board.Status);
                Assert.IsFalse(zombie.IsRemoved);
            }
            finally
            {
                Object.DestroyImmediate(zombieObject);
            }
        }
    }
}
