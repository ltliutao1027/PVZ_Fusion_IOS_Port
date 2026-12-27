using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Canvas-backed menu stack. The actual LoseMenu prefab must be assigned
    /// from verified project assets; missing configuration never creates a
    /// placeholder menu.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZBoardMenuRuntime : MonoBehaviour
    {
        [SerializeField] private Transform canvas;
        [SerializeField] private GameObject loseMenuPrefab;

        private readonly Stack<PVZBaseMenuRuntime> _menus =
            new Stack<PVZBaseMenuRuntime>();

        public int MenuCount { get { return _menus.Count; } }
        public PVZLoseMenuRuntime CurrentLoseMenu { get; private set; }

        public void Configure(Transform canvasTransform, GameObject prefab)
        {
            canvas = canvasTransform;
            loseMenuPrefab = prefab;
        }

        public void PopAll()
        {
            while (_menus.Count > 0)
            {
                PVZBaseMenuRuntime menu = _menus.Pop();
                if (menu == null) continue;
                menu.OnMenuPopped();
                DestroyMenuObject(menu.gameObject);
            }
            CurrentLoseMenu = null;
        }

        public bool TryPushLoseMenu()
        {
            if (canvas == null || loseMenuPrefab == null)
                return false;

            GameObject instance = Instantiate(loseMenuPrefab, canvas, false);
            PVZLoseMenuRuntime menu = instance.GetComponent<PVZLoseMenuRuntime>();
            if (menu == null)
            {
                DestroyMenuObject(instance);
                return false;
            }

            _menus.Push(menu);
            CurrentLoseMenu = menu;
            menu.OnMenuPushed();
            return true;
        }

        public bool BindCurrentLoseMenu(PVZBoardRuntimeHost board)
        {
            return CurrentLoseMenu != null && CurrentLoseMenu.BindBoard(board);
        }

        private static void DestroyMenuObject(GameObject target)
        {
            if (target == null) return;
            if (Application.isPlaying)
                Destroy(target);
            else
                DestroyImmediate(target);
        }

        private void OnDestroy()
        {
            PopAll();
        }
    }
}
