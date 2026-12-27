using UnityEngine;
using PVZFusion.IOSPort.Data;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Scene component that loads the recovered fusion recipe table before
    /// gameplay systems consume it. Assign a TextAsset to override the
    /// Resources/PVZFusionRecipes.json default.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZFusionRecipeRuntime : MonoBehaviour
    {
        [SerializeField] private TextAsset recipeSource;

        public PVZFusionRecipeDatabase Database { get; private set; }
        public bool IsInitialized { get { return Database != null; } }

        private void Awake()
        {
            string error;
            if (!Initialize(out error))
            {
                Debug.LogError("[PVZ iOS] Fusion recipes failed to initialize: " + error, this);
                enabled = false;
            }
        }

        /// <summary>
        /// Explicit entry point for bootstrap code and EditMode tests.
        /// Safe to call once; a second call returns the existing database.
        /// </summary>
        public bool Initialize(out string error)
        {
            if (Database != null)
            {
                error = null;
                return true;
            }

            TextAsset source = recipeSource != null
                ? recipeSource
                : Resources.Load<TextAsset>("PVZFusionRecipes");

            PVZFusionRecipeConfig config;
            if (!PVZJsonConfigLoader.TryLoadFusionRecipes(source, out config, out error))
                return false;

            try
            {
                Database = new PVZFusionRecipeDatabase(config);
            }
            catch (System.Exception exception)
            {
                error = "Fusion recipe database initialization failed: " + exception.Message;
                Database = null;
                return false;
            }

            error = null;
            return true;
        }

        private void OnDestroy()
        {
            Database = null;
        }
    }
}
