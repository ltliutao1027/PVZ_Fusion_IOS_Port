using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>Verified raw NewPVZ.NoticeType values from the matching metadata.</summary>
    public static class PVZShootNotice
    {
        public const int ReadyToShoot = 2;
        public const int AnimShoot = 4;
        public const int AnimShoot2 = 17;
    }

    /// <summary>
    /// Supplies the recovered cooldown calculation. The proximity implementation
    /// remains injected until its target scan/interpolation has been fully mapped.
    /// Returning false suppresses timer advancement for this frame.
    /// </summary>
    public interface IPVZShootCooldownDriver
    {
        bool TryAdvance(PVZShootComponentRuntime component, float deltaTime,
            out bool readyToShoot);
    }

    /// <summary>
    /// Converts an animation-notice path into its fully evidenced projectile
    /// request. Per-plant spawn offsets, BulletType values, hit limits, and
    /// serialized configuration must come from verified data, not guessed defaults.
    /// </summary>
    public interface IPVZShootRequestProvider
    {
        bool TryBuildRequest(PVZShootComponentRuntime component, bool secondary,
            out PVZBulletEntitySpawnRequest request, out string error);
    }

    /// <summary>
    /// Supplies the recovered two-dimensional direction from the per-shot
    /// serialized config vector (native config offset 0x28). ShootComponent
    /// applies its recovered bulletSpeed scalar after retrieval.
    /// </summary>
    public interface IPVZShootLaunchVectorProvider
    {
        bool TryGetLaunchVector(PVZShootComponentRuntime component, bool secondary,
            out Vector2 configVector);
    }

    /// <summary>Optional sound bridge; native sound mapping is intentionally external.</summary>
    public interface IPVZShootSoundBridge
    {
        void PlayShootSound(PVZShootComponentRuntime component);
    }

    /// <summary>
    /// Port-side ShootComponent adapter. Preserves the native split:
    /// cooldown emits ReadyToShoot (2), while animation notices 4/17 create
    /// primary/secondary projectiles independently.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZShootComponentRuntime : PVZEntityComponentRuntime
    {
        [Header("Recovered ShootComponent data")]
        [SerializeField] private Transform shoot;
        [SerializeField] private int bulletType;
        [SerializeField] private float shootDamage;
        [SerializeField] private float speedMultiplier = 1f;
        [SerializeField] private float shootInterval;
        [SerializeField] private float shootTimer;
        [SerializeField] private float bulletSpeed;
        [SerializeField] private bool manualCooldown;
        [SerializeField] private int bulletType2;
        [SerializeField] private float damageMultiplier = 1f;

        private IPVZShootCooldownDriver cooldownDriver;
        private IPVZShootRequestProvider requestProvider;
        private IPVZShootSoundBridge soundBridge;
        private PVZBulletEntityFactory bulletFactory;

        public Transform ShootTransform { get { return shoot; } }
        public int BulletType { get { return bulletType; } }
        public float ShootDamage { get { return shootDamage; } }
        public float SpeedMultiplier { get { return speedMultiplier; } }
        public float ShootInterval { get { return shootInterval; } }
        public float ShootTimer { get { return shootTimer; } }
        public float BulletSpeed { get { return bulletSpeed; } }
        public bool ManualCooldown { get { return manualCooldown; } }
        public int BulletType2 { get { return bulletType2; } }
        public float DamageMultiplier { get { return damageMultiplier; } }

        public void ConfigureRuntime(Transform shootTransform,
            IPVZShootCooldownDriver cooldown, IPVZShootRequestProvider requests,
            PVZBulletEntityFactory factory, IPVZShootSoundBridge sound = null)
        {
            shoot = shootTransform;
            cooldownDriver = cooldown;
            requestProvider = requests;
            bulletFactory = factory;
            soundBridge = sound;
        }

        /// <summary>
        /// Applies recovered serialized values. No defaults are inferred from
        /// enum ordinals or plant names; caller must supply verified asset data.
        /// </summary>
        public bool ConfigureRecoveredData(int primaryBulletType, float damage,
            float speedRate, float interval, float initialTimer, float speed,
            bool useManualCooldown, int secondaryBulletType, float secondaryDamageRate)
        {
            if (primaryBulletType < 0 || secondaryBulletType < 0 ||
                !IsFinite(damage) || damage < 0f ||
                !IsFinite(speedRate) || !IsFinite(interval) || interval < 0f ||
                !IsFinite(initialTimer) || !IsFinite(speed) ||
                !IsFinite(secondaryDamageRate))
                return false;

            bulletType = primaryBulletType;
            shootDamage = damage;
            speedMultiplier = speedRate;
            shootInterval = interval;
            shootTimer = initialTimer;
            bulletSpeed = speed;
            manualCooldown = useManualCooldown;
            bulletType2 = secondaryBulletType;
            damageMultiplier = secondaryDamageRate;
            return true;
        }

        protected override void OnAttached()
        {
            RegisterNotice(PVZShootNotice.AnimShoot);
            RegisterNotice(PVZShootNotice.AnimShoot2);
        }

        protected override void OnDetached()
        {
            UnregisterNotice(PVZShootNotice.AnimShoot);
            UnregisterNotice(PVZShootNotice.AnimShoot2);
            cooldownDriver = null;
            requestProvider = null;
            bulletFactory = null;
            soundBridge = null;
        }

        protected override void OnUpdate(float deltaTime)
        {
            if (manualCooldown || cooldownDriver == null || deltaTime < 0f ||
                !IsFinite(deltaTime))
                return;

            bool ready;
            if (cooldownDriver.TryAdvance(this, deltaTime, out ready) && ready &&
                Entity != null)
                Entity.DispatchNotice(PVZShootNotice.ReadyToShoot);
        }

        protected override void OnNotice(int noticeType)
        {
            if (noticeType == PVZShootNotice.AnimShoot)
                SpawnFromAnimationNotice(false);
            else if (noticeType == PVZShootNotice.AnimShoot2)
                SpawnFromAnimationNotice(true);
        }

        private void SpawnFromAnimationNotice(bool secondary)
        {
            // Native CreateBullet receives the owning Board, component row and
            // Shoot transform position. Do not let a per-plant config provider
            // accidentally route a projectile to a different board or lane.
            if (shoot == null || requestProvider == null || bulletFactory == null ||
                Entity == null || Entity.Board == null || Entity.IsDead || Entity.IsRemoved)
                return;

            PVZBulletEntitySpawnRequest request;
            string error;
            if (!requestProvider.TryBuildRequest(this, secondary, out request, out error) ||
                request == null)
            {
                if (!string.IsNullOrEmpty(error)) Debug.LogWarning(error, this);
                return;
            }

            request.Board = Entity.Board;
            request.Row = Entity.TheRow;
            request.Position = shoot.position;
            request.OwnerTeam = Entity.Team;

            // AnimShoot/AnimShoot2 read a Vector2 from the selected serialized
            // bullet config at offset 0x28, then multiply by ShootComponent.bulletSpeed.
            // Keep config extraction injected because the config object layout is
            // not represented by a guessed Unity component or enum mapping.
            IPVZShootLaunchVectorProvider launchProvider =
                requestProvider as IPVZShootLaunchVectorProvider;
            if (launchProvider == null)
            {
                Debug.LogWarning("Shoot request provider must expose the recovered 2D bullet config vector.", this);
                return;
            }

            Vector2 configVector;
            if (!launchProvider.TryGetLaunchVector(this, secondary, out configVector) ||
                !IsFinite(configVector.x) || !IsFinite(configVector.y))
                return;
            request.LaunchVector = configVector * bulletSpeed;

            // Primary AnimShoot assigns ShootComponent.shootDamage after
            // CreateBullet. Secondary retains its separately recovered damage
            // configuration and applies damageMultiplier once.
            if (secondary)
            {
                request.BulletType = bulletType2;
                request.Damage = request.Damage * damageMultiplier;
            }
            else
            {
                request.BulletType = bulletType;
                request.Damage = shootDamage;
            }

            PVZBulletEntityRuntimeHost spawned;
            if (!bulletFactory.TryCreate(request, out spawned, out error))
            {
                if (!string.IsNullOrEmpty(error)) Debug.LogWarning(error, this);
                return;
            }

            if (soundBridge != null) soundBridge.PlayShootSound(this);
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }
    }
}
