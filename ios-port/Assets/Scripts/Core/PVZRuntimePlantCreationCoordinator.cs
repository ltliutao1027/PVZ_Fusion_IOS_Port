using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Coordinates a validated placement with real Unity prefab creation.
    /// Prefab loading and object construction happen before Board mutation;
    /// if post-commit binding fails, the adapter restores the prior record.
    /// Sun, seed inventory, animation, and native PlantEntity behavior remain
    /// separate gameplay responsibilities.
    /// </summary>
    public sealed class PVZRuntimePlantCreationCoordinator
    {
        private readonly PVZPlantPrefabFactory _prefabFactory;
        private readonly PVZRuntimePlantAdapter _adapter;

        public PVZRuntimePlantCreationCoordinator(
            PVZPlantPrefabFactory prefabFactory,
            PVZRuntimePlantAdapter adapter)
        {
            if (prefabFactory == null)
                throw new System.ArgumentNullException("prefabFactory");
            if (adapter == null)
                throw new System.ArgumentNullException("adapter");
            _prefabFactory = prefabFactory;
            _adapter = adapter;
        }

        public bool TryCommitAndInstantiate(
            Vector3 worldPosition,
            Quaternion worldRotation,
            Transform parent,
            PVZGridPlacementResult analysis,
            PVZRuntimePlantLifecycleBridge replacedBridge,
            out GameObject instance,
            out string error)
        {
            instance = null;
            if (analysis == null)
            {
                error = "Placement analysis is required.";
                return false;
            }

            bool hasReplacement = analysis.FusionTarget != null ||
                                  analysis.RepairTarget != null;
            if (hasReplacement &&
                (replacedBridge == null || replacedBridge.Record == null))
            {
                error = "A live bridge for the replacement target is required.";
                return false;
            }
            if (!hasReplacement && replacedBridge != null)
            {
                error = "A replacement bridge was supplied for an empty-cell placement.";
                return false;
            }

            PVZRuntimePlantRecord previousRecord =
                replacedBridge == null ? null : replacedBridge.Record;

            // Resolve the resource before committing Board/Grid membership.
            GameObject prefab;
            if (!_prefabFactory.TryLoadPrefab(
                analysis.ResolvedPlantType, out prefab, out error))
                return false;

            GameObject created = null;
            try
            {
                created = Object.Instantiate(
                    prefab, worldPosition, worldRotation, parent);

                PVZPlantEntityRuntimeHost entityHost =
                    created.GetComponent<PVZPlantEntityRuntimeHost>();
                if (entityHost == null)
                    entityHost = created.AddComponent<PVZPlantEntityRuntimeHost>();

                if (!entityHost.SetGridPosition(
                    analysis.AnalyzedColumn, analysis.AnalyzedRow))
                {
                    error = "New plant host rejected the analyzed Grid cell.";
                    Object.Destroy(created);
                    return false;
                }

                PVZRuntimePlantRecord committedRecord;
                if (!_adapter.TryCommitPlacement(
                    worldPosition, analysis, out committedRecord))
                {
                    error = "Placement analysis was stale, rejected, or could not be committed.";
                    Object.Destroy(created);
                    return false;
                }

                PVZRuntimePlantLifecycleBridge bridge =
                    created.GetComponent<PVZRuntimePlantLifecycleBridge>();
                if (bridge == null)
                    bridge = created.AddComponent<PVZRuntimePlantLifecycleBridge>();

                bool bound = bridge.BindCommittedRecord(_adapter, committedRecord) &&
                             bridge.BindEntityLifecycle(entityHost);
                if (!bound)
                {
                    bridge.DetachWithoutUnregister();
                    bool rolledBack = _adapter.TryRollbackCommittedPlacement(
                        committedRecord, previousRecord);
                    Object.Destroy(created);
                    error = rolledBack
                        ? "Runtime lifecycle binding failed; Board/Grid commit was rolled back."
                        : "Runtime lifecycle binding failed and Board/Grid rollback also failed.";
                    return false;
                }

                // The old bridge now refers to a stale record which the adapter
                // already replaced. NotifyRemoved is safe: Unregister returns false
                // for that stale record and cannot remove the new plant.
                if (replacedBridge != null)
                {
                    replacedBridge.NotifyRemoved();
                    Object.Destroy(replacedBridge.gameObject);
                }

                instance = created;
                error = null;
                return true;
            }
            catch (System.Exception exception)
            {
                if (created != null)
                    Object.Destroy(created);
                error = "Plant creation failed: " + exception.Message;
                return false;
            }
        }
    }
}
