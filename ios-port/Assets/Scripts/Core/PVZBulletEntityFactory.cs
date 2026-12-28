using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Adapter to the recovered EntityManager.CreateBullet(Board, BulletType,
    /// row, position) and the NewPVZ typed BulletEntity pool. Implementations
    /// must acquire from the BulletEntity pool, never the legacy Bullet pool.
    /// </summary>
    public interface IPVZBulletEntityFactoryBackend
    {
        bool TryAcquire(int bulletType, out PVZBulletEntityRuntimeHost bullet,
            out IPVZBulletEntityPool typedPool, out string error);
    }

    /// <summary>
    /// Explicit, data-driven request for one projectile. The native factory
    /// creates by BulletType/Board/row/position; launch and combat configuration
    /// are applied afterward through the recovered BulletEntity lifecycle.
    /// </summary>
    public sealed class PVZBulletEntitySpawnRequest
    {
        public int BulletType { get; set; }
        public PVZBoardRuntimeHost Board { get; set; }
        public int Row { get; set; }
        public Vector3 Position { get; set; }
        public PVZEntityTeam OwnerTeam { get; set; }
        public Vector2 LaunchVector { get; set; }
        public Vector2 Acceleration { get; set; }
        public int MaxHitCount { get; set; }
        public float Damage { get; set; }
        public bool ApplyDirectDamage { get; set; }
        public IPVZBulletDamageHandler DamageHandler { get; set; }
        public IPVZBulletHitEffect[] HitEffects { get; set; }
    }

    /// <summary>
    /// Orchestrates the port-side CreateBullet contract without guessing
    /// prefab paths, BulletType names, or pool internals. A verified backend
    /// supplies the pooled object and its matching typed-pool release handle.
    /// </summary>
    public sealed class PVZBulletEntityFactory
    {
        private readonly IPVZBulletEntityFactoryBackend backend;

        public PVZBulletEntityFactory(IPVZBulletEntityFactoryBackend factoryBackend)
        {
            if (factoryBackend == null) throw new ArgumentNullException("factoryBackend");
            backend = factoryBackend;
        }

        public bool TryCreate(PVZBulletEntitySpawnRequest request,
            out PVZBulletEntityRuntimeHost bullet, out string error)
        {
            bullet = null;
            if (request == null || request.Board == null || request.BulletType < 0 ||
                request.Row < 0 || request.MaxHitCount < 0 ||
                !IsFinite(request.Position.x) || !IsFinite(request.Position.y) ||
                !IsFinite(request.Position.z) ||
                !IsFinite(request.LaunchVector.x) || !IsFinite(request.LaunchVector.y) ||
                !IsFinite(request.Acceleration.x) || !IsFinite(request.Acceleration.y) ||
                !IsFinite(request.Damage) || request.Damage < 0f)
            {
                error = "Bullet spawn request contains missing or invalid configuration.";
                return false;
            }

            PVZBulletEntityRuntimeHost acquired;
            IPVZBulletEntityPool typedPool;
            if (!backend.TryAcquire(request.BulletType, out acquired, out typedPool, out error))
                return false;
            if (acquired == null || typedPool == null)
            {
                error = "Bullet factory backend returned no pooled BulletEntity or typed pool.";
                return false;
            }

            acquired.transform.position = request.Position;
            if (!acquired.Initialize(request.Board, typedPool, request.DamageHandler,
                request.OwnerTeam, request.Row, request.MaxHitCount, request.Damage,
                request.ApplyDirectDamage, request.HitEffects))
            {
                // An uninitialized object is not eligible for Die/OnDeath; return
                // it directly through the exact typed-pool handle supplied at acquire.
                acquired.ReleaseAfterFailedInitialization(typedPool);
                error = "Acquired BulletEntity rejected its initialization configuration.";
                return false;
            }

            if (!acquired.Launch(request.LaunchVector) ||
                !acquired.SetAcceleration(request.Acceleration))
            {
                // Initialize registered the bullet, so normal Die removes it from
                // the Board registry and returns it through its typed pool.
                acquired.Die();
                error = "Acquired BulletEntity rejected its launch configuration.";
                return false;
            }

            if (!acquired.ActivateForSpawn())
            {
                acquired.Die();
                error = "Acquired BulletEntity could not be activated after configuration.";
                return false;
            }

            bullet = acquired;
            error = null;
            return true;
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }
    }
}