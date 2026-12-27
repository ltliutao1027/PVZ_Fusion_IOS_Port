using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZBoardRuntimeHostTests
    {
        private GameObject _boardObject;
        private GameObject _zombieObject;
        private PVZBoardRuntimeHost _board;
        private PVZZombieEntityRuntimeHost _zombie;

        [SetUp]
        public void SetUp()
        {
            _boardObject = new GameObject("board-loss-policy-test");
            _zombieObject = new GameObject("board-loss-zombie-test");
            _board = _boardObject.AddComponent<PVZBoardRuntimeHost>();
            _zombie = _zombieObject.AddComponent<PVZZombieEntityRuntimeHost>();
            _zombie.Team = PVZEntityTeam.AI;
            _zombie.ThreatPredicate = delegate { return true; };
        }

        [TearDown]
        public void TearDown()
        {
            if (_boardObject != null) Object.DestroyImmediate(_boardObject);
            if (_zombieObject != null) Object.DestroyImmediate(_zombieObject);
        }

        [Test]
        public void InGame_ThreatAiZombie_TransitionsToDefeat()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            int callbacks = 0;
            _board.DefeatTransitionRequested += delegate { callbacks++; };

            Assert.IsTrue(_board.TryLoseFromZombie(_zombie));

            Assert.AreEqual(PVZBoardStatus.Defeat, _board.Status);
            Assert.AreEqual(1, callbacks);
        }

        [Test]
        public void ExitingBoard_RejectsLoss()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, true);

            Assert.IsFalse(_board.TryLoseFromZombie(_zombie));
            Assert.AreEqual(PVZBoardStatus.InGame, _board.Status);
        }

        [Test]
        public void PlayerZombie_RejectsLoss()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            _zombie.Team = PVZEntityTeam.Player;

            Assert.IsFalse(_board.TryLoseFromZombie(_zombie));
            Assert.AreEqual(PVZBoardStatus.InGame, _board.Status);
        }

        [Test]
        public void NonThreatZombie_RejectsLoss()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            _zombie.ThreatPredicate = delegate { return false; };

            Assert.IsFalse(_board.TryLoseFromZombie(_zombie));
            Assert.AreEqual(PVZBoardStatus.InGame, _board.Status);
        }

        [Test]
        public void LostHeadZombie_DoesNotInvokeUnresolvedThreatPredicate()
        {
            _board.SetRuntimeState(PVZBoardStatus.InGame, false);
            bool predicateCalled = false;
            _zombie.ThreatPredicate = delegate
            {
                predicateCalled = true;
                return true;
            };
            Assert.IsTrue(_zombie.SetZombieRuntimeState(
                0, null, false, false, 0.1f, false, true));

            Assert.IsFalse(_board.TryLoseFromZombie(_zombie));
            Assert.IsFalse(predicateCalled);
        }

        [Test]
        public void AlreadyDefeatedBoard_ReturnsTrueWithoutTransitionCallback()
        {
            _board.SetRuntimeState(PVZBoardStatus.Defeat, false);
            int callbacks = 0;
            _board.DefeatTransitionRequested += delegate { callbacks++; };

            Assert.IsTrue(_board.TryLoseFromZombie(_zombie));
            Assert.AreEqual(0, callbacks);
        }

        [Test]
        public void OtherBoardStatuses_DoNotTransitionToDefeat()
        {
            _board.SetRuntimeState(PVZBoardStatus.Pause, false);

            Assert.IsFalse(_board.TryLoseFromZombie(_zombie));
            Assert.AreEqual(PVZBoardStatus.Pause, _board.Status);
        }
    }
}
