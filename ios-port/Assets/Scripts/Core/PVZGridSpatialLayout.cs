using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// World-space grid projection matching the recovered NewPVZ.GridManager
    /// coordinate helpers. Screen-point ray projection remains a separate step.
    /// </summary>
    public sealed class PVZGridSpatialLayout
    {
        private const float MinimumCellWidth = 0.0001f;

        public Vector3 GridStart { get; private set; }
        public Vector3 ColumnDirection { get; private set; }
        public Vector3 RowDirection { get; private set; }
        public int ColumnCount { get; private set; }
        public int RowCount { get; private set; }
        public float ColumnWidth { get; private set; }
        public float RowWidth { get; private set; }

        private float ColumnSign
        {
            get { return ColumnDirection.x == 0f ? 1f : Mathf.Sign(ColumnDirection.x); }
        }

        private float RowSign
        {
            get { return RowDirection.y == 0f ? -1f : Mathf.Sign(RowDirection.y); }
        }

        public PVZGridSpatialLayout(
            Vector3 gridStart,
            Vector3 columnDirection,
            Vector3 rowDirection,
            int columnCount,
            int rowCount,
            float columnWidth,
            float rowWidth)
        {
            if (columnCount <= 0) throw new ArgumentOutOfRangeException("columnCount");
            if (rowCount <= 0) throw new ArgumentOutOfRangeException("rowCount");

            GridStart = gridStart;
            ColumnDirection = columnDirection;
            RowDirection = rowDirection;
            ColumnCount = columnCount;
            RowCount = rowCount;
            ColumnWidth = NormalizeCellWidth(columnWidth, "columnWidth");
            RowWidth = NormalizeCellWidth(rowWidth, "rowWidth");
        }

        private static float NormalizeCellWidth(float value, string parameterName)
        {
            if (float.IsNaN(value) || float.IsInfinity(value))
                throw new ArgumentOutOfRangeException(parameterName);
            return Mathf.Max(Mathf.Abs(value), MinimumCellWidth);
        }

        public bool ContainsGrid(int column, int row)
        {
            return column >= 0 && column < ColumnCount &&
                   row >= 0 && row < RowCount;
        }

        /// <summary>
        /// Mirrors GridManager.GetColumnFromX/GetRowFromY: signed distance
        /// from gridStart, absolute cell width with 0.0001 minimum, floor index.
        /// </summary>
        public bool TryGetRawGridFromPosition(Vector3 worldPosition, out Vector2Int grid)
        {
            grid = new Vector2Int(-1, -1);
            if (float.IsNaN(worldPosition.x) || float.IsInfinity(worldPosition.x) ||
                float.IsNaN(worldPosition.y) || float.IsInfinity(worldPosition.y))
                return false;

            float columnDistance = (worldPosition.x - GridStart.x) * ColumnSign;
            float rowDistance = (worldPosition.y - GridStart.y) * RowSign;
            if (float.IsNaN(columnDistance) || float.IsInfinity(columnDistance) ||
                float.IsNaN(rowDistance) || float.IsInfinity(rowDistance))
                return false;

            grid = new Vector2Int(
                Mathf.FloorToInt(columnDistance / ColumnWidth),
                Mathf.FloorToInt(rowDistance / RowWidth));
            return true;
        }

        /// <summary>
        /// Projects into the configured board and rejects raw coordinates
        /// outside its dimensions. Use TryGetRawGridFromPosition when a caller
        /// must apply native entity-specific boundary policy before rejection.
        /// </summary>
        public bool TryGetGridFromPosition(Vector3 worldPosition, out Vector2Int grid)
        {
            if (!TryGetRawGridFromPosition(worldPosition, out grid))
                return false;
            if (ContainsGrid(grid.x, grid.y))
                return true;
            grid = new Vector2Int(-1, -1);
            return false;
        }

        /// <summary>
        /// Mirrors GridManager.GetPositionFromGrid: cell center, using
        /// (index + 0.5) * abs(cellWidth) and the configured axis sign.
        /// </summary>
        public Vector3 GetCellCenter(int column, int row)
        {
            if (!ContainsGrid(column, row))
                throw new ArgumentOutOfRangeException("column/row");

            return new Vector3(
                GridStart.x + ColumnSign * (column + 0.5f) * ColumnWidth,
                GridStart.y + RowSign * (row + 0.5f) * RowWidth,
                GridStart.z);
        }

        public Bounds GetCellBounds(int column, int row)
        {
            Vector3 center = GetCellCenter(column, row);
            return new Bounds(center, new Vector3(ColumnWidth, RowWidth, 0f));
        }
    }
}
