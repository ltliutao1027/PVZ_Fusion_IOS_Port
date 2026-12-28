using NUnit.Framework;
using UnityEngine;
using PVZFusion.IOSPort.Core;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZShootComponentRuntimeTests
    {
        private GameObject entityObject;
        private PVZShootComponentRuntime shoot;

        [SetUp]
        public void SetUp()
        {
            entityObject = new GameObject("shooter");
            entityObject.AddComponent<PVZPlantEntityRuntimeHost>();
            shoot = entityObject.AddComponent<PVZShootComponentRuntime>();
            Assert.IsTrue(entityObject.GetComponent<PVZPlantEntityRuntimeHost>().AttachComponent(shoot));
        }

        [TearDown]
        public void TearDown()
        {
            if (entityObject != null) Object.DestroyImmediate(entityObject);
        }

        [Test]
        public void AttachRegistersOnlyTheTwoAnimationNotices()
        {
            PVZPlantEntityRuntimeHost entity = entityObject.GetComponent<PVZPlantEntityRuntimeHost>();
            Assert.AreEqual(1, entity.ComponentCount);
            Assert.IsTrue(shoot.Entity == entity);
            entity.DispatchNotice(PVZShootNotice.ReadyToShoot);
            entity.DispatchNotice(PVZShootNotice.AnimShoot);
            entity.DispatchNotice(PVZShootNotice.AnimShoot2);
        }

        [Test]
        public void RecoveredConfigurationRejectsInvalidValuesAndPreservesSecondaryPath()
        {
            Assert.IsFalse(shoot.ConfigureRecoveredData(1, float.NaN, 1f, 1f, 0f,
                1f, false, 2, 1f));
            Assert.IsTrue(shoot.ConfigureRecoveredData(7, 40f, 1.25f, 2f, 0.5f,
                3f, false, 9, 0.75f));
            Assert.AreEqual(7, shoot.BulletType);
            Assert.AreEqual(9, shoot.BulletType2);
            Assert.AreEqual(0.75f, shoot.DamageMultiplier);
            Assert.AreEqual(3f, shoot.BulletSpeed);
        }

        [Test]
        public void ManualCooldownDoesNotCallCooldownDriver()
        {
            FakeCooldown cooldown = new FakeCooldown();
            shoot.ConfigureRuntime(null, cooldown, null, null);
            Assert.IsTrue(shoot.ConfigureRecoveredData(1, 1f, 1f, 1f, 0f,
                1f, true, 2, 1f));
            shoot.Entity.DispatchUpdate(0.25f);
            Assert.AreEqual(0, cooldown.Calls);
        }

        private sealed class FakeCooldown : IPVZShootCooldownDriver
        {
            public int Calls;
            public bool TryAdvance(PVZShootComponentRuntime component, float deltaTime,
                out bool readyToShoot)
            {
                Calls++;
                readyToShoot = false;
                return true;
            }
        }
    }
}
