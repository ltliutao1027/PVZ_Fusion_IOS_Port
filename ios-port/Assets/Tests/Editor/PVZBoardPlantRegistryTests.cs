using NUnit.Framework;
using PVZFusion.IOSPort.Core;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZBoardPlantRegistryTests
    {
        [Test]
        public void RegisterOrdinaryPlant_AddsBoardAndSingleGridMembership()
        {
            PVZBoardPlantRegistry board = new PVZBoardPlantRegistry(5, 9);
            PVZBoardPlantHandle plant = new PVZBoardPlantHandle(0, 3, 2);

            Assert.IsTrue(board.RegisterPlant(plant));
            Assert.AreEqual(1, board.Plants.Count);
            PVZBoardPlantHandle[] cell;
            Assert.IsTrue(board.TryGetGridPlants(3, 2, out cell));
            Assert.AreEqual(1, cell.Length);
            Assert.AreSame(plant, cell[0]);
            Assert.IsTrue(board.TryGetGridPlants(4, 2, out cell));
            Assert.AreEqual(0, cell.Length);
        }

        [Test]
        public void RegisterCobCannon_AddsSameEntityToTwoAdjacentColumns()
        {
            PVZBoardPlantRegistry board = new PVZBoardPlantRegistry(5, 9);
            PVZBoardPlantHandle plant = new PVZBoardPlantHandle(47, 3, 2);

            board.RegisterPlant(plant);
            PVZBoardPlantHandle[] first;
            PVZBoardPlantHandle[] second;
            board.TryGetGridPlants(3, 2, out first);
            board.TryGetGridPlants(4, 2, out second);

            Assert.AreEqual(1, first.Length);
            Assert.AreEqual(1, second.Length);
            Assert.AreSame(plant, first[0]);
            Assert.AreSame(plant, second[0]);
            Assert.AreEqual(1, board.Plants.Count);
        }

        [Test]
        public void UnregisterCobCannon_RemovesBothCellReferences()
        {
            PVZBoardPlantRegistry board = new PVZBoardPlantRegistry(5, 9);
            PVZBoardPlantHandle plant = new PVZBoardPlantHandle(47, 3, 2);
            board.RegisterPlant(plant);

            Assert.IsTrue(board.UnregisterPlant(plant));
            PVZBoardPlantHandle[] first;
            PVZBoardPlantHandle[] second;
            board.TryGetGridPlants(3, 2, out first);
            board.TryGetGridPlants(4, 2, out second);
            Assert.AreEqual(0, first.Length);
            Assert.AreEqual(0, second.Length);
            Assert.AreEqual(0, board.Plants.Count);
        }

        [Test]
        public void RegisterOnAnotherBoard_UnregistersPreviousBoardFirst()
        {
            PVZBoardPlantRegistry firstBoard = new PVZBoardPlantRegistry(5, 9);
            PVZBoardPlantRegistry secondBoard = new PVZBoardPlantRegistry(5, 9);
            PVZBoardPlantHandle plant = new PVZBoardPlantHandle(47, 3, 2);
            firstBoard.RegisterPlant(plant);

            secondBoard.RegisterPlant(plant);

            PVZBoardPlantHandle[] oldCell;
            PVZBoardPlantHandle[] newCell;
            firstBoard.TryGetGridPlants(3, 2, out oldCell);
            secondBoard.TryGetGridPlants(3, 2, out newCell);
            Assert.AreEqual(0, firstBoard.Plants.Count);
            Assert.AreEqual(0, oldCell.Length);
            Assert.AreEqual(1, secondBoard.Plants.Count);
            Assert.AreEqual(1, newCell.Length);
            Assert.AreSame(plant, newCell[0]);
        }

        [Test]
        public void MovePlant_RemovesOldSpanBeforeAddingNewSpan()
        {
            PVZBoardPlantRegistry board = new PVZBoardPlantRegistry(5, 9);
            PVZBoardPlantHandle plant = new PVZBoardPlantHandle(47, 3, 2);
            board.RegisterPlant(plant);

            Assert.IsTrue(board.MovePlant(plant, 5, 1));

            PVZBoardPlantHandle[] oldFirst;
            PVZBoardPlantHandle[] oldSecond;
            PVZBoardPlantHandle[] newFirst;
            PVZBoardPlantHandle[] newSecond;
            board.TryGetGridPlants(3, 2, out oldFirst);
            board.TryGetGridPlants(4, 2, out oldSecond);
            board.TryGetGridPlants(5, 1, out newFirst);
            board.TryGetGridPlants(6, 1, out newSecond);
            Assert.AreEqual(0, oldFirst.Length);
            Assert.AreEqual(0, oldSecond.Length);
            Assert.AreEqual(1, newFirst.Length);
            Assert.AreEqual(1, newSecond.Length);
            Assert.AreEqual(1, board.Plants.Count);
        }
    }
}
