using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Reproduces the legacy Mouse.GetColumnFromX/GetRowFromY coordinate
    /// mapping recovered from the Android ARM64 build.
    /// Scope: legacy Assets/Scenes/Main.unity input path only; not NewPVZ.GridManager.
    /// Inputs are finite world-space coordinates after ScreenToWorldPoint.
    /// </summary>
    public sealed class PVZLegacyBoardCoordinateMapper
    {
        public int ColumnCount { get; private set; }
        public int RowCount { get; private set; }
        public bool SpecialBoardMode { get; private set; }

        public PVZLegacyBoardCoordinateMapper(int columnCount, int rowCount, bool specialBoardMode)
        {
            if (columnCount <= 0) throw new ArgumentOutOfRangeException("columnCount");
            if (rowCount <= 0) throw new ArgumentOutOfRangeException("rowCount");
            ColumnCount = columnCount;
            RowCount = rowCount;
            SpecialBoardMode = specialBoardMode;
        }

        public int GetColumnFromWorldX(float x)
        {
            EnsureFinite(x, "x");
            if (x < -5.6f) return 0;
            int column = (int)((x + 5.6f) / 1.35f);
            return Math.Min(column, ColumnCount - 1);
        }

        public int GetRowFromWorldPosition(float x, float y)
        {
            EnsureFinite(x, "x");
            EnsureFinite(y, "y");

            if (SpecialBoardMode)
            {
                if (x <= 1.5f)
                {
                    float transformed = -0.22f * x + y - 0.5f;
                    if (transformed > 1.6f) return 0;
                    return (int)((1.6f - transformed) / 1.4f);
                }

                if (y > 3.7f) return 0;
                int specialRow = (int)((4.0f - y) / 1.45f);
                return Math.Min(specialRow, RowCount - 1);
            }

            if (y > 3.7f) return 0;
            float rowStep = RowCount == 6 ? 1.45f : 1.67f;
            int row = (int)((3.7f - y) / rowStep);
            return Math.Min(row, RowCount - 1);
        }

        public Vector2 GetCellCenter(int column, int row)
        {
            float rowStep = SpecialBoardMode || RowCount == 6 ? 1.45f : 1.67f;
            return new Vector2(column * 1.35f - 4.8f, 2.3f - row * rowStep);
        }

        private static void EnsureFinite(float value, string parameterName)
        {
            if (float.IsNaN(value) || float.IsInfinity(value))
                throw new ArgumentOutOfRangeException(parameterName, "World coordinates must be finite.");
        }
    }
}
