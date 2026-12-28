using System;
using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Values recovered from NewPVZ.Team.
    /// </summary>
    public enum PVZEntityTeam
    {
        Player = 0,
        AI = 1
    }

    /// <summary>
    /// Port-side reconstruction of the shared GameEntity ownership boundary.
    /// Board/row/column/dying/component concepts are grounded in the IL2CPP
    /// field layout; this class does not claim native runtime parity.
    /// </summary>
    [DisallowMultipleComponent]
    public class PVZGameEntityRuntimeHost : MonoBehaviour
    {
        public event Action<PVZGameEntityRuntimeHost> EntityRemoved;
        public event Action<PVZGameEntityRuntimeHost> EntityDied;
        public event Action<PVZGameEntityRuntimeHost> EntityStateChanged;

        public int TheColumn { get; private set; }
        public int TheRow { get; private set; }
        public PVZEntityTeam Team { get; set; }
        public bool IsDead { get; protected set; }
        public bool IsRemoved { get; private set; }
        public int ComponentCount { get { return _components.Count; } }
        public bool HasHealthComponent { get; private set; }
        public float CurrentHealth { get; private set; }
        public float MaxHealth { get; private set; }

        private readonly List<PVZEntityComponentRuntime> _components =
            new List<PVZEntityComponentRuntime>();
        private readonly Dictionary<Type, PVZEntityComponentRuntime> _componentCache =
            new Dictionary<Type, PVZEntityComponentRuntime>();

        protected virtual void Awake()
        {
            PVZEntityComponentRuntime[] attached =
                GetComponents<PVZEntityComponentRuntime>();
            for (int i = 0; i < attached.Length; i++)
                AttachComponent(attached[i]);
        }

        protected virtual void Update()
        {
            DispatchUpdate(Time.deltaTime);
        }

        protected virtual void FixedUpdate()
        {
            DispatchFixedUpdate(Time.fixedDeltaTime);
        }

        /// <summary>
        /// Dispatches variable-step updates in component registration order.
        /// A snapshot permits components to detach themselves or peers safely.
        /// </summary>
        public void DispatchUpdate(float deltaTime)
        {
            if (IsRemoved || float.IsNaN(deltaTime) || float.IsInfinity(deltaTime) || deltaTime < 0f)
                return;

            PVZEntityComponentRuntime[] snapshot = _components.ToArray();
            for (int i = 0; i < snapshot.Length; i++)
            {
                PVZEntityComponentRuntime component = snapshot[i];
                if (IsRemoved) return;
                if (component != null && component.Entity == this)
                    component.TickUpdate(deltaTime);
            }
        }

        /// <summary>
        /// Dispatches a raw native notice value to currently attached components.
        /// Symbolic notice constants remain owned by evidence-backed adapters.
        /// </summary>
        public void DispatchNotice(int noticeType)
        {
            if (IsRemoved) return;
            PVZEntityComponentRuntime[] snapshot = _components.ToArray();
            for (int i = 0; i < snapshot.Length; i++)
            {
                PVZEntityComponentRuntime component = snapshot[i];
                if (IsRemoved) return;
                if (component != null && component.Entity == this && component.HandlesNotice(noticeType))
                    component.DispatchNotice(noticeType);
            }
        }

        /// <summary>
        /// Dispatches one fixed-step to attached components in registration order,
        /// matching the native GameEntity component iteration boundary.
        /// </summary>
        public void DispatchFixedUpdate(float deltaTime)
        {
            if (IsRemoved || float.IsNaN(deltaTime) || float.IsInfinity(deltaTime) || deltaTime < 0f)
                return;

            PVZEntityComponentRuntime[] snapshot = _components.ToArray();
            for (int i = 0; i < snapshot.Length; i++)
            {
                PVZEntityComponentRuntime component = snapshot[i];
                if (component != null && component.Entity == this)
                    component.TickFixedUpdate(deltaTime);
            }
        }

        /// <summary>
        /// Board projection used by MovementComponent.UpdateGridPosition.
        /// Must be supplied by the owning board; no global board singleton is guessed.
        /// </summary>
        public PVZGridSpatialLayout GridLayout { get; set; }
        private PVZBoardRuntimeHost _board;
        public PVZBoardRuntimeHost Board
        {
            get { return _board; }
            set
            {
                if (_board == value) return;
                PVZPlantEntityRuntimeHost plant = this as PVZPlantEntityRuntimeHost;
                PVZZombieEntityRuntimeHost zombie = this as PVZZombieEntityRuntimeHost;
                if (_board != null && plant != null)
                    _board.UnregisterPlantRuntime(plant);
                if (_board != null && zombie != null)
                    _board.UnregisterZombieRuntime(zombie);
                _board = value;
                if (_board != null && plant != null && !IsRemoved)
                    _board.RegisterPlantRuntime(plant);
                if (_board != null && zombie != null && !IsRemoved)
                    _board.RegisterZombieRuntime(zombie);
            }
        }
        public System.Func<PVZGameEntityRuntimeHost, bool> RowUpdateSuppressedPredicate { get; set; }
        public bool HasNullBoardRightBoundaryFallback { get; private set; }
        public int NullBoardRightBoundaryFallback { get; private set; }

        public void SetNullBoardRightBoundaryFallback(int boundary)
        {
            NullBoardRightBoundaryFallback = boundary;
            HasNullBoardRightBoundaryFallback = true;
        }

        public bool TryProcessRawGridPosition(Vector2 worldPosition)
        {
            if (IsRemoved || GridLayout == null) return false;
            Vector2Int grid;
            if (!GridLayout.TryGetRawGridFromPosition(worldPosition, out grid)) return false;
            TheColumn = grid.x;
            if (RowUpdateSuppressedPredicate == null || !RowUpdateSuppressedPredicate(this)) TheRow = grid.y;
            PublishEntityStateChanged();

            if (grid.x < 0)
            {
                PVZZombieEntityRuntimeHost zombie = this as PVZZombieEntityRuntimeHost;
                if (Board != null && zombie != null && Board.TryLoseFromZombie(zombie)) return true;
                NotifyRemoved();
                return true;
            }

            int rightBoundary;
            if (Board != null)
            {
                if (!Board.HasColumnBoundary) return true;
                rightBoundary = Board.ColumnBoundary;
            }
            else if (HasNullBoardRightBoundaryFallback) rightBoundary = NullBoardRightBoundaryFallback;
            else return true;

            if (grid.x > rightBoundary) NotifyRemoved();
            return true;
        }

        /// <summary>
        /// Converts the entity's current Rigidbody2D world position through the
        /// recovered GridManager coordinate projection and publishes its cell.
        /// Out-of-board positions are deliberately left to a board-specific
        /// plant/zombie policy rather than clamped into a valid cell.
        /// </summary>
        public bool TryUpdateGridPosition(Vector2 worldPosition)
        {
            if (IsRemoved || GridLayout == null)
                return false;

            Vector2Int grid;
            if (!GridLayout.TryGetGridFromPosition(worldPosition, out grid))
                return false;

            return SetGridPosition(grid.x, grid.y);
        }

        public bool SetGridPosition(int column, int row)
        {
            if (IsRemoved || column < 0 || row < 0)
                return false;
            TheColumn = column;
            TheRow = row;
            PublishEntityStateChanged();
            return true;
        }

        public bool AttachComponent(PVZEntityComponentRuntime component)
        {
            if (IsRemoved || component == null || _components.Contains(component) ||
                !component.CanAttachTo(this))
                return false;

            // Native GameEntity.AddEntityComponent order:
            // append to components, populate the concrete-type cache, set Entity,
            // then invoke the component's virtual InitComponent hook.
            _components.Add(component);
            Type componentType = component.GetType();
            if (!_componentCache.ContainsKey(componentType))
                _componentCache.Add(componentType, component);
            component.SetOwner(this);
            try
            {
                component.InitializeAfterAttach();
            }
            catch (Exception exception)
            {
                // Native-style registration is a multi-step operation. If the
                // reconstructed InitComponent hook fails, undo registry ownership
                // before allowing prefab creation to continue or fail.
                _components.Remove(component);
                PVZEntityComponentRuntime cached;
                if (_componentCache.TryGetValue(componentType, out cached) &&
                    cached == component)
                {
                    _componentCache.Remove(componentType);
                    for (int i = 0; i < _components.Count; i++)
                    {
                        PVZEntityComponentRuntime candidate = _components[i];
                        if (candidate != null && candidate.GetType() == componentType)
                        {
                            _componentCache.Add(componentType, candidate);
                            break;
                        }
                    }
                }

                try
                {
                    component.DetachFrom(this);
                }
                catch (Exception cleanupException)
                {
                    Debug.LogException(cleanupException, component);
                }
                Debug.LogException(exception, component);
                return false;
            }

            // Re-resolve cross-component bindings after the new component is registered.
            // A dependent visual refresh must not undo a successfully attached component.
            try
            {
                if (component is PVZArmorComponentRuntime)
                {
                    PVZHealthComponentRuntime health =
                        GetEntityComponent<PVZHealthComponentRuntime>();
                    if (health != null) health.RefreshArmor();
                }
                if (component is PVZHealthComponentRuntime)
                {
                    PVZDamageSpriteComponentRuntime[] damageSprites =
                        GetComponents<PVZDamageSpriteComponentRuntime>();
                    for (int i = 0; i < damageSprites.Length; i++)
                    {
                        if (damageSprites[i] != null)
                        {
                            damageSprites[i].RefreshHealthBinding();
                            damageSprites[i].RefreshFromEntityHealth();
                        }
                    }
                }
            }
            catch (Exception exception)
            {
                Debug.LogException(exception, component);
            }
            return true;
        }

        /// <summary>
        /// Creates an independent runtime component from a port-side serialized
        /// component template. The entity must still be inactive so Awake cannot
        /// run before the configuration has been copied and ownership attached.
        /// This is a staging primitive; it is not a parser for native SerializeReference
        /// PlantDataAsset data, whose concrete types still require an explicit adapter.
        /// </summary>
        public bool TryAddRuntimeComponentFromTemplate(
            PVZEntityComponentRuntime template,
            out PVZEntityComponentRuntime runtime)
        {
            runtime = null;
            if (IsRemoved || gameObject.activeInHierarchy || template == null ||
                template == this || template.GetType().IsAbstract)
                return false;

            PVZEntityComponentRuntime created = null;
            try
            {
                string serialized = JsonUtility.ToJson(template);
                if (string.IsNullOrEmpty(serialized))
                    return false;

                created = gameObject.AddComponent(template.GetType()) as PVZEntityComponentRuntime;
                if (created == null)
                    return false;

                JsonUtility.FromJsonOverwrite(serialized, created);
                if (!AttachComponent(created))
                {
                    UnityEngine.Object.DestroyImmediate(created);
                    return false;
                }

                runtime = created;
                return true;
            }
            catch (Exception exception)
            {
                if (created != null)
                {
                    if (created.Entity == this)
                        DetachComponent(created);
                    UnityEngine.Object.DestroyImmediate(created);
                }
                Debug.LogException(exception, this);
                return false;
            }
        }

        public bool DetachComponent(PVZEntityComponentRuntime component)
        {
            if (component == null || !_components.Remove(component))
                return false;
            bool wasArmor = component is PVZArmorComponentRuntime;
            Type componentType = component.GetType();
            if (_componentCache.TryGetValue(componentType, out PVZEntityComponentRuntime cached) &&
                cached == component)
            {
                _componentCache.Remove(componentType);
                for (int i = 0; i < _components.Count; i++)
                {
                    PVZEntityComponentRuntime candidate = _components[i];
                    if (candidate != null && candidate.GetType() == componentType)
                    {
                        _componentCache.Add(componentType, candidate);
                        break;
                    }
                }
            }
            try
            {
                component.DetachFrom(this);
            }
            catch (Exception exception)
            {
                // Registry removal has already happened; cleanup-hook failure
                // must not leave the owner reference or block later removals.
                Debug.LogException(exception, component);
            }
            if (wasArmor)
            {
                PVZHealthComponentRuntime health =
                    GetEntityComponent<PVZHealthComponentRuntime>();
                if (health != null) health.RefreshArmor();
            }
            return true;
        }

        public T GetEntityComponent<T>() where T : PVZEntityComponentRuntime
        {
            if (_componentCache.TryGetValue(typeof(T), out PVZEntityComponentRuntime cached))
                return cached as T;
            for (int i = 0; i < _components.Count; i++)
            {
                T match = _components[i] as T;
                if (match != null)
                    return match;
            }
            return null;
        }

        public virtual bool SetHealthSnapshot(bool hasHealthComponent, float currentHealth, float maxHealth)
        {
            if (IsRemoved || !IsFinite(currentHealth) || !IsFinite(maxHealth) ||
                currentHealth < 0f || maxHealth < 0f ||
                (hasHealthComponent && (maxHealth <= 0f || currentHealth > maxHealth)))
                return false;
            HasHealthComponent = hasHealthComponent;
            CurrentHealth = currentHealth;
            MaxHealth = maxHealth;
            PublishEntityStateChanged();
            return true;
        }

        public virtual bool NotifyDeath()
        {
            if (IsRemoved || IsDead)
                return false;
            IsDead = true;
            NotifyRemoved();
            DispatchEntityDied();
            return true;
        }

        public virtual bool NotifyRemoved()
        {
            if (!MarkRemoved())
                return false;
            DispatchEntityRemoved();
            return true;
        }

        protected bool MarkRemoved()
        {
            if (IsRemoved)
                return false;
            IsRemoved = true;
            PVZPlantEntityRuntimeHost plant = this as PVZPlantEntityRuntimeHost;
            PVZZombieEntityRuntimeHost zombie = this as PVZZombieEntityRuntimeHost;
            if (_board != null && plant != null)
                _board.UnregisterPlantRuntime(plant);
            if (_board != null && zombie != null)
                _board.UnregisterZombieRuntime(zombie);
            PVZEntityComponentRuntime[] detached = _components.ToArray();
            _components.Clear();
            _componentCache.Clear();
            for (int i = detached.Length - 1; i >= 0; i--)
            {
                PVZEntityComponentRuntime component = detached[i];
                if (component == null)
                    continue;
                try
                {
                    component.DetachFrom(this);
                }
                catch (Exception exception)
                {
                    Debug.LogException(exception, component);
                }
            }
            return true;
        }

        protected void DispatchEntityRemoved()
        {
            Action<PVZGameEntityRuntimeHost> callback = EntityRemoved;
            EntityRemoved = null;
            EntityStateChanged = null;
            if (callback != null)
                callback(this);
        }

        protected void DispatchEntityDied()
        {
            Action<PVZGameEntityRuntimeHost> callback = EntityDied;
            EntityDied = null;
            if (callback != null)
                callback(this);
        }

        protected void PublishEntityStateChanged()
        {
            Action<PVZGameEntityRuntimeHost> callback = EntityStateChanged;
            if (callback != null)
                callback(this);
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }

        protected virtual void OnDestroy()
        {
            RowUpdateSuppressedPredicate = null;
            Board = null;
            NotifyRemoved();
        }
    }
}
