using System;
using System.Collections.Generic;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side identity token for a live PlantEntity. The Unity bridge should
    /// keep one token per runtime entity and refresh its placement fields on move.
    /// This is not the original NewPVZ.PlantEntity type.
    /// </summary>
    public sealed class PVZBoardPlantHandle
    {
        public int PlantType { get; private set; }
        public int Column { get; private set; }
        public int Row { get; private set; }
        internal PVZBoardPlantRegistry Owner { get; set; }

        public PVZBoardPlantHandle(int plantType, int column, int row)
        {
            PlantType = plantType;
            Column = column;
            Row = row;
        }

        internal void SetPlacement(int column, int row)
        {
            Column = column;
            Row = row;
        }
    }

    /// <summary>
    /// Data-side reconstruction of Board.plants and Grid.plants registration.
    /// It preserves entity identity and one/two-column membership; it does not
    /// create Unity entities, run placement eligibility, or reproduce events.
    /// </summary>
    public sealed class PVZBoardPlantRegistry
    {
        private readonly List<PVZBoardPlantHandle> _plants = new List<PVZBoardPlantHandle>();
        private readonly List<PVZBoardPlantHandle>[,] _gridPlants;
        private readonly bool[,] _gridBound;

        public int RowCount { get; private set; }
        public int ColumnCount { get; private set; }
        public IList<PVZBoardPlantHandle> Plants { get { return _plants.AsReadOnly(); } }

        public PVZBoardPlantRegistry(int rows, int columns)
        {
            if (rows <= 0) throw new ArgumentOutOfRangeException("rows");
            if (columns <= 0) throw new ArgumentOutOfRangeException("columns");
            RowCount = rows;
            ColumnCount = columns;
            _gridPlants = new List<PVZBoardPlantHandle>[rows, columns];
            _gridBound = new bool[rows, columns];
            for (int row = 0; row < rows; row++)
                for (int column = 0; column < columns; column++)
                    _gridPlants[row, column] = new List<PVZBoardPlantHandle>();
        }

        public bool ContainsGrid(int column, int row)
        {
            return column >= 0 && column < ColumnCount && row >= 0 && row < RowCount;
        }

        /// <summary>
        /// Mirrors the recovered registration order: unregister from a prior
        /// Board, add to this Board's plant list, then attach to each existing
        /// Grid in the plant's recovered column span.
        /// </summary>
        public bool RegisterPlant(PVZBoardPlantHandle plant)
        {
            if (plant == null) throw new ArgumentNullException("plant");
            if (ReferenceEquals(plant.Owner, this))
                return true;
            if (plant.Owner != null)
                plant.Owner.UnregisterPlant(plant);

            _plants.Add(plant);
            plant.Owner = this;

            int span = PVZPlantPlacementCatalog.GetColumnSpan(plant.PlantType);
            for (int offset = 0; offset < span; offset++)
            {
                int column = plant.Column + offset;
                if (!ContainsGrid(column, plant.Row))
                    continue;

                _gridBound[plant.Row, column] = true;

                _gridPlants[plant.Row, column].Add(plant);
            }
            return true;
        }

        /// <summary>
        /// Removes the same entity reference from the Board list and every
        /// cell covered by its current one/two-column span.
        /// </summary>
        public bool UnregisterPlant(PVZBoardPlantHandle plant)
        {
            if (plant == null) return false;
            bool removed = _plants.Remove(plant);
            int span = PVZPlantPlacementCatalog.GetColumnSpan(plant.PlantType);
            for (int offset = 0; offset < span; offset++)
            {
                int column = plant.Column + offset;
                if (!ContainsGrid(column, plant.Row))
                    continue;
                if (_gridPlants[plant.Row, column].Remove(plant))
                    removed = true;

                // A grid remains bound while at least one plant still occupies it.
                // Removing one of several overlapping plants must not clear the owner.
                _gridBound[plant.Row, column] = _gridPlants[plant.Row, column].Count > 0;
            }

            if (ReferenceEquals(plant.Owner, this))
                plant.Owner = null;
            return removed;
        }

        /// <summary>
        /// Moves a registered plant without leaving stale references in its
        /// previous cells. The old coordinates are unregistered before update.
        /// </summary>
        public bool MovePlant(PVZBoardPlantHandle plant, int newColumn, int newRow)
        {
            if (plant == null || !ReferenceEquals(plant.Owner, this))
                return false;
            UnregisterPlant(plant);
            plant.SetPlacement(newColumn, newRow);
            return RegisterPlant(plant);
        }

        public bool TryGetGridPlants(int column, int row, out PVZBoardPlantHandle[] plants)
        {
            if (!ContainsGrid(column, row))
            {
                plants = new PVZBoardPlantHandle[0];
                return false;
            }
            plants = _gridPlants[row, column].ToArray();
            return true;
        }

        public bool TryGetGridOwner(int column, int row, out PVZBoardPlantRegistry owner)
        {
            if (!ContainsGrid(column, row))
            {
                owner = null;
                return false;
            }
            owner = _gridBound[row, column] ? this : null;
            return true;
        }

        public void Clear()
        {
            PVZBoardPlantHandle[] snapshot = _plants.ToArray();
            for (int i = 0; i < snapshot.Length; i++)
                UnregisterPlant(snapshot[i]);
        }
    }
}
