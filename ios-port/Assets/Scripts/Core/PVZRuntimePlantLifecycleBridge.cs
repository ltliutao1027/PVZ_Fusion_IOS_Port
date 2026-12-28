using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Unity-side lifecycle hook for a reconstructed plant prefab.
    /// A spawner configures it after creating the GameObject. The bridge owns
    /// only the port-side registry token; it does not implement PlantEntity.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZRuntimePlantLifecycleBridge : MonoBehaviour
    {
        private PVZRuntimePlantAdapter _adapter;
        private PVZRuntimePlantRecord _record;
        private bool _initialized;
        private PVZPlantEntityRuntimeHost _entityHost;

        public PVZRuntimePlantRecord Record { get { return _record; } }
        public PVZPlantEntityRuntimeHost EntityHost { get { return _entityHost; } }
        public bool IsRegistered { get { return _record != null; } }

        /// <summary>
        /// Called by the reconstructed plant spawner after prefab creation.
        /// Registration occurs at the prefab's current world position.
        /// </summary>
        public bool Initialize(PVZRuntimePlantAdapter adapter, int plantType)
        {
            if (adapter == null || _initialized)
                return false;

            PVZRuntimePlantRecord record;
            if (!adapter.TryCreateAndRegister(plantType, transform.position, out record))
                return false;

            _adapter = adapter;
            _record = record;
            _initialized = true;
            return true;
        }

        /// <summary>
        /// Binds the record returned by a successful placement transaction to
        /// the newly instantiated replacement prefab without registering twice.
        /// </summary>
        public bool BindCommittedRecord(
            PVZRuntimePlantAdapter adapter,
            PVZRuntimePlantRecord committedRecord)
        {
            if (adapter == null || committedRecord == null || _initialized || _record != null)
                return false;
            if (committedRecord.Handle == null ||
                committedRecord.Handle.PlantType != committedRecord.Placement.PlantType ||
                !adapter.IsRecordAtWorldPosition(committedRecord, transform.position))
                return false;
            PVZRuntimePlantRecord registered;
            if (!adapter.TryGetRecord(committedRecord.Handle, out registered) ||
                !ReferenceEquals(registered, committedRecord))
                return false;

            _adapter = adapter;
            _record = committedRecord;
            _initialized = true;
            return true;
        }

        /// <summary>
        /// Transfers ownership of an already committed record to a replacement
        /// prefab. The replacement must occupy the exact committed cell. The
        /// old bridge detaches without unregistering the shared record, so its
        /// subsequent OnDestroy cannot remove the replacement from the Board.
        /// </summary>
        public bool TransferCommittedRecordTo(PVZRuntimePlantLifecycleBridge replacement)
        {
            if (!_initialized || _adapter == null || _record == null ||
                replacement == null || ReferenceEquals(this, replacement))
                return false;

            PVZRuntimePlantAdapter adapter = _adapter;
            PVZRuntimePlantRecord record = _record;
            if (!replacement.BindCommittedRecord(adapter, record))
                return false;

            UnbindEntityLifecycle();
            _record = null;
            _adapter = null;
            _initialized = false;
            return true;
        }

        /// <summary>
        /// Connects the reconstructed PlantEntity lifecycle host to this
        /// registry bridge. The host is a port-side event source, not the
        /// unavailable original NewPVZ.PlantEntity class.
        /// </summary>
        public bool BindEntityLifecycle(PVZPlantEntityRuntimeHost entityHost)
        {
            if (!_initialized || _adapter == null || _record == null ||
                entityHost == null || _entityHost != null)
                return false;

            _entityHost = entityHost;
            entityHost.Moved += OnPlantMoved;
            entityHost.Removed += OnPlantRemoved;
            entityHost.StateChanged += OnEntityStateChanged;
            SyncEntityState(entityHost);
            return true;
        }

        private void OnEntityStateChanged(PVZPlantEntityRuntimeHost entityHost)
        {
            if (ReferenceEquals(entityHost, _entityHost))
                SyncEntityState(entityHost);
        }

        private void SyncEntityState(PVZPlantEntityRuntimeHost entityHost)
        {
            RefreshPlacementState(
                false, entityHost.IsDead, entityHost.IsOffGround,
                entityHost.IsBeingGrabbed, entityHost.NativeState80,
                entityHost.NativeState81, entityHost.NativeState82,
                entityHost.HasHealthComponent, entityHost.CurrentHealth,
                entityHost.MaxHealth);
        }

        private void UnbindEntityLifecycle()
        {
            if (_entityHost == null)
                return;
            _entityHost.Moved -= OnPlantMoved;
            _entityHost.Removed -= OnPlantRemoved;
            _entityHost.StateChanged -= OnEntityStateChanged;
            _entityHost = null;
        }

        /// <summary>
        /// Call after the plant's world position has changed. The adapter
        /// updates old/new Grid membership atomically from its data registry.
        /// </summary>
        public bool NotifyMoved()
        {
            return _initialized && _adapter != null && _record != null &&
                   _adapter.TryMove(_record, transform.position);
        }

        /// <summary>
        /// Event-compatible entry point for PlantEntity.Moved (Action<Vector3>).
        /// The native event argument is an offset; the current Transform position
        /// is authoritative for the port-side spatial adapter.
        /// </summary>
        public void OnPlantMoved(Vector3 movementOffset)
        {
            NotifyMoved();
        }

        /// <summary>
        /// Copies live placement flags and health into the evidence snapshot.
        /// The component that owns the original state/HealthComponent supplies
        /// these values; this bridge does not guess component layouts.
        /// </summary>
        public bool RefreshPlacementState(
            bool isUnityObjectNull,
            bool isDead,
            bool isOffGround,
            bool isBeingGrabbed,
            bool nativeState80,
            bool nativeState81,
            bool nativeState82,
            bool hasHealthComponent,
            float currentHealth,
            float maxHealth)
        {
            return _initialized && _adapter != null && _record != null &&
                   _adapter.RefreshPlacementState(
                       _record, isUnityObjectNull, isDead, isOffGround,
                       isBeingGrabbed, nativeState80, nativeState81, nativeState82,
                       hasHealthComponent, currentHealth, maxHealth);
        }

        /// <summary>
        /// Detaches this Unity component from a record without unregistering it.
        /// Used only when a higher-level transaction is rolling back ownership.
        /// </summary>
        public void DetachWithoutUnregister()
        {
            UnbindEntityLifecycle();
            _record = null;
            _adapter = null;
            _initialized = false;
        }

        /// <summary>
        /// Can be called from the reconstructed PlantEntity Removed event
        /// adapter. Safe to call more than once.
        /// </summary>
        public void NotifyRemoved()
        {
            UnbindEntityLifecycle();
            if (_adapter != null && _record != null)
                _adapter.Unregister(_record);

            _record = null;
            _adapter = null;
            _initialized = false;
        }

        /// <summary>
        /// Event-compatible entry point for PlantEntity.Removed
        /// (Action<PlantEntity>). The removed entity argument is not needed
        /// because this component already owns its registered record.
        /// </summary>
        public void OnPlantRemoved(object removedPlant)
        {
            NotifyRemoved();
        }

        private void OnDestroy()
        {
            NotifyRemoved();
        }
    }
}
