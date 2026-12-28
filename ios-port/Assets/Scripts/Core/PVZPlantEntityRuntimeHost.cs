using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Plant-specific lifecycle adapter layered over the shared GameEntity host.
    /// This remains a port-side reconstruction, not the original PlantEntity.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZPlantEntityRuntimeHost : PVZGameEntityRuntimeHost
    {
        public event Action<Vector3> Moved;
        public event Action<PVZPlantEntityRuntimeHost> Removed;
        public event Action<PVZPlantEntityRuntimeHost> StateChanged;
        public event Action<PVZPlantEntityRuntimeHost> Died;

        public bool IsAsleep { get; private set; }
        public bool IsWakingUp { get; private set; }
        public bool IsBeingGrabbed { get; private set; }
        public bool IsOffGround { get; private set; }
        public bool NativeState80 { get; private set; }
        public bool NativeState81 { get; private set; }
        public bool NativeState82 { get; private set; }

        private bool _deathNotified;
        private int _plantType = -1;

        /// <summary>Explicit NewPVZ PlantType supplied by the prefab/data adapter; -1 means unknown.</summary>
        public int PlantType { get { return _plantType; } }

        public bool SetPlantType(int plantType)
        {
            if (IsRemoved || plantType < 0) return false;
            _plantType = plantType;
            return true;
        }

        /// <summary>
        /// Copies only explicitly recovered plant runtime fields into a staged
        /// replacement entity. This is not a clone of native CreateResolvedPlant:
        /// component instances, animation state, prefab data and unknown native
        /// bytes are intentionally not guessed or copied.
        /// </summary>
        public bool TryCopyResolvedRuntimeSnapshotTo(PVZPlantEntityRuntimeHost target)
        {
            return TryCopyResolvedRuntimeSnapshotTo(
                target, PlantType, TheColumn, TheRow);
        }

        /// <summary>
        /// Copies recovered state while retaining the resolved fusion type and
        /// destination cell selected by placement analysis. The source type and
        /// source coordinates must not overwrite those resolved values.
        /// </summary>
        public bool TryCopyResolvedRuntimeSnapshotTo(
            PVZPlantEntityRuntimeHost target,
            int resolvedPlantType,
            int destinationColumn,
            int destinationRow)
        {
            if (target == null || target == this || IsRemoved || IsDead ||
                target.IsRemoved || target.IsDead ||
                (Board != null && target.Board != null && target.Board != Board) ||
                resolvedPlantType < 0 || destinationColumn < 0 ||
                destinationRow < 0 || target.IsBeingGrabbed)
                return false;

            if (!IsFinite(CurrentHealth) || !IsFinite(MaxHealth) ||
                CurrentHealth < 0f || MaxHealth < 0f ||
                (HasHealthComponent && (MaxHealth <= 0f || CurrentHealth > MaxHealth)))
                return false;

            if (!target.SetPlantType(resolvedPlantType))
                return false;

            if (Board != null)
                target.Board = Board;
            if (!target.SetGridPosition(destinationColumn, destinationRow))
                return false;

            return target.SetRuntimeState(
                IsAsleep, IsWakingUp, false, IsOffGround,
                NativeState80, NativeState81, NativeState82,
                HasHealthComponent, CurrentHealth, MaxHealth);
        }

        public override bool SetHealthSnapshot(bool hasHealthComponent, float currentHealth, float maxHealth)
        {
            if (!base.SetHealthSnapshot(hasHealthComponent, currentHealth, maxHealth))
                return false;
            PublishStateChanged();
            return true;
        }

        private void PublishStateChanged()
        {
            DispatchCallbacks(StateChanged, this);
        }

        public void NotifyMoved(Vector3 movementOffset)
        {
            if (IsRemoved)
                return;
            DispatchCallbacks(Moved, movementOffset);
        }

        // One faulty observer must not prevent later lifecycle observers (in
        // particular the registry bridge) from receiving the same transition.
        private void DispatchCallbacks<T>(Action<T> callbacks, T argument)
        {
            if (callbacks == null)
                return;
            Delegate[] invocationList = callbacks.GetInvocationList();
            for (int i = 0; i < invocationList.Length; i++)
            {
                try
                {
                    ((Action<T>)invocationList[i])(argument);
                }
                catch (Exception exception)
                {
                    Debug.LogException(exception, this);
                }
            }
        }

        public bool SetBeingGrabbed(bool value)
        {
            if (IsRemoved || IsDead || (value && IsBeingGrabbed))
                return false;
            IsBeingGrabbed = value;
            // NativeState80..82 are separately recovered raw fields; do not
            // alias the grab flag to an unverified byte offset.
            PublishStateChanged();
            return true;
        }

        public bool SetRuntimeState(
            bool isAsleep,
            bool isWakingUp,
            bool isBeingGrabbed,
            bool isOffGround,
            bool nativeState80,
            bool nativeState81,
            bool nativeState82,
            bool hasHealthComponent,
            float currentHealth,
            float maxHealth)
        {
            if (IsRemoved || !IsFinite(currentHealth) || !IsFinite(maxHealth) ||
                currentHealth < 0f || maxHealth < 0f ||
                (hasHealthComponent && (maxHealth <= 0f || currentHealth > maxHealth)))
                return false;

            IsAsleep = isAsleep;
            IsWakingUp = isWakingUp;
            IsBeingGrabbed = isBeingGrabbed;
            IsOffGround = isOffGround;
            NativeState80 = nativeState80;
            NativeState81 = nativeState81;
            NativeState82 = nativeState82;
            return SetHealthSnapshot(hasHealthComponent, currentHealth, maxHealth);
        }

        public override bool NotifyDeath()
        {
            if (IsRemoved || _deathNotified || IsDead)
                return false;

            IsDead = true;
            _deathNotified = true;
            DispatchRemoved();

            Action<PVZPlantEntityRuntimeHost> died = Died;
            Died = null;
            DispatchCallbacks(died, this);
            try
            {
                DispatchEntityDied();
            }
            catch (Exception exception)
            {
                Debug.LogException(exception, this);
            }
            return true;
        }

        public override bool NotifyRemoved()
        {
            if (IsRemoved)
                return false;
            DispatchRemoved();
            return true;
        }

        private void DispatchRemoved()
        {
            if (!MarkRemoved())
                return;

            Action<PVZPlantEntityRuntimeHost> callback = Removed;
            Removed = null;
            Moved = null;
            StateChanged = null;
            DispatchCallbacks(callback, this);
            try
            {
                DispatchEntityRemoved();
            }
            catch (Exception exception)
            {
                Debug.LogException(exception, this);
            }
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }

        protected override void OnDestroy()
        {
            NotifyRemoved();
        }
    }
}
