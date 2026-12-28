using System;
using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Concrete typed BulletEntity pool adapter. Inspector mappings are by BulletType,
    /// and intentionally do not reference the legacy Bullet pool.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZBulletEntityTypedPoolBackend : MonoBehaviour, IPVZBulletEntityFactoryBackend
    {
        [Serializable]
        private sealed class PrefabEntry
        {
            public int bulletType;
            public GameObject prefab;
        }

        [SerializeField] private PrefabEntry[] prefabEntries = new PrefabEntry[0];
        [SerializeField, Min(0)] private int defaultCapacity = 10;
        [SerializeField, Min(1)] private int maxSize = 10000;
        [SerializeField] private bool collectionCheck = true;

        private readonly Dictionary<int, GameObject> prefabs = new Dictionary<int, GameObject>();
        private readonly Dictionary<int, Stack<PVZBulletEntityRuntimeHost>> inactive =
            new Dictionary<int, Stack<PVZBulletEntityRuntimeHost>>();
        private readonly Dictionary<int, TypedPoolHandle> handles = new Dictionary<int, TypedPoolHandle>();
        private readonly HashSet<PVZBulletEntityRuntimeHost> active =
            new HashSet<PVZBulletEntityRuntimeHost>();
        private bool initialized;
        private Transform inactiveStagingRoot;

        private sealed class TypedPoolHandle : IPVZBulletEntityPool
        {
            private readonly PVZBulletEntityTypedPoolBackend owner;
            private readonly int bulletType;

            public TypedPoolHandle(PVZBulletEntityTypedPoolBackend backend, int type)
            {
                owner = backend;
                bulletType = type;
            }

            public void Release(PVZBulletEntityRuntimeHost bullet)
            {
                owner.ReleaseTyped(bulletType, bullet);
            }
        }

        private void Awake() { EnsureInitialized(); }

        private void EnsureInitialized()
        {
            if (initialized) return;
            GameObject staging = new GameObject("BulletEntityInactiveStaging");
            staging.transform.SetParent(transform, false);
            staging.SetActive(false);
            inactiveStagingRoot = staging.transform;

            maxSize = Mathf.Max(1, maxSize);
            defaultCapacity = Mathf.Clamp(defaultCapacity, 0, maxSize);

            for (int i = 0; i < prefabEntries.Length; i++)
            {
                PrefabEntry entry = prefabEntries[i];
                if (entry == null || entry.prefab == null || entry.bulletType < 0)
                    continue;
                if (prefabs.ContainsKey(entry.bulletType))
                    throw new InvalidOperationException("Duplicate BulletType mapping: " + entry.bulletType);
                prefabs.Add(entry.bulletType, entry.prefab);
                inactive.Add(entry.bulletType,
                    new Stack<PVZBulletEntityRuntimeHost>(defaultCapacity));
                handles.Add(entry.bulletType, new TypedPoolHandle(this, entry.bulletType));
            }
            initialized = true;
        }

        public bool TryAcquire(int bulletType, out PVZBulletEntityRuntimeHost bullet,
            out IPVZBulletEntityPool typedPool, out string error)
        {
            EnsureInitialized();
            bullet = null;
            typedPool = null;

            Stack<PVZBulletEntityRuntimeHost> stack;
            GameObject prefab;
            TypedPoolHandle handle;
            if (!inactive.TryGetValue(bulletType, out stack) ||
                !prefabs.TryGetValue(bulletType, out prefab) ||
                !handles.TryGetValue(bulletType, out handle))
            {
                error = "No typed BulletEntity prefab/pool mapping for BulletType " + bulletType + ".";
                return false;
            }

            while (stack.Count > 0 && bullet == null)
                bullet = stack.Pop();

            if (bullet == null)
            {
                // Keep active prefabs inactive in hierarchy during instantiation so
                // Awake/OnEnable cannot run before the factory configures the bullet.
                GameObject instance = Instantiate(prefab, inactiveStagingRoot, false);
                instance.SetActive(false);
                instance.transform.SetParent(transform, false);
                bullet = instance.GetComponent<PVZBulletEntityRuntimeHost>();
                if (bullet == null)
                {
                    Destroy(instance);
                    error = "Mapped prefab lacks PVZBulletEntityRuntimeHost.";
                    return false;
                }
                bullet.SetBulletType(bulletType);
            }

            if (collectionCheck && active.Contains(bullet))
            {
                error = "Pool acquired an already-active BulletEntity.";
                bullet = null;
                return false;
            }

            active.Add(bullet);
            ResetPhysics(bullet);
            // Factory owns the final activation after Initialize/Launch/Acceleration.
            typedPool = handle;
            error = null;
            return true;
        }

        private void ReleaseTyped(int bulletType, PVZBulletEntityRuntimeHost bullet)
        {
            EnsureInitialized();
            if (bullet == null) return;
            if (collectionCheck && !active.Contains(bullet))
                throw new InvalidOperationException("Double release or wrong typed-pool handle.");
            active.Remove(bullet);

            Stack<PVZBulletEntityRuntimeHost> stack;
            if (!inactive.TryGetValue(bulletType, out stack) || bullet.BulletType != bulletType)
            {
                bullet.gameObject.SetActive(false);
                Destroy(bullet.gameObject);
                return;
            }

            bullet.gameObject.SetActive(false);
            ResetPhysics(bullet);
            if (stack.Count >= maxSize)
            {
                Destroy(bullet.gameObject);
                return;
            }
            stack.Push(bullet);
        }

        private static void ResetPhysics(PVZBulletEntityRuntimeHost bullet)
        {
            Rigidbody2D body = bullet.Body;
            if (body == null) return;
            body.velocity = Vector2.zero;
            body.angularVelocity = 0f;
        }

        private void OnDestroy()
        {
            active.Clear();
            inactive.Clear();
            prefabs.Clear();
            handles.Clear();
        }
    }
}
