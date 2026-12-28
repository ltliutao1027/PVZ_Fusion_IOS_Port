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
    /// Port-side owner for the recovered BoardHealthDisplay lifecycle.
    /// The native object is not a MonoBehaviour; this component is a Unity scene
    /// adapter that owns the corresponding collections and UI parent reference.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZBoardHealthDisplayRuntime : MonoBehaviour, IDisposable
    {
        [SerializeField] private Transform uiParent;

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
            if (_disposed || target == null) return false;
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
