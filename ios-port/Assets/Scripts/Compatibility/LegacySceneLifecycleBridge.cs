using System;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PVZFusion.IOSPort
{
    /// <summary>
    /// Recreates the verified shape of the Android legacy-to-new-scene bridge.
    /// Reflection names remain configurable because their exact native string
    /// operands have not yet been conclusively resolved.
    /// </summary>
    public static class LegacySceneLifecycleBridge
    {
        private const string LegacyScenePath = "Assets/Scenes/Main.unity";
        private const string NewScenePath = "Assets/ANewPVZ/NewPVZ.unity";

        // Confirm these against the original metadata before shipping.
        private const string LegacyAppTypeName = "GameAPP";
        private const string LegacySingletonFieldName = "Instance";
        private const string SaveComponentTypeName = "SaveInfo";
        private const string SaveMethodName = "SavePlayerData";

        private static bool _registered;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void RegisterSceneLoaded()
        {
            if (_registered)
                SceneManager.sceneLoaded -= OnSceneLoaded;

            SceneManager.sceneLoaded += OnSceneLoaded;
            _registered = true;
        }

        private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
        {
            // Match the statically observed gate: only Single loads are bound.
            if (mode != LoadSceneMode.Single)
                return;

            if (!string.Equals(scene.path, NewScenePath, StringComparison.Ordinal))
                return;

            BindLegacyApp(scene);
        }

        private static void BindLegacyApp(Scene destinationScene)
        {
            Type appType = FindType(LegacyAppTypeName);
            if (appType == null)
            {
                Debug.LogError("[PVZ iOS] Legacy app type not found: " + LegacyAppTypeName);
                return;
            }

            FieldInfo singletonField = appType.GetField(
                LegacySingletonFieldName,
                BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);

            if (singletonField == null)
            {
                Debug.LogError("[PVZ iOS] Singleton field not found: " + LegacySingletonFieldName);
                return;
            }

            object singleton = singletonField.GetValue(null);
            Component legacyComponent = singleton as Component;
            if (legacyComponent == null)
            {
                Debug.LogError("[PVZ iOS] Legacy singleton is not a Unity Component.");
                return;
            }

            GameObject legacyObject = legacyComponent.gameObject;
            if (legacyObject.scene != destinationScene)
                SceneManager.MoveGameObjectToScene(legacyObject, destinationScene);

            Type saveType = FindType(SaveComponentTypeName);
            if (saveType == null || !typeof(Component).IsAssignableFrom(saveType))
            {
                Debug.LogError("[PVZ iOS] Save component type is missing or is not a Component: " + SaveComponentTypeName);
                return;
            }

            Component saveComponent = legacyObject.GetComponent(saveType);
            if (saveComponent == null)
            {
                Debug.LogError("[PVZ iOS] Save component not found on legacy GameObject.");
                return;
            }

            MethodInfo saveMethod = saveType.GetMethod(
                SaveMethodName,
                BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance,
                null,
                Type.EmptyTypes,
                null);

            if (saveMethod == null || saveMethod.ReturnType != typeof(void))
            {
                Debug.LogError("[PVZ iOS] Compatible parameterless void save method not found: " + SaveMethodName);
                return;
            }

            Action saveAction;
            try
            {
                saveAction = (Action)Delegate.CreateDelegate(typeof(Action), saveComponent, saveMethod, false);
            }
            catch (Exception exception)
            {
                Debug.LogException(exception);
                return;
            }

            if (saveAction == null)
            {
                Debug.LogError("[PVZ iOS] Could not bind save callback.");
                return;
            }

            LegacySceneLifetimeHost host = legacyObject.GetComponent<LegacySceneLifetimeHost>();
            if (host == null)
                host = legacyObject.AddComponent<LegacySceneLifetimeHost>();

            host.Configure(saveAction);
            Debug.Log("[PVZ iOS] Legacy scene binding completed.");
        }

        private static Type FindType(string shortOrFullName)
        {
            foreach (Assembly assembly in AppDomain.CurrentDomain.GetAssemblies())
            {
                Type exact = assembly.GetType(shortOrFullName, false);
                if (exact != null)
                    return exact;

                try
                {
                    Type match = assembly.GetTypes().FirstOrDefault(
                        type => string.Equals(type.Name, shortOrFullName, StringComparison.Ordinal));
                    if (match != null)
                        return match;
                }
                catch (ReflectionTypeLoadException exception)
                {
                    Type match = exception.Types.FirstOrDefault(
                        type => type != null &&
                                string.Equals(type.Name, shortOrFullName, StringComparison.Ordinal));
                    if (match != null)
                        return match;
                }
            }

            return null;
        }
    }
}
