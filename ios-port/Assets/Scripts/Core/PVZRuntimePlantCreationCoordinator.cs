using UnityEngine;
using PVZFusion.IOSPort.Data;

namespace PVZFusion.IOSPort.Core
{
    public interface IPVZPlantLifecycleBinding
    {
        bool TryBind(
            PVZRuntimePlantLifecycleBridge bridge,
            PVZRuntimePlantAdapter adapter,
            PVZRuntimePlantRecord record,
            PVZPlantEntityRuntimeHost entityHost);
        void Detach(PVZRuntimePlantLifecycleBridge bridge);
    }

    public interface IPVZPlantRuntimeComponentProfileProvider
    {
        bool TryGetProfile(
            int plantType,
            out PVZPlantRuntimeComponentProfile profile,
            out string error);
    }

    internal sealed class PVZPlantLifecycleBinding : IPVZPlantLifecycleBinding
    {
        public bool TryBind(
            PVZRuntimePlantLifecycleBridge bridge,
            PVZRuntimePlantAdapter adapter,
            PVZRuntimePlantRecord record,
            PVZPlantEntityRuntimeHost entityHost)
        {
            return bridge.BindCommittedRecord(adapter, record) &&
                   bridge.BindEntityLifecycle(entityHost);
        }

        public void Detach(PVZRuntimePlantLifecycleBridge bridge)
        {
            bridge.DetachWithoutUnregister();
        }
    }

    /// <summary>
    /// Coordinates validated placement with Unity prefab creation. The prefab
    /// is staged before Board mutation; binding failures restore the prior
    /// registry record. Gameplay costs, animation, and native PlantEntity
    /// behavior remain caller-owned.
    /// </summary>
    public sealed class PVZRuntimePlantCreationCoordinator
    {
        private readonly IPVZPlantPrefabProvider _prefabFactory;
        private readonly PVZRuntimePlantAdapter _adapter;
        private readonly IPVZPlantLifecycleBinding _lifecycleBinding;
        private readonly IPVZPlantRuntimeComponentProfileProvider _componentProfiles;

        public PVZRuntimePlantCreationCoordinator(
            IPVZPlantPrefabProvider prefabFactory,
            PVZRuntimePlantAdapter adapter)
            : this(prefabFactory, adapter, new PVZPlantLifecycleBinding(), null)
        {
        }

        public PVZRuntimePlantCreationCoordinator(
            IPVZPlantPrefabProvider prefabFactory,
            PVZRuntimePlantAdapter adapter,
            IPVZPlantLifecycleBinding lifecycleBinding)
            : this(prefabFactory, adapter, lifecycleBinding, null)
        {
        }

