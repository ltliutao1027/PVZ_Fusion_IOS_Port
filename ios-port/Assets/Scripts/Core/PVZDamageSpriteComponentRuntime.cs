using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    [Serializable]
    public struct PVZDamageSpriteStageRuntime
    {
        [Range(0f, 1f)] public float MaxHealthRatio;
        public Sprite Sprite;
        // Kept as a Component reference because the native Particle type is
        // not yet reconstructed; this is not a Unity ParticleSystem substitute.
        public Component Particle;
        public Vector2 ParticleOffset;
    }

    /// <summary>
    /// Port-side DamageSprite adapter. Reconstructs renderer binding, health
    /// refresh, ordered threshold selection and native non-strict tolerance.
    /// Native Particle prefab spawning remains a separate integration point.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZDamageSpriteComponentRuntime : PVZEntityComponentRuntime
    {
        [SerializeField] private Transform _visualRoot;
        [SerializeField] private string _rendererPath;
        [SerializeField] private bool _useEntityHealth = true;
        [SerializeField] private bool _strictThresholds;
        [SerializeField] private Sprite _intactSprite;
        [SerializeField] private PVZDamageSpriteStageRuntime[] _stages =
            new PVZDamageSpriteStageRuntime[0];

        private SpriteRenderer _targetRenderer;
        private PVZHealthComponentRuntime _health;
        private float _currentThreshold;

        public Transform VisualRoot { get { return _visualRoot; } set { _visualRoot = value; } }
        public string RendererPath { get { return _rendererPath; } set { _rendererPath = value; } }
        public bool UseEntityHealth { get { return _useEntityHealth; } set { _useEntityHealth = value; } }
        public bool StrictThresholds { get { return _strictThresholds; } set { _strictThresholds = value; } }
        public Sprite IntactSprite { get { return _intactSprite; } set { _intactSprite = value; } }
        public PVZDamageSpriteStageRuntime[] Stages
        {
            get { return _stages; }
            set { _stages = value ?? new PVZDamageSpriteStageRuntime[0]; }
        }
        public SpriteRenderer TargetRenderer { get { return _targetRenderer; } }
        public float CurrentThreshold { get { return _currentThreshold; } }

        private void Awake()
        {
            if (Entity == null)
            {
                PVZGameEntityRuntimeHost host = GetComponent<PVZGameEntityRuntimeHost>();
                if (host != null) host.AttachComponent(this);
            }
            if (_visualRoot == null) _visualRoot = transform;
            RefreshVisualBinding();
            if (_useEntityHealth)
            {
                RefreshHealthBinding();
                RefreshFromEntityHealth();
            }
            else if (_targetRenderer != null)
            {
                _targetRenderer.sprite = _intactSprite;
            }
        }

        public bool RefreshVisualBinding()
        {
            if (_visualRoot == null || string.IsNullOrEmpty(_rendererPath))
            {
                _targetRenderer = null;
                return false;
            }
            Transform target = _visualRoot.Find(_rendererPath);
            _targetRenderer = target != null ? target.GetComponent<SpriteRenderer>() : null;
            return _targetRenderer != null;
        }

        public bool RefreshHealthBinding()
        {
            if (_health != null) _health.Changed -= OnHealthChanged;
            _health = Entity != null
                ? Entity.GetEntityComponent<PVZHealthComponentRuntime>()
                : null;
            if (_health == null) return false;
            _health.Changed += OnHealthChanged;
            return true;
        }

        public bool RefreshFromEntityHealth()
        {
            if (!_useEntityHealth || _health == null || _targetRenderer == null ||
                _health.MaxHealth <= 0f)
                return false;
            return ApplyHealth(_health.CurrentHealth, _health.MaxHealth, Time.deltaTime);
        }

        public bool ApplyHealth(float currentHealth, float maxHealth, float deltaTime)
        {
            if (!IsFinite(currentHealth) || !IsFinite(maxHealth) ||
                !IsFinite(deltaTime) || maxHealth <= 0f || _targetRenderer == null)
                return false;

            float ratio = currentHealth / maxHealth;
            float candidateThreshold = float.PositiveInfinity;
            Sprite candidateSprite = _intactSprite;
            bool found = false;

            if (_stages != null)
            {
                for (int i = 0; i < _stages.Length; i++)
                {
                    PVZDamageSpriteStageRuntime stage = _stages[i];
                    if (!IsFinite(stage.MaxHealthRatio)) continue;
                    float threshold = stage.MaxHealthRatio;
                    bool qualifies = ratio < threshold;
                    if (!_strictThresholds)
                    {
                        float tolerance = Mathf.Max(
                            Mathf.Max(Mathf.Abs(ratio), Mathf.Abs(threshold)) * 0.000001f,
                            Mathf.Max(0f, deltaTime) * 8f);
                        qualifies |= Mathf.Abs(threshold - ratio) < tolerance;
                    }
                    if (qualifies && threshold <= candidateThreshold)
                    {
                        candidateThreshold = threshold;
                        candidateSprite = stage.Sprite;
                        found = true;
                    }
                }
            }

            _currentThreshold = candidateThreshold;
            _targetRenderer.sprite = found ? candidateSprite : _intactSprite;
            // The native particle branch is intentionally not emulated here:
            // it clones a NewPVZ.Particle component and registers it with the
            // board/row particle manager, not merely a Unity ParticleSystem.
            return true;
        }

        private void OnHealthChanged()
        {
            RefreshFromEntityHealth();
        }

        protected override void OnAttached()
        {
            if (_visualRoot == null) _visualRoot = transform;
            RefreshVisualBinding();
            if (_useEntityHealth)
            {
                RefreshHealthBinding();
                RefreshFromEntityHealth();
            }
            else if (_targetRenderer != null)
            {
                _targetRenderer.sprite = _intactSprite;
            }
        }

        protected override void OnDetached()
        {
            if (_health != null) _health.Changed -= OnHealthChanged;
            _health = null;
        }

        protected override void OnDestroy()
        {
            if (_health != null) _health.Changed -= OnHealthChanged;
            _health = null;
            base.OnDestroy();
        }

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }
    }
}
