using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    [DisallowMultipleComponent]
    public sealed class PVZSecondArmorComponentRuntime : PVZArmorComponentRuntime
    {
        [SerializeField] private string[] holdingArmPaths = new string[0];
        [SerializeField] private string[] normalArmPaths = new string[0];

        public string[] HoldingArmPaths
        {
            get { return holdingArmPaths; }
            set { holdingArmPaths = value ?? new string[0]; }
        }

        public string[] NormalArmPaths
        {
            get { return normalArmPaths; }
            set { normalArmPaths = value ?? new string[0]; }
        }

        protected override void OnBroken()
        {
            SetRenderersEnabled(holdingArmPaths, false);
            SetRenderersEnabled(normalArmPaths, true);
        }

        private void SetRenderersEnabled(string[] paths, bool enabled)
        {
            if (Entity == null || paths == null) return;
            for (int i = 0; i < paths.Length; i++)
            {
                if (string.IsNullOrEmpty(paths[i])) continue;
                Transform target = Entity.transform.Find(paths[i]);
                if (target == null) continue;
                Renderer[] renderers = target.GetComponents<Renderer>();
                for (int j = 0; j < renderers.Length; j++)
                {
                    if (renderers[j] != null) renderers[j].enabled = enabled;
                }
            }
        }
    }
}