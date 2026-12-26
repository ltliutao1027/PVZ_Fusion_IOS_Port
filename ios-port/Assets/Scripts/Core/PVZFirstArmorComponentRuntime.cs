using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    [DisallowMultipleComponent]
    public sealed class PVZFirstArmorComponentRuntime : PVZArmorComponentRuntime
    {
        [SerializeField] private string coveredRendererPath;
        private SpriteRenderer _coveredRenderer;

        public string CoveredRendererPath
        {
            get { return coveredRendererPath; }
            set { coveredRendererPath = value; RefreshVisualBinding(); }
        }

        protected override void Awake()
        {
            base.Awake();
            RefreshVisualBinding();
        }

        public bool RefreshVisualBinding()
        {
            _coveredRenderer = null;
            if (Entity == null || string.IsNullOrEmpty(coveredRendererPath))
                return false;
            Transform target = Entity.transform.Find(coveredRendererPath);
            if (target == null) return false;
            _coveredRenderer = target.GetComponent<SpriteRenderer>();
            if (_coveredRenderer == null) return false;
            _coveredRenderer.enabled = Health <= 0f;
            return true;
        }

        protected override void OnBroken()
        {
            if (_coveredRenderer == null) RefreshVisualBinding();
            if (_coveredRenderer != null) _coveredRenderer.enabled = true;
        }
    }
}