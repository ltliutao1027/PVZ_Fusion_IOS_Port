using System;
using System.Collections.Generic;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Data-only grid model. Dimensions are supplied by the reconstructed level;
    /// this class does not assume a fixed board size or original placement rules.
    /// Coordinates are zero-based (row, column).
    /// </summary>
    public sealed class PVZGridModel
    {
        private readonly List<int>[,] _cells;

        public int RowCount { get; private set; }
        public int ColumnCount { get; private set; }

        public PVZGridModel(int rows, int columns)
        {
            if (rows <= 0) throw new ArgumentOutOfRangeException("rows");
            if (columns <= 0) throw new ArgumentOutOfRangeException("columns");

            RowCount = rows;
            ColumnCount = columns;
            _cells = new List<int>[rows, columns];

            for (int row = 0; row < rows; row++)
            {
                for (int column = 0; column < columns; column++)
                    _cells[row, column] = new List<int>();
            }
        }

        public bool IsInBounds(int row, int column)
        {
            return row >= 0 && row < RowCount &&
                   column >= 0 && column < ColumnCount;
        }

        public bool TryAddPlantType(int row, int column, int plantType)
        {
            if (!IsInBounds(row, column)) return false;
            _cells[row, column].Add(plantType);
            return true;
        }

        public bool TryRemovePlantType(int row, int column, int plantType)
        {
            if (!IsInBounds(row, column)) return false;
            return _cells[row, column].Remove(plantType);
        }

        /// <summary>
        /// Replaces one exact ordered slot. Used by placement transactions so
        /// duplicate PlantTypes do not cause the wrong occupant to be removed.
        /// </summary>
        public bool TryReplacePlantTypeAt(
            int row, int column, int index, int expectedPlantType, int replacementPlantType)
        {
            if (!IsInBounds(row, column)) return false;
            List<int> cell = _cells[row, column];
            if (index < 0 || index >= cell.Count || cell[index] != expectedPlantType)
                return false;
            cell[index] = replacementPlantType;
            return true;
        }

        public bool TryAppendPlantType(int row, int column, int plantType)
        {
            return TryAddPlantType(row, column, plantType);
        }

        public bool TryGetPlantTypes(int row, int column, out int[] plantTypes)
        {
            if (!IsInBounds(row, column))
            {
                plantTypes = new int[0];
                return false;
            }

            plantTypes = _cells[row, column].ToArray();
            return true;
        }

        public int GetPlantCount(int row, int column)
        {
            if (!IsInBounds(row, column))
                throw new ArgumentOutOfRangeException("row/column");
            return _cells[row, column].Count;
        }

        public void ClearCell(int row, int column)
        {
            if (!IsInBounds(row, column))
                throw new ArgumentOutOfRangeException("row/column");
            _cells[row, column].Clear();
        }

        public void ClearAll()
        {
            for (int row = 0; row < RowCount; row++)
                for (int column = 0; column < ColumnCount; column++)
                    _cells[row, column].Clear();
        }
    }
}
