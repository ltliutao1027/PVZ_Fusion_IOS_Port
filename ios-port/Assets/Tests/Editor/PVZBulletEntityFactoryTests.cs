using NUnit.Framework;
using UnityEngine;
using PVZFusion.IOSPort.Core;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZBulletEntityFactoryTests
    {
        private GameObject boardObject;
        private GameObject bulletObject;
        private FakeBackend backend;
        private PVZBulletEntityFactory factory;

        private sealed class FakePool : IPVZBulletEntityPool
        {
            public int Releases;
            public void Release(PVZBulletEntityRuntimeHost bullet) { Releases++; }
        }

        private sealed class FakeBackend : IPVZBulletEntityFactoryBackend
        {
            public int RequestedType = -1;
            public PVZBulletEntityRuntimeHost Bullet;
            public FakePool Pool = new FakePool();
            public bool Succeeds = true;

            public bool TryAcquire(int bulletType, out PVZBulletEntityRuntimeHost bullet,
                out IPVZBulletEntityPool typedPool, out string error)
            {
                RequestedType = bulletType;
                bullet = Succeeds ? Bullet : null;
                typedPool = Succeeds ? Pool : null;
                error = Succeeds ? null : "backend failure";
                return Succeeds;
            }
        }

        [SetUp]
        public void SetUp()
        {
            boardObject = new GameObject("board");
            bulletObject = new GameObject("bullet");
            bulletObject.AddComponent<Rigidbody2D>();
            backend = new FakeBackend();
            backend.Bullet = bulletObject.AddComponent<PVZBulletEntityRuntimeHost>();
            bulletObject.SetActive(false); // Awake caches Rigidbody2D first; acquisition must remain inactive.
            factory = new PVZBulletEntityFactory(backend);
        }

        [TearDown]
        public void TearDown()
        {
            if (bulletObject != null) Object.DestroyImmediate(bulletObject);
            if (boardObject != null) Object.DestroyImmediate(boardObject);
        }

        private PVZBulletEntitySpawnRequest Request()
        {
            return new PVZBulletEntitySpawnRequest
            {
                BulletType = 12,
                Board = boardObject.AddComponent<PVZBoardRuntimeHost>(),
                Row = 2,
                Position = new Vector3(4f, 2f, 0f),
                OwnerTeam = PVZEntityTeam.Player,
                LaunchVector = new Vector2(3f, 1f),
                Acceleration = new Vector2(0.5f, 0f),
                MaxHitCount = 2,
                Damage = 25f,
                ApplyDirectDamage = false
            };
        }

        [Test]
        public void CreateUsesBackendAndAppliesBoardPositionAndMotion()
        {
            PVZBulletEntityRuntimeHost bullet;
            string error;
            Assert.IsFalse(bulletObject.activeSelf, "Fake pool must hand the bullet off inactive.");
            Assert.IsTrue(factory.TryCreate(Request(), out bullet, out error), error);
            Assert.AreSame(backend.Bullet, bullet);
            Assert.AreEqual(12, backend.RequestedType);
            Assert.AreEqual(new Vector3(4f, 2f, 0f), bullet.transform.position);
            Assert.AreSame(boardObject.GetComponent<PVZBoardRuntimeHost>(), bullet.Board);
            Assert.AreEqual(new Vector2(3f, 1f), bullet.LaunchVector);
            Assert.AreEqual(new Vector2(0.5f, 0f), bullet.AccelerationVector);
            Assert.IsTrue(bullet.gameObject.activeSelf,
                "Factory must activate the bullet only after spawn configuration succeeds.");
        }

        [Test]
        public void CreateRejectsInvalidRequestBeforePoolAcquisition()
        {
            PVZBulletEntityRuntimeHost bullet;
            string error;
            PVZBulletEntitySpawnRequest request = Request();
            request.Damage = float.NaN;
            Assert.IsFalse(factory.TryCreate(request, out bullet, out error));
            Assert.IsNull(bullet);
            Assert.AreEqual(-1, backend.RequestedType);
        }

        [Test]
        public void BackendFailureDoesNotReturnAnUninitializedBullet()
        {
            backend.Succeeds = false;
            PVZBulletEntityRuntimeHost bullet;
            string error;
            Assert.IsFalse(factory.TryCreate(Request(), out bullet, out error));
            Assert.IsNull(bullet);
            Assert.AreEqual(0, backend.Pool.Releases);
        }
    }
}
