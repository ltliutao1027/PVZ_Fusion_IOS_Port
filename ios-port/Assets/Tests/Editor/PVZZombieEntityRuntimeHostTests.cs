using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZZombieEntityRuntimeHostTests
    {
        private GameObject _root;
        private PVZZombieEntityRuntimeHost _zombie;

        [SetUp]
        public void SetUp()
        {
            _root = new GameObject("zombie-team-test");
            _zombie = _root.AddComponent<PVZZombieEntityRuntimeHost>();
        }

        [TearDown]
        public void TearDown()
        {
            if (_root != null)
                Object.DestroyImmediate(_root);
        }

        [Test]
        public void Team_UsesRecoveredPlayerAndAiValues()
        {
            Assert.AreEqual(0, (int)PVZEntityTeam.Player);
            Assert.AreEqual(1, (int)PVZEntityTeam.AI);

            Assert.AreEqual(PVZEntityTeam.Player, _zombie.Team);
            _zombie.Team = PVZEntityTeam.AI;
            Assert.AreEqual(PVZEntityTeam.AI, _zombie.Team);
        }
    }
}
