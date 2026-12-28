using System;
using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    // NewPVZ BulletEntity uses its own typed ObjectPool<BulletEntity>, not the legacy Bullet pool.
    public interface IPVZBulletEntityPool { void Release(PVZBulletEntityRuntimeHost bullet); }

    // Native damage helper signature is still being mapped; keep damage effects injectable.
    public interface IPVZBulletDamageHandler
    {
        void ApplyRegularDamage(PVZBulletEntityRuntimeHost bullet, PVZGameEntityRuntimeHost target);
        void ApplyDirectDamage(PVZBulletEntityRuntimeHost bullet, PVZGameEntityRuntimeHost target);
    }

    public interface IPVZBulletHitEffect
    {
        void Apply(PVZBulletEntityRuntimeHost bullet, PVZGameEntityRuntimeHost target);
    }

    /// <summary>
    /// Evidence-backed BulletEntity lifecycle adapter. Collision damage and effect
    /// execution are injected because their complete native signatures are not yet mapped.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZBulletEntityRuntimeHost : MonoBehaviour
    {
        [SerializeField] private Rigidbody2D body;
        [SerializeField, Min(0)] private int bulletType;
        [SerializeField] private PVZEntityTeam ownerTeam = PVZEntityTeam.Player;
        [SerializeField] private int row;
        [SerializeField, Min(0)] private int maxHitCount = 1;
        [SerializeField] private bool applyDirectDamage;
        [SerializeField, Min(0f)] private float damage;

        private readonly HashSet<PVZGameEntityRuntimeHost> hitTargets =
            new HashSet<PVZGameEntityRuntimeHost>();
        private PVZBoardRuntimeHost board;
        private IPVZBulletEntityPool pool;
        private IPVZBulletDamageHandler damageHandler;
        private IPVZBulletHitEffect[] hitEffects = new IPVZBulletHitEffect[0];
        private Vector2 launchVector;
        private Vector2 acceleration;
        private int hitCount;
        private bool isDying;
        private bool isInitialized;

        public int BulletType { get { return bulletType; } }
        public PVZBoardRuntimeHost Board { get { return board; } }
        public Rigidbody2D Body { get { return body; } }
        public PVZEntityTeam OwnerTeam { get { return ownerTeam; } }
        public int Row { get { return row; } }
        public int HitCount { get { return hitCount; } }
        public int MaxHitCount { get { return maxHitCount; } }
        public bool IsDying { get { return isDying; } }
        public bool ApplyDirectDamage { get { return applyDirectDamage; } }
        public float Damage { get { return damage; } }
        public Vector2 LaunchVector { get { return launchVector; } }
        public Vector2 AccelerationVector { get { return acceleration; } }
        public int HitTargetCount { get { return hitTargets.Count; } }

        public void SetBulletType(int type)
        {
            if (type < 0) throw new ArgumentOutOfRangeException("type");
            bulletType = type;
        }

        private void Awake()
        {
            if (body == null) body = GetComponent<Rigidbody2D>();
        }

        public bool Initialize(PVZBoardRuntimeHost owningBoard, IPVZBulletEntityPool typedPool,
            IPVZBulletDamageHandler damageAdapter, PVZEntityTeam firingTeam, int firingRow,
            int hitLimit, float regularDamage, bool useDirectDamage,
            IPVZBulletHitEffect[] effects = null)
        {
            if (owningBoard == null || typedPool == null || hitLimit < 0 ||
                !IsFinite(regularDamage) || regularDamage < 0f || body == null)
                return false;

            if (board != null) board.UnregisterBulletRuntime(this);
            board = owningBoard;
            pool = typedPool;
            damageHandler = damageAdapter;
            ownerTeam = firingTeam;
            row = firingRow;
            maxHitCount = hitLimit;
            damage = regularDamage;
            applyDirectDamage = useDirectDamage;
            hitEffects = effects == null ? new IPVZBulletHitEffect[0] :
                (IPVZBulletHitEffect[])effects.Clone();
            isDying = false;
            isInitialized = true;
            ResetHits();
            board.RegisterBulletRuntime(this);
            return true;
        }

        /// <summary>
        /// Returns a newly acquired object when initialization rejects its request.
        /// Die/OnDeath intentionally only handles objects that completed Initialize
        /// and were registered with a Board.
        /// </summary>
        public bool ReleaseAfterFailedInitialization(IPVZBulletEntityPool typedPool)
        {
            if (typedPool == null || isInitialized || board != null || pool != null)
                return false;

            hitTargets.Clear();
            damageHandler = null;
            hitEffects = new IPVZBulletHitEffect[0];
            launchVector = Vector2.zero;
            acceleration = Vector2.zero;
            hitCount = 0;
            isDying = false;
            typedPool.Release(this);
            return true;
        }

        /// <summary>Enables the configured projectile after factory initialization is complete.</summary>
        public bool ActivateForSpawn()
        {
            if (!isInitialized || isDying || gameObject == null) return false;
            gameObject.SetActive(true);
            return true;
        }

        public void ResetHits()
        {
            hitCount = 0;
            hitTargets.Clear();
        }

        // Native Launch(Vector2) stores a two-dimensional vector.
        public bool Launch(Vector2 vector)
        {
            if (!isInitialized || isDying || body == null ||
                !IsFinite(vector.x) || !IsFinite(vector.y)) return false;
            launchVector = vector;
            body.velocity = vector;
            return true;
        }

        public bool SetAcceleration(Vector2 vector)
        {
            if (!isInitialized || isDying ||
                !IsFinite(vector.x) || !IsFinite(vector.y)) return false;
            acceleration = vector;
            return true;
        }

        private void FixedUpdate()
        {
            if (isInitialized && !isDying && body != null)
                body.velocity = body.velocity + acceleration * Time.fixedDeltaTime;
        }

        private void OnTriggerEnter2D(Collider2D other)
        {
            if (other == null) return;
            TryHit(other.GetComponentInParent<PVZGameEntityRuntimeHost>());
        }

        public bool TryHit(PVZGameEntityRuntimeHost target)
        {
            if (!isInitialized || isDying || target == null || target.IsRemoved ||
                target.IsDead || board == null || target.Board != board ||
                target.Team == ownerTeam || target.TheRow != row ||
                hitCount >= maxHitCount || hitTargets.Contains(target) ||
                damageHandler == null)
                return false;

            // Native path records the target and increments hitCount before damage dispatch.
            hitTargets.Add(target);
            hitCount++;
            damageHandler.ApplyRegularDamage(this, target);
            if (applyDirectDamage) damageHandler.ApplyDirectDamage(this, target);

            for (int i = 0; i < hitEffects.Length; i++)
                if (hitEffects[i] != null) hitEffects[i].Apply(this, target);

            if (hitCount >= maxHitCount) OnHitLimitReached();
            return true;
        }

        // Native hit-limit handler dispatches GameEntity.Die().
        public bool OnHitLimitReached() { return Die(); }

        public bool Die()
        {
            if (!isInitialized || isDying) return false;
            isDying = true;
            OnDeath();
            return true;
        }

        // Native OnDeath clears hitTargets, removes from Board, then releases to its own typed pool.
        public void OnDeath()
        {
            hitTargets.Clear();
            PVZBoardRuntimeHost oldBoard = board;
            IPVZBulletEntityPool oldPool = pool;
            board = null;
            pool = null;
            damageHandler = null;
            hitEffects = new IPVZBulletHitEffect[0];
            isInitialized = false;
            if (oldBoard != null) oldBoard.UnregisterBulletRuntime(this);
            if (oldPool != null) oldPool.Release(this);
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }

        private void OnDestroy()
        {
            if (isInitialized) OnDeath();
        }
    }
}