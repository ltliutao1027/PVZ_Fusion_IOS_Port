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


        private sealed class FakePool : IPVZBulletEntityPool
        {
            public int Releases;
            public void Release(PVZBulletEntityRuntimeHost bullet) { Releases++; }
        }

        private sealed class FakeBackend : IPVZBulletEntityFactoryBackend
        {
            public PVZBulletEntityRuntimeHost Bullet;
            public FakePool Pool = new FakePool();
            public int RequestedType = -1;
            public bool TryAcquire(int bulletType, out PVZBulletEntityRuntimeHost bullet,
                out IPVZBulletEntityPool typedPool, out string error)
            {
                RequestedType = bulletType;
                bullet = Bullet;
                typedPool = Pool;
                error = null;
                return true;
            }
        }

        private sealed class FakeRequestProvider : IPVZShootRequestProvider,
            IPVZShootLaunchVectorProvider
        {
            public float BaseDamage = 20f;
            public Vector2 ConfigVector = new Vector2(0.5f, 1f);
            public bool HasLaunchVector = true;
            public bool TryGetLaunchVector(PVZShootComponentRuntime component, bool secondary,
                out Vector2 configVector)
            {
                configVector = ConfigVector;
                return HasLaunchVector;
            }
            public bool TryBuildRequest(PVZShootComponentRuntime component, bool secondary,
                out PVZBulletEntitySpawnRequest request, out string error)
            {
                request = new PVZBulletEntitySpawnRequest
                {
                    BulletType = 999,
                    Row = 99,
                    Position = new Vector3(99f, 99f, 0f),
                    OwnerTeam = PVZEntityTeam.AI,
                    LaunchVector = new Vector2(2f, 0f),
                    MaxHitCount = 1,
                    Damage = BaseDamage
                };
                error = null;
                return true;
            }
        }

        [Test]
        public void PrimaryNoticeOverridesProviderOwnershipAndUsesRecoveredShootDamage()
        {
            PVZPlantEntityRuntimeHost entity = entityObject.GetComponent<PVZPlantEntityRuntimeHost>();
            GameObject boardObject = new GameObject("owning-board");
            GameObject muzzleObject = new GameObject("muzzle");
            GameObject bulletObject = new GameObject("pooled-bullet");
            try
            {
                PVZBoardRuntimeHost board = boardObject.AddComponent<PVZBoardRuntimeHost>();
                entity.Board = board;
                Assert.IsTrue(entity.SetGridPosition(3, 2));
                entity.Team = PVZEntityTeam.Player;
                muzzleObject.transform.position = new Vector3(5f, 2f, 0f);
                bulletObject.AddComponent<Rigidbody2D>();
                FakeBackend backend = new FakeBackend();
                backend.Bullet = bulletObject.AddComponent<PVZBulletEntityRuntimeHost>();
                FakeRequestProvider provider = new FakeRequestProvider();
                shoot.ConfigureRuntime(muzzleObject.transform, null, provider,
                    new PVZBulletEntityFactory(backend));
                Assert.IsTrue(shoot.ConfigureRecoveredData(7, 42f, 1f, 1f, 0f,
                    3f, false, 9, 0.5f));

                entity.DispatchNotice(PVZShootNotice.AnimShoot);

                Assert.AreSame(board, backend.Bullet.Board);
                Assert.AreEqual(2, backend.Bullet.Row);
                Assert.AreEqual(PVZEntityTeam.Player, backend.Bullet.OwnerTeam);
                Assert.AreEqual(new Vector3(5f, 2f, 0f), backend.Bullet.transform.position);
                Assert.AreEqual(7, backend.RequestedType);
                Assert.AreEqual(42f, backend.Bullet.Damage);
                Assert.AreEqual(new Vector2(1.5f, 3f), backend.Bullet.LaunchVector);
            }
            finally
            {
                Object.DestroyImmediate(bulletObject);
                Object.DestroyImmediate(muzzleObject);
                Object.DestroyImmediate(boardObject);
            }
        }

        [Test]
        public void SecondaryNoticeUsesSecondaryTypeAndAppliesDamageMultiplierOnce()
        {
            PVZPlantEntityRuntimeHost entity = entityObject.GetComponent<PVZPlantEntityRuntimeHost>();
            GameObject boardObject = new GameObject("owning-board");
            GameObject muzzleObject = new GameObject("muzzle");
            GameObject bulletObject = new GameObject("pooled-bullet");
            try
            {
                entity.Board = boardObject.AddComponent<PVZBoardRuntimeHost>();
                Assert.IsTrue(entity.SetGridPosition(1, 4));
                muzzleObject.transform.position = new Vector3(8f, 4f, 0f);
                bulletObject.AddComponent<Rigidbody2D>();
                FakeBackend backend = new FakeBackend();
                backend.Bullet = bulletObject.AddComponent<PVZBulletEntityRuntimeHost>();
                shoot.ConfigureRuntime(muzzleObject.transform, null, new FakeRequestProvider(),
                    new PVZBulletEntityFactory(backend));
                Assert.IsTrue(shoot.ConfigureRecoveredData(7, 42f, 1f, 1f, 0f,
                    3f, false, 9, 0.5f));

                entity.DispatchNotice(PVZShootNotice.AnimShoot2);

                Assert.AreEqual(9, backend.RequestedType);
                Assert.AreEqual(10f, backend.Bullet.Damage);
                Assert.AreSame(entity.Board, backend.Bullet.Board);
                Assert.AreEqual(4, backend.Bullet.Row);
                Assert.AreEqual(new Vector2(1.5f, 3f), backend.Bullet.LaunchVector);
            }
            finally
            {
                Object.DestroyImmediate(bulletObject);
                Object.DestroyImmediate(muzzleObject);
                Object.DestroyImmediate(boardObject);
            }
        }


        [Test]
        public void MissingLaunchVectorDoesNotAcquireOrSpawnBullet()
        {
            PVZPlantEntityRuntimeHost entity = entityObject.GetComponent<PVZPlantEntityRuntimeHost>();
            GameObject boardObject = new GameObject("owning-board");
            GameObject muzzleObject = new GameObject("muzzle");
            GameObject bulletObject = new GameObject("pooled-bullet");
            try
            {
                entity.Board = boardObject.AddComponent<PVZBoardRuntimeHost>();
                Assert.IsTrue(entity.SetGridPosition(0, 1));
                muzzleObject.transform.position = Vector3.zero;
                bulletObject.AddComponent<Rigidbody2D>();
                FakeBackend backend = new FakeBackend();
                backend.Bullet = bulletObject.AddComponent<PVZBulletEntityRuntimeHost>();
                FakeRequestProvider provider = new FakeRequestProvider();
                provider.HasLaunchVector = false;
                shoot.ConfigureRuntime(muzzleObject.transform, null, provider,
                    new PVZBulletEntityFactory(backend));
                Assert.IsTrue(shoot.ConfigureRecoveredData(7, 42f, 1f, 1f, 0f,
                    3f, false, 9, 0.5f));

                entity.DispatchNotice(PVZShootNotice.AnimShoot);

                Assert.AreEqual(-1, backend.RequestedType);
                Assert.IsNull(backend.Bullet.Board);
            }
            finally
            {
                Object.DestroyImmediate(bulletObject);
                Object.DestroyImmediate(muzzleObject);
                Object.DestroyImmediate(boardObject);
            }
        }

        [Test]
        public void NonFiniteLaunchVectorDoesNotAcquireOrSpawnBullet()
        {
            PVZPlantEntityRuntimeHost entity = entityObject.GetComponent<PVZPlantEntityRuntimeHost>();
            GameObject boardObject = new GameObject("owning-board");
            GameObject muzzleObject = new GameObject("muzzle");
            GameObject bulletObject = new GameObject("pooled-bullet");
            try
            {
                entity.Board = boardObject.AddComponent<PVZBoardRuntimeHost>();
                Assert.IsTrue(entity.SetGridPosition(0, 1));
                muzzleObject.transform.position = Vector3.zero;
                bulletObject.AddComponent<Rigidbody2D>();
                FakeBackend backend = new FakeBackend();
                backend.Bullet = bulletObject.AddComponent<PVZBulletEntityRuntimeHost>();
                FakeRequestProvider provider = new FakeRequestProvider();
                provider.ConfigVector = new Vector2(float.NaN, 1f);
                shoot.ConfigureRuntime(muzzleObject.transform, null, provider,
                    new PVZBulletEntityFactory(backend));
                Assert.IsTrue(shoot.ConfigureRecoveredData(7, 42f, 1f, 1f, 0f,
                    3f, false, 9, 0.5f));

                entity.DispatchNotice(PVZShootNotice.AnimShoot2);

                Assert.AreEqual(-1, backend.RequestedType);
                Assert.IsNull(backend.Bullet.Board);
            }
            finally
            {
                Object.DestroyImmediate(bulletObject);
                Object.DestroyImmediate(muzzleObject);
                Object.DestroyImmediate(boardObject);
            }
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
