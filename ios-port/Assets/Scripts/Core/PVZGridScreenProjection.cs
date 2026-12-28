using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Projects a screen point through the NewPVZ camera onto a caller-supplied
    /// board plane, then applies the recovered GridManager world-to-cell map.
    /// The plane owner/lifecycle is intentionally external and remains unresolved.
    /// </summary>
    public static class PVZGridScreenProjection
    {
        public static bool TryGetGridFromScreenPoint(
            Camera camera,
            Plane boardPlane,
            Vector2 screenPoint,
            PVZGridSpatialLayout layout,
            out Vector2Int grid)
        {
            grid = new Vector2Int(-1, -1);
            if (camera == null || layout == null)
                return false;

            if (!camera.pixelRect.Contains(screenPoint))
                return false;

            Ray ray = camera.ScreenPointToRay(screenPoint);
            float enter;
            if (!boardPlane.Raycast(ray, out enter) || enter <= 0f)
                return false;

            Vector3 worldPoint = ray.GetPoint(enter);
            return layout.TryGetGridFromPosition(worldPoint, out grid);
        }
    }
}