        public PVZRuntimePlantCreationCoordinator(
            IPVZPlantPrefabProvider prefabFactory,
            PVZRuntimePlantAdapter adapter,
            IPVZPlantLifecycleBinding lifecycleBinding,
            IPVZPlantRuntimeComponentProfileProvider componentProfiles)
        {
            if (prefabFactory == null)
                throw new System.ArgumentNullException("prefabFactory");
            if (adapter == null)
                throw new System.ArgumentNullException("adapter");
            if (lifecycleBinding == null)
                throw new System.ArgumentNullException("lifecycleBinding");
            _prefabFactory = prefabFactory;
            _adapter = adapter;
            _lifecycleBinding = lifecycleBinding;
            _componentProfiles = componentProfiles;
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

            PVZGridPlacementOccupant replacementTarget =
                analysis.FusionTarget ?? analysis.RepairTarget;
            PVZRuntimePlantRecord previousRecord =
                replacedBridge == null ? null : replacedBridge.Record;

            if ((replacementTarget == null) != (previousRecord == null) ||
                (replacementTarget != null &&
                 !ReferenceEquals(replacementTarget, previousRecord.Placement)))
            {
                error = "The supplied old-plant bridge does not match the analyzed replacement target.";
                return false;
            }

            GameObject prefab;
            if (!_prefabFactory.TryLoadPrefab(
                analysis.ResolvedPlantType, out prefab, out error))
                return false;

            // An inactive staging root prevents active prefab scripts from
            // observing a half-committed plant during Awake/OnEnable.
            GameObject stagingRoot = new GameObject("PVZPlantCreationStaging");
            stagingRoot.SetActive(false);

            GameObject created = null;
            PVZRuntimePlantRecord committedRecord = null;
            PVZPlantEntityRuntimeHost entityHost = null;
            PVZRuntimePlantLifecycleBridge newBridge = null;
            bool oldBridgeReleased = false;

            try
            {
                // Stage the real object before touching Board/Grid membership.
                created = Object.Instantiate(
                    prefab, worldPosition, worldRotation, stagingRoot.transform);

                entityHost = created.GetComponent<PVZPlantEntityRuntimeHost>();
                if (entityHost == null)
                    entityHost = created.AddComponent<PVZPlantEntityRuntimeHost>();

                if (!entityHost.SetPlantType(analysis.ResolvedPlantType))
                {
                    error = "New plant host rejected the resolved PlantType.";
                    Object.Destroy(created);
                    return false;
                }

                if (!entityHost.SetGridPosition(
                    analysis.AnalyzedColumn, analysis.AnalyzedRow))
                {
                    error = "New plant host rejected the analyzed Grid cell.";
                    Object.Destroy(created);
                    return false;
                }

                PVZPlantEntityRuntimeHost replacedEntityHost =
                    replacedBridge == null ? null : replacedBridge.EntityHost;
                if (replacedEntityHost != null &&
                    !replacedEntityHost.TryCopyResolvedRuntimeSnapshotTo(
                        entityHost, analysis.ResolvedPlantType,
                        analysis.AnalyzedColumn, analysis.AnalyzedRow))
                {
                    error = "Recovered state could not be transferred to the staged replacement.";
                    Object.Destroy(created);
                    return false;
                }

                // Component profiles are optional until verified PlantDataAsset
                // mappings are recovered. When supplied, initialize while staged
                // and inactive, before committing Board/Grid membership.
                if (_componentProfiles != null)
                {
                    PVZPlantRuntimeComponentProfile profile;
                    if (!_componentProfiles.TryGetProfile(
                        analysis.ResolvedPlantType, out profile, out error))
                    {
                        Object.Destroy(created);
                        return false;
                    }
                    if (!PVZPlantRuntimeComponentInitializer.TryInitialize(
                        entityHost, profile, out error))
                    {
                        Object.Destroy(created);
                        return false;
                    }
                }

                if (!_adapter.TryCommitPlacement(
                    worldPosition, analysis, out committedRecord))
                {
                    error = "Placement analysis was stale, rejected, or could not be committed.";
                    Object.Destroy(created);
                    return false;
                }

                newBridge = created.GetComponent<PVZRuntimePlantLifecycleBridge>();
                if (newBridge == null)
                    newBridge = created.AddComponent<PVZRuntimePlantLifecycleBridge>();

                if (!_lifecycleBinding.TryBind(
                    newBridge, _adapter, committedRecord, entityHost))
                {
                    string cleanupError = null;
                    try
                    {
                        _lifecycleBinding.Detach(newBridge);
                    }
                    catch (System.Exception detachException)
                    {
                        cleanupError = " Lifecycle detach failed: " + detachException.Message;
                        Debug.LogException(detachException, newBridge);
                    }

                    bool rolledBack = false;
                    try
                    {
                        rolledBack = _adapter.TryRollbackCommittedPlacement(
                            committedRecord, previousRecord);
                    }
                    catch (System.Exception rollbackException)
                    {
                        cleanupError += " Rollback threw: " + rollbackException.Message;
                        Debug.LogException(rollbackException, this);
                    }

                    Object.Destroy(created);
                    error = (rolledBack
                        ? "Runtime lifecycle binding failed; Board/Grid commit was rolled back."
                        : "Runtime lifecycle binding failed and Board/Grid rollback also failed.") +
                        cleanupError;
                    return false;
                }

                // Publish only after the record and lifecycle are bound. Reparenting
                // out of the inactive staging root now permits Awake/OnEnable to run
                // against a fully committed Board/Grid record.
                created.transform.SetParent(parent, true);
                Object.Destroy(stagingRoot);
                stagingRoot = null;
                instance = created;
                error = null;

                if (replacedBridge != null)
                {
                    // The replacement record is already committed and published.
                    // Teardown of the superseded Unity object is post-commit cleanup:
                    // it must never send this transaction through rollback, because
                    // the old bridge may already have detached from its prior record.
                    oldBridgeReleased = true;
                    PVZPlantEntityRuntimeHost replacedEntityHost =
                        replacedBridge.EntityHost;
                    try
                    {
                        replacedBridge.NotifyRemoved();
                    }
                    catch (System.Exception exception)
                    {
                        Debug.LogException(exception, replacedBridge);
                    }

                    // Detach the old entity's own components and publish its
                    // Removed lifecycle now, rather than relying on Unity's
                    // deferred Destroy/OnDestroy timing.
                    if (replacedEntityHost != null)
                    {
                        try
                        {
                            replacedEntityHost.NotifyRemoved();
                        }
                        catch (System.Exception exception)
                        {
                            Debug.LogException(exception, replacedEntityHost);
                        }
                    }

                    try
                    {
                        Object.Destroy(replacedBridge.gameObject);
                    }
                    catch (System.Exception exception)
                    {
                        Debug.LogException(exception, replacedBridge);
                    }
                }

                return true;
            }
            catch (System.Exception exception)
            {
                if (committedRecord != null && !oldBridgeReleased)
                {
                    if (newBridge != null)
                    {
                        try
                        {
                            _lifecycleBinding.Detach(newBridge);
                        }
                        catch (System.Exception detachException)
                        {
                            Debug.LogException(detachException, newBridge);
                        }
                    }

                    try
                    {
                        _adapter.TryRollbackCommittedPlacement(
                            committedRecord, previousRecord);
                    }
                    catch (System.Exception rollbackException)
                    {
                        Debug.LogException(rollbackException, this);
                    }
                }

                instance = null;
                if (created != null)
                    Object.Destroy(created);
                error = "Plant creation failed: " + exception.Message;
                return false;
            }
            finally
            {
                if (stagingRoot != null)
                    Object.Destroy(stagingRoot);
            }
        }
    }
}
