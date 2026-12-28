using System;
using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Explicit mapping from a recovered PlantType to the path argument used by
    /// ResourcesManager.LoadPlant(path, prefabSuffix, previewSuffix).
    /// Paths are intentionally not inferred from enum names.
    /// </summary>
    [Serializable]
    public sealed class PVZPlantPrefabResourceEntry
    {
        public int plantType;
        public string path;
        public string prefabSuffix = "prefab";
        public string previewSuffix = "preview";
    }

    /// <summary>
    /// Runtime resource map. Populate only with path values recovered from
    /// original call sites or verified serialized resource metadata.
    /// </summary>
    public sealed class PVZPlantPrefabResourceCatalog
    {
        private readonly Dictionary<int, PVZPlantPrefabResourceEntry> _entries =
            new Dictionary<int, PVZPlantPrefabResourceEntry>();

        public int Count { get { return _entries.Count; } }

        public PVZPlantPrefabResourceCatalog(IEnumerable<PVZPlantPrefabResourceEntry> entries)
        {
            if (entries == null)
                throw new ArgumentNullException("entries");

            foreach (PVZPlantPrefabResourceEntry entry in entries)
                Register(entry);
        }

        public void Register(PVZPlantPrefabResourceEntry entry)
        {
            if (entry == null)
                throw new ArgumentNullException("entry");
            if (entry.plantType < 0)
                throw new ArgumentOutOfRangeException("entry", "PlantType must be non-negative.");
            if (string.IsNullOrEmpty(entry.path))
                throw new ArgumentException("Resource path is required.", "entry");
            if (string.IsNullOrEmpty(entry.prefabSuffix) ||
                string.IsNullOrEmpty(entry.previewSuffix))
                throw new ArgumentException("Prefab and preview suffixes are required.", "entry");
            if (_entries.ContainsKey(entry.plantType))
                throw new ArgumentException("Duplicate PlantType resource mapping: " + entry.plantType);

            _entries.Add(entry.plantType, Copy(entry));
        }

        public bool TryGet(int plantType, out PVZPlantPrefabResourceEntry entry)
        {
            PVZPlantPrefabResourceEntry stored;
            if (!_entries.TryGetValue(plantType, out stored))
            {
                entry = null;
                return false;
            }

            // The catalog is a verified-resource boundary. Never expose its
            // mutable serialized entry instances to callers.
            entry = Copy(stored);
            return true;
        }

        private static PVZPlantPrefabResourceEntry Copy(
            PVZPlantPrefabResourceEntry source)
        {
            return new PVZPlantPrefabResourceEntry
            {
                plantType = source.plantType,
                path = source.path,
                prefabSuffix = source.prefabSuffix,
                previewSuffix = source.previewSuffix
            };
        }
    }

    /// <summary>
    /// Supplies a verified plant prefab. Kept separate from Resources lookup so
    /// the creation coordinator can be integration-tested with controlled
    /// runtime prefabs without inventing production resource paths.
    /// </summary>
    public interface IPVZPlantPrefabProvider
    {
        bool TryLoadPrefab(int plantType, out GameObject prefab, out string error);
    }

    /// <summary>
    /// Loads and instantiates plant resources using the exact key construction
    /// recovered from ResourcesManager.LoadPlant: path + suffix. This is a
    /// port-side factory; it does not claim original PlantEntity parity.
    /// </summary>
    public sealed class PVZPlantPrefabFactory : IPVZPlantPrefabProvider
    {
        private readonly PVZPlantPrefabResourceCatalog _catalog;

        public PVZPlantPrefabFactory(PVZPlantPrefabResourceCatalog catalog)
        {
            if (catalog == null)
                throw new ArgumentNullException("catalog");
            _catalog = catalog;
        }

        public bool TryLoadPrefab(int plantType, out GameObject prefab, out string error)
        {
            prefab = null;
            PVZPlantPrefabResourceEntry entry;
            if (!_catalog.TryGet(plantType, out entry))
            {
                error = "No verified prefab resource mapping for PlantType " + plantType + ".";
                return false;
            }

            string key = entry.path + entry.prefabSuffix;
            prefab = Resources.Load<GameObject>(key);
            if (prefab == null)
            {
                error = "Resources.Load<GameObject> returned null for key '" + key + "'.";
                return false;
            }

            error = null;
            return true;
        }

        public bool TryLoadPreview(int plantType, out GameObject preview, out string error)
        {
            preview = null;
            PVZPlantPrefabResourceEntry entry;
            if (!_catalog.TryGet(plantType, out entry))
            {
                error = "No verified preview resource mapping for PlantType " + plantType + ".";
                return false;
            }

            string key = entry.path + entry.previewSuffix;
            preview = Resources.Load<GameObject>(key);
            if (preview == null)
            {
                error = "Resources.Load<GameObject> returned null for key '" + key + "'.";
                return false;
            }

            error = null;
            return true;
        }

        /// <summary>
        /// Instantiates a mapped plant and registers its port-side lifecycle
        /// record. On any registration/binding failure the new object is
        /// destroyed and no live object is returned to the caller.
        /// </summary>
        public bool TryInstantiateRegistered(
            int plantType,
            Vector3 worldPosition,
            Quaternion worldRotation,
            Transform parent,
            PVZRuntimePlantAdapter adapter,
            out GameObject instance,
            out string error)
        {
            instance = null;
            if (adapter == null)
            {
                error = "A runtime plant adapter is required.";
                return false;
            }

            GameObject prefab;
            if (!TryLoadPrefab(plantType, out prefab, out error))
                return false;

            GameObject stagingRoot = new GameObject("PVZPlantFactoryStaging");
            stagingRoot.SetActive(false);
            GameObject created = null;
            PVZRuntimePlantLifecycleBridge bridge = null;
            try
            {
                created = UnityEngine.Object.Instantiate(
                    prefab, worldPosition, worldRotation, stagingRoot.transform);

                PVZPlantEntityRuntimeHost entityHost =
                    created.GetComponent<PVZPlantEntityRuntimeHost>();
                if (entityHost == null)
                    entityHost = created.AddComponent<PVZPlantEntityRuntimeHost>();

                if (!entityHost.SetPlantType(plantType))
                {
                    UnityEngine.Object.Destroy(created);
                    error = "Plant entity host rejected the requested PlantType.";
                    return false;
                }

                bridge = created.GetComponent<PVZRuntimePlantLifecycleBridge>();
                if (bridge == null)
                    bridge = created.AddComponent<PVZRuntimePlantLifecycleBridge>();

                if (!bridge.Initialize(adapter, plantType) ||
                    !entityHost.SetGridPosition(
                        bridge.Record.Handle.Column, bridge.Record.Handle.Row) ||
                    !bridge.BindEntityLifecycle(entityHost))
                {
                    bridge.NotifyRemoved();
                    UnityEngine.Object.Destroy(created);
                    error = "Plant instance was created, but runtime registration or lifecycle binding failed.";
                    return false;
                }

                created.transform.SetParent(parent, true);
                UnityEngine.Object.Destroy(stagingRoot);
                stagingRoot = null;
                instance = created;
                error = null;
                return true;
            }
            catch (Exception exception)
            {
                if (bridge != null)
                    bridge.NotifyRemoved();
                if (created != null)
                    UnityEngine.Object.Destroy(created);
                error = "Plant instance creation failed: " + exception.Message;
                return false;
            }
            finally
            {
                if (stagingRoot != null)
                    UnityEngine.Object.Destroy(stagingRoot);
            }
        }
    }
}
