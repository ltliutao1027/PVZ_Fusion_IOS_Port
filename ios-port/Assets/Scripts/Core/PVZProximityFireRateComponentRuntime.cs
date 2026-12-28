using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Reconstructs ProximityFireRateComponent target selection and cooldown
    /// interpolation. Native global minimum interval must be injected from a
    /// verified profile; no guessed default is provided.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZProximityFireRateComponentRuntime : PVZEntityComponentRuntime
    {
        [SerializeField] private float accelerationStartCells;
        [SerializeField] private float fullSpeedCells;
        [SerializeField] private float fastestInterval;
        [SerializeField] private float nativeGlobalMinimumInterval;
        [SerializeField] private bool hasNativeGlobalMinimumInterval;
        [SerializeField] private PVZZombieEntityRuntimeHost target;

        public PVZZombieEntityRuntimeHost Target { get { return target; } }
        public bool HasNativeGlobalMinimumInterval { get { return hasNativeGlobalMinimumInterval; } }

        public bool Configure(float accelerationStart, float fullSpeed, float fastest,
            float globalMinimumInterval)
        {
            if (!Finite(accelerationStart) || !Finite(fullSpeed) || !Finite(fastest) ||
                !Finite(globalMinimumInterval) || accelerationStart < 0f ||
                fullSpeed < 0f || fastest < 0f || globalMinimumInterval < 0f)
                return false;
            accelerationStartCells = accelerationStart;
            fullSpeedCells = fullSpeed;
            fastestInterval = fastest;
            nativeGlobalMinimumInterval = globalMinimumInterval;
            hasNativeGlobalMinimumInterval = true;
            return true;
        }

        public PVZZombieEntityRuntimeHost FindNearestForwardTarget()
        {
            target = null;
            if (Entity == null || Entity.IsRemoved || !Entity.isActiveAndEnabled ||
                Entity.Board == null)
                return null;

            var candidates = Entity.Board.ZombieEntities;
            float bestDelta = float.PositiveInfinity;
            float ownerX = Entity.transform.position.x;
            for (int i = 0; i < candidates.Count; i++)
            {
                PVZZombieEntityRuntimeHost candidate = candidates[i];
                if (candidate == null || candidate == Entity ||
                    candidate.IsRemoved || candidate.IsDead ||
                    !candidate.isActiveAndEnabled || candidate.Board != Entity.Board ||
                    candidate.Team == Entity.Team || candidate.TheRow != Entity.TheRow)
                    continue;

                float delta = candidate.transform.position.x - ownerX;
                if (delta < 0f || delta >= bestDelta)
                    continue;

                bestDelta = delta;
                target = candidate;
            }
            return target;
        }

        /// <summary>Returns native cooldown multiplier; returns 1 when inputs/target are ineligible.</summary>
        public float GetCooldownRate(float baseInterval, float horizontalCellWidth)
        {
            if (!Finite(baseInterval) || baseInterval <= 0f ||
                !Finite(horizontalCellWidth) || horizontalCellWidth <= 0f ||
                !hasNativeGlobalMinimumInterval || !Finite(nativeGlobalMinimumInterval))
                return 1f;

            PVZZombieEntityRuntimeHost selected = FindNearestForwardTarget();
            if (selected == null)
                return 1f;

            float distanceCells = (selected.transform.position.x - Entity.transform.position.x) /
                                  horizontalCellWidth;
            float fraction = 0f;
            if (fullSpeedCells != accelerationStartCells)
            {
                fraction = (distanceCells - accelerationStartCells) /
                           (fullSpeedCells - accelerationStartCells);
                fraction = Mathf.Clamp01(fraction);
            }

            float minimum = Mathf.Max(fastestInterval, nativeGlobalMinimumInterval);
            float fastestBounded = Mathf.Min(baseInterval, minimum);
            float effectiveInterval = fastestBounded +
                fraction * (baseInterval - fastestBounded);
            if (!Finite(effectiveInterval) || effectiveInterval <= 0f)
                return 1f;
            return baseInterval / effectiveInterval;
        }

        public void ClearTarget()
        {
            target = null;
        }

        private static bool Finite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }
    }
}
