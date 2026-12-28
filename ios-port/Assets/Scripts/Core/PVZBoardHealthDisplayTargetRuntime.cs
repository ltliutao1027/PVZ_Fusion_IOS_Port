using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Adapter for one native BoardHealthDisplay.Target. The native teardown
    /// removes Changed listeners from health/armor/shield and Moved from plants,
    /// then hides the plant view and deactivates zombie text.
    /// </summary>
    public interface IPVZPlantHealthViewRuntime
    {
        void Hide();
    }

    [DisallowMultipleComponent]
    public sealed class PVZBoardHealthDisplayTargetRuntime : MonoBehaviour, IPVZBoardHealthDisplayTargetRuntime
    {
        [SerializeField] private MonoBehaviour plantViewAdapter;
        [SerializeField] private GameObject zombieText;

        private PVZHealthComponentRuntime _health;
        private PVZFirstArmorComponentRuntime _armor;
        private PVZSecondArmorComponentRuntime _shield;
        private PVZPlantEntityRuntimeHost _plant;
        private IPVZPlantHealthViewRuntime _plantView;
        private bool _registered;

        public event Action RefreshRequested;
        public bool IsRegistered { get { return _registered; } }

        /// <summary>
        /// Reads the native six-value zombie/non-plant display snapshot.
        /// A missing armor or shield contributes a zero current/max pair.
        /// </summary>
        public bool TryGetHealthSnapshot(out PVZBoardHealthDisplayHealthSnapshot snapshot)
        {
            snapshot = default(PVZBoardHealthDisplayHealthSnapshot);
            if (!_registered || _health == null) return false;

            snapshot = new PVZBoardHealthDisplayHealthSnapshot(
                _health.CurrentHealth,
                _health.MaxHealth,
                _armor != null ? _armor.Health : 0f,
                _armor != null ? _armor.MaxHealth : 0f,
                _shield != null ? _shield.Health : 0f,
                _shield != null ? _shield.MaxHealth : 0f);
            return true;
        }

        public bool Bind(
            PVZHealthComponentRuntime health,
            PVZFirstArmorComponentRuntime armor,
            PVZSecondArmorComponentRuntime shield,
            PVZPlantEntityRuntimeHost plant,
            MonoBehaviour viewAdapter,
            GameObject textObject)
        {
            if (_registered || health == null) return false;
            _health = health;
            _armor = armor;
            _shield = shield;
            _plant = plant;
            plantViewAdapter = viewAdapter;
            zombieText = textObject;
            _plantView = plantViewAdapter as IPVZPlantHealthViewRuntime;
            if (plantViewAdapter != null && _plantView == null)
            {
                _health = null;
                _armor = null;
                _shield = null;
                _plant = null;
                plantViewAdapter = null;
                zombieText = null;
                return false;
            }

            _health.Changed += OnSourceChanged;
            if (_armor != null) _armor.Changed += OnSourceChanged;
            if (_shield != null) _shield.Changed += OnSourceChanged;
            if (_plant != null) _plant.Moved += OnPlantMoved;
            _registered = true;
            return true;
        }

        public void Detach()
        {
            if (!_registered) return;
            _registered = false;

            if (_health != null) _health.Changed -= OnSourceChanged;
            if (_armor != null) _armor.Changed -= OnSourceChanged;
            if (_shield != null) _shield.Changed -= OnSourceChanged;
            if (_plant != null) _plant.Moved -= OnPlantMoved;
        }

        public void Hide()
        {
            if (_plantView != null && plantViewAdapter != null && plantViewAdapter.gameObject.activeInHierarchy)
                _plantView.Hide();
            if (zombieText != null && zombieText.activeInHierarchy)
                zombieText.SetActive(false);
        }

        private void OnSourceChanged()
        {
            PublishRefreshRequested();
        }

        private void OnPlantMoved(Vector3 offset)
        {
            PublishRefreshRequested();
        }

        private void PublishRefreshRequested()
        {
            Action callback = RefreshRequested;
            if (callback != null) callback();
        }

        private void OnDestroy()
        {
            Detach();
            RefreshRequested = null;
            _health = null;
            _armor = null;
            _shield = null;
            _plant = null;
            _plantView = null;
        }
    }
}
