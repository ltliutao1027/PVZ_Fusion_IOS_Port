using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Projects a screen point through the NewPVZ camera onto the plane
    /// defined by GridManager.gridStart and the native +Z normal, then applies
    /// the recovered GridManager world-to-cell map.
    /// </summary>
    public static class PVZGridScreenProjection
    {
        public static bool TryGetGridFromScreenPoint(
            Camera camera,
            Vector2 screenPoint,
            PVZGridSpatialLayout layout,
            out Vector2Int grid)
        {
            grid = new Vector2Int(-1, -1);
            if (camera == null || layout == null)
                return false;

            if (!camera.pixelRect.Contains(screenPoint))
                return false;

            // Native GridManager uses Vector3.forward and gridStart to define
            // the board plane; this is not a separately serialized Plane.
            Plane boardPlane = new Plane(Vector3.forward, layout.GridStart);
            Ray ray = camera.ScreenPointToRay(screenPoint);
            float enter;
            if (!boardPlane.Raycast(ray, out enter) || enter <= 0f)
                return false;

            Vector3 worldPoint = ray.GetPoint(enter);
            return layout.TryGetGridFromPosition(worldPoint, out grid);
        }
    }
}
