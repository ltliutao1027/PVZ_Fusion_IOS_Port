using NUnit.Framework;
using UnityEngine;
using PVZFusion.IOSPort.Core;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZBulletEntityRuntimeHostTests
    {
        private GameObject boardObject;
        private GameObject bulletObject;
        private GameObject targetObject;
        private TestPool pool;
        private TestDamageHandler damage;

        private sealed class TestPool : IPVZBulletEntityPool
        {
            public int ReleaseCount;
            public void Release(PVZBulletEntityRuntimeHost bullet) { ReleaseCount++; }
        }

        private sealed class TestDamageHandler : IPVZBulletDamageHandler
        {
            public int RegularCount;
            public int DirectCount;
            public void ApplyRegularDamage(PVZBulletEntityRuntimeHost bullet, PVZGameEntityRuntimeHost target)
            {
                RegularCount++;
                Assert.AreEqual(1, bullet.HitCount, "Native hit bookkeeping precedes damage dispatch.");
            }
            public void ApplyDirectDamage(PVZBulletEntityRuntimeHost bullet, PVZGameEntityRuntimeHost target)
            {
                DirectCount++;
            }
        }

        [SetUp]
        public void SetUp()
        {
            boardObject = new GameObject("board");
            bulletObject = new GameObject("bullet");
            bulletObject.AddComponent<Rigidbody2D>();
            bulletObject.AddComponent<PVZBulletEntityRuntimeHost>();
            targetObject = new GameObject("target");
            targetObject.AddComponent<PVZGameEntityRuntimeHost>();
            pool = new TestPool();
            damage = new TestDamageHandler();
        }

        [TearDown]
        public void TearDown()
        {
            if (bulletObject != null) Object.DestroyImmediate(bulletObject);
            if (targetObject != null) Object.DestroyImmediate(targetObject);
            if (boardObject != null) Object.DestroyImmediate(boardObject);
        }

        private PVZBulletEntityRuntimeHost CreateBullet(int maxHits = 2, bool direct = false)
        {
            var board = boardObject.GetComponent<PVZBoardRuntimeHost>();
            if (board == null) board = boardObject.AddComponent<PVZBoardRuntimeHost>();
            var bullet = bulletObject.GetComponent<PVZBulletEntityRuntimeHost>();
            Assert.IsTrue(bullet.Initialize(board, pool, damage, PVZEntityTeam.Player,
                2, maxHits, 20f, direct));
            return bullet;
        }

        private PVZGameEntityRuntimeHost CreateTarget()
        {
            var target = targetObject.GetComponent<PVZGameEntityRuntimeHost>();
            target.Team = PVZEntityTeam.AI;
            target.SetGridPosition(3, 2);
            target.Board = boardObject.GetComponent<PVZBoardRuntimeHost>();
            return target;
        }

        [Test]
        public void InitializeRegistersBulletAndResetHitsClearsDeduplication()
        {
            var bullet = CreateBullet();
            var board = boardObject.GetComponent<PVZBoardRuntimeHost>();
            Assert.AreEqual(1, board.BulletEntities.Count);
            Assert.AreEqual(0, bullet.HitCount);
            Assert.AreEqual(0, bullet.HitTargetCount);

            bullet.ResetHits();
            Assert.AreEqual(0, bullet.HitTargetCount);
        }

        [Test]
        public void LaunchAndAccelerationRetainTwoDimensionalVectors()
        {
            var bullet = CreateBullet();
            Assert.IsTrue(bullet.Launch(new Vector2(3f, 4f)));
            Assert.AreEqual(new Vector2(3f, 4f), bullet.LaunchVector);
            Assert.IsTrue(bullet.SetAcceleration(new Vector2(-1f, 2f)));
            Assert.AreEqual(new Vector2(-1f, 2f), bullet.AccelerationVector);
        }

        [Test]
        public void TryHitRejectsWrongBoardTeamRowAndDuplicateTargets()
        {
            var bullet = CreateBullet();
            var target = CreateTarget();
            GameObject foreignBoardObject = new GameObject("foreign-board");
            try
            {
                target.Board = foreignBoardObject.AddComponent<PVZBoardRuntimeHost>();
                Assert.IsFalse(bullet.TryHit(target), "A target on another Board must be rejected.");
                target.Board = boardObject.GetComponent<PVZBoardRuntimeHost>();
                Assert.IsTrue(bullet.TryHit(target));
            Assert.IsFalse(bullet.TryHit(target));
            Assert.AreEqual(1, bullet.HitCount);
            Assert.AreEqual(1, damage.RegularCount);

            target.Team = PVZEntityTeam.Player;
            Assert.IsFalse(bullet.TryHit(target));
            target.Team = PVZEntityTeam.AI;
            target.SetGridPosition(3, 1);
            Assert.IsFalse(bullet.TryHit(target));
            }
            finally
            {
                Object.DestroyImmediate(foreignBoardObject);
            }
        }

        [Test]
        public void HitLimitUnregistersAndReleasesTypedPoolExactlyOnce()
        {
            var bullet = CreateBullet(maxHits: 1, direct: true);
            var target = CreateTarget();

            Assert.IsTrue(bullet.TryHit(target));
            Assert.IsTrue(bullet.IsDying);
            Assert.IsNull(bullet.Board);
            Assert.AreEqual(0, boardObject.GetComponent<PVZBoardRuntimeHost>().BulletEntities.Count);
            Assert.AreEqual(1, pool.ReleaseCount);
            Assert.AreEqual(1, damage.RegularCount);
            Assert.AreEqual(1, damage.DirectCount);
            Assert.IsFalse(bullet.Die());
            Assert.AreEqual(1, pool.ReleaseCount);
        }

        [Test]
        public void InitializeRejectsMissingTypedPoolAndInvalidDamage()
        {
            var bullet = bulletObject.GetComponent<PVZBulletEntityRuntimeHost>();
            var board = boardObject.AddComponent<PVZBoardRuntimeHost>();
            Assert.IsFalse(bullet.Initialize(board, null, damage, PVZEntityTeam.Player, 2, 1, 1f, false));
            Assert.IsFalse(bullet.Initialize(board, pool, damage, PVZEntityTeam.Player, 2, 1,
                float.NaN, false));
            Assert.AreEqual(0, board.BulletEntities.Count);
        }
    }
}
