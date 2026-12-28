using System;
using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Target-specific callbacks used by BoardHealthDisplay during teardown.
    /// Native order is Detach first, then Hide; implementations must preserve it.
    /// </summary>
    public interface IPVZBoardHealthDisplayTargetRuntime
    {
        void Hide();
        void Detach();
    }

    /// <summary>
    /// Presentation boundary invoked from the owner's LateUpdate. A concrete
    /// renderer must be supplied by a verified prefab-backed adapter.
    /// </summary>
    public interface IPVZBoardHealthDisplayRefreshConsumer
    {
        bool Refresh(IPVZBoardHealthDisplayTargetRuntime target);
    }

    /// <summary>
    /// Port-side owner for the recovered BoardHealthDisplay lifecycle.
    /// The native object is not a MonoBehaviour; this component is a Unity scene
    /// adapter that owns the corresponding collections and UI parent reference.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZBoardHealthDisplayRuntime : MonoBehaviour, IDisposable
    {
        [SerializeField] private Transform uiParent;
        [SerializeField] private MonoBehaviour refreshConsumerAdapter;
        [SerializeField] private int maxRefreshesPerFrame = 32;

        private readonly Dictionary<object, IPVZBoardHealthDisplayTargetRuntime> _targets =
            new Dictionary<object, IPVZBoardHealthDisplayTargetRuntime>();
        private readonly List<IPVZBoardHealthDisplayTargetRuntime> _dirty =
            new List<IPVZBoardHealthDisplayTargetRuntime>();
        private readonly Stack<object> _plantPool = new Stack<object>();
        private readonly Stack<object> _zombiePool = new Stack<object>();
        private readonly Dictionary<PVZBoardHealthDisplayTargetRuntime, Action> _refreshHandlers =
            new Dictionary<PVZBoardHealthDisplayTargetRuntime, Action>();
        private bool _disposed;

        public bool IsDisposed { get { return _disposed; } }
        public int TargetCount { get { return _targets.Count; } }
        public int DirtyCount { get { return _dirty.Count; } }
        public int PlantPoolCount { get { return _plantPool.Count; } }
        public int ZombiePoolCount { get { return _zombiePool.Count; } }
        public int MaxRefreshesPerFrame
        {
            get { return maxRefreshesPerFrame; }
            set { maxRefreshesPerFrame = Math.Max(1, value); }
        }

        public void ConfigureRefreshConsumer(MonoBehaviour adapter, int perFrameLimit)
        {
            if (_disposed) throw new ObjectDisposedException(GetType().Name);
            if (adapter != null && !(adapter is IPVZBoardHealthDisplayRefreshConsumer))
                throw new ArgumentException("Refresh adapter must implement IPVZBoardHealthDisplayRefreshConsumer.", "adapter");
            refreshConsumerAdapter = adapter;
            maxRefreshesPerFrame = Math.Max(1, perFrameLimit);
        }

        /// <summary>
        /// Drains a bounded number of dirty targets during LateUpdate. A consumer
        /// returning false leaves the target queued and stops this frame's drain.
        /// With no verified consumer assigned, dirty targets remain pending.
        /// </summary>
        public int ProcessDirtyQueue(int itemLimit)
        {
            if (_disposed || itemLimit <= 0) return 0;
            IPVZBoardHealthDisplayRefreshConsumer consumer =
                refreshConsumerAdapter as IPVZBoardHealthDisplayRefreshConsumer;
            if (consumer == null) return 0;

            int processed = 0;
            while (processed < itemLimit)
            {
                IPVZBoardHealthDisplayTargetRuntime target;
                if (!TryDequeueDirty(out target)) break;
                if (!consumer.Refresh(target))
                {
                    MarkDirty(target);
                    break;
                }
                processed++;
            }
            return processed;
        }

        private void LateUpdate()
        {
            if (!_disposed)
                ProcessDirtyQueue(maxRefreshesPerFrame);
        }

        public void Configure(Transform parent)
        {
            if (_disposed) throw new ObjectDisposedException(GetType().Name);
            uiParent = parent;
        }

        public bool RegisterTarget(object entity, IPVZBoardHealthDisplayTargetRuntime target)
        {
            if (_disposed || entity == null || target == null) return false;
            // A registration owns one target per entity and one entity per target.
            // Replacing either silently would orphan the previous target's listeners.
            if (_targets.ContainsKey(entity) || _targets.ContainsValue(target)) return false;
            _targets.Add(entity, target);
            return true;
        }


        public bool RegisterTarget(
            PVZGameEntityRuntimeHost entity,
            PVZBoardHealthDisplayTargetRuntime target,
            MonoBehaviour plantViewAdapter,
            GameObject zombieText)
        {
            if (_disposed || entity == null || target == null) return false;
            if (_targets.ContainsKey(entity) || _refreshHandlers.ContainsKey(target)) return false;
            PVZHealthComponentRuntime health = entity.GetEntityComponent<PVZHealthComponentRuntime>();
            if (health == null) return false;
            if (!target.Bind(
                health,
                health.FirstArmor,
                health.SecondArmor,
                entity as PVZPlantEntityRuntimeHost,
                plantViewAdapter,
                zombieText))
                return false;
            if (!RegisterTarget(entity, (IPVZBoardHealthDisplayTargetRuntime)target))
            {
                target.Detach();
                return false;
            }

            Action refreshHandler = delegate { MarkDirty(target); };
            target.RefreshRequested += refreshHandler;
            _refreshHandlers[target] = refreshHandler;
            return true;
        }

        /// <summary>
        /// Removes one entity's display target using the native unregister order:
        /// detach source listeners, hide its view, then discard pending refresh work.
        /// Pool recycling is intentionally left to a verified prefab-backed consumer.
        /// </summary>
        public bool UnregisterTarget(object entity)
        {
            if (_disposed || entity == null) return false;
            IPVZBoardHealthDisplayTargetRuntime target;
            if (!_targets.TryGetValue(entity, out target)) return false;

            _targets.Remove(entity);
            PVZBoardHealthDisplayTargetRuntime typedTarget = target as PVZBoardHealthDisplayTargetRuntime;
            if (typedTarget != null)
            {
                Action refreshHandler;
                if (_refreshHandlers.TryGetValue(typedTarget, out refreshHandler))
                {
                    typedTarget.RefreshRequested -= refreshHandler;
                    _refreshHandlers.Remove(typedTarget);
                }
            }

            _dirty.Remove(target);
            target.Detach();
            target.Hide();
            return true;
        }

        public bool TryDequeueDirty(out IPVZBoardHealthDisplayTargetRuntime target)
        {
            target = null;
            if (_disposed || _dirty.Count == 0) return false;
            target = _dirty[0];
            _dirty.RemoveAt(0);
            return target != null;
        }

        public bool MarkDirty(IPVZBoardHealthDisplayTargetRuntime target)
        {
            if (_disposed || target == null || !_targets.ContainsValue(target)) return false;
            if (!_dirty.Contains(target)) _dirty.Add(target);
            return true;
        }

        public bool PushPlantView(object view)
        {
            if (_disposed || view == null) return false;
            _plantPool.Push(view);
            return true;
        }

        public bool PushZombieText(object text)
        {
            if (_disposed || text == null) return false;
            _zombiePool.Push(text);
            return true;
        }

        public void Dispose()
        {
            if (_disposed) return;
            _disposed = true;

            foreach (KeyValuePair<PVZBoardHealthDisplayTargetRuntime, Action> pair in _refreshHandlers)
            {
                if (pair.Key != null && pair.Value != null)
                    pair.Key.RefreshRequested -= pair.Value;
            }
            _refreshHandlers.Clear();
            refreshConsumerAdapter = null;

            foreach (IPVZBoardHealthDisplayTargetRuntime target in _targets.Values)
            {
                if (target == null) continue;
                target.Detach();
                target.Hide();
            }

            _targets.Clear();
            _dirty.Clear();
            _plantPool.Clear();
            _zombiePool.Clear();

            if (uiParent != null)
            {
                GameObject owner = uiParent.gameObject;
                owner.SetActive(false);
                DestroyOwnedObject(owner);
                uiParent = null;
            }
        }

        private static void DestroyOwnedObject(GameObject target)
        {
            if (target == null) return;
            if (Application.isPlaying)
                Destroy(target);
            else
                DestroyImmediate(target);
        }

        private void OnDestroy()
        {
            Dispose();
        }
    }
}
