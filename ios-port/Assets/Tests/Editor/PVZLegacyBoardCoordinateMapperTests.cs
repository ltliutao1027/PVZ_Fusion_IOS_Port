using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZLegacyBoardCoordinateMapperTests
    {
        [Test]
        public void ColumnMapping_UsesRecoveredOriginWidthAndUpperClamp()
        {
            PVZLegacyBoardCoordinateMapper mapper = new PVZLegacyBoardCoordinateMapper(9, 5, false);
            Assert.AreEqual(0, mapper.GetColumnFromWorldX(-5.61f));
            Assert.AreEqual(0, mapper.GetColumnFromWorldX(-5.6f));
            Assert.AreEqual(1, mapper.GetColumnFromWorldX(-4.25f));
            Assert.AreEqual(8, mapper.GetColumnFromWorldX(100f));
        }

        [Test]
        public void SixRowBoard_UsesNativeOnePointFourFiveSpacing()
        {
            PVZLegacyBoardCoordinateMapper mapper = new PVZLegacyBoardCoordinateMapper(9, 6, false);
            Assert.AreEqual(0, mapper.GetRowFromWorldPosition(2f, 3.71f));
            Assert.AreEqual(0, mapper.GetRowFromWorldPosition(2f, 3.7f));
            Assert.AreEqual(1, mapper.GetRowFromWorldPosition(2f, 2.25f));
            Assert.AreEqual(5, mapper.GetRowFromWorldPosition(2f, -100f));
        }

        [Test]
        public void OtherRowCounts_UseNativeOnePointSixSevenSpacing()
        {
            PVZLegacyBoardCoordinateMapper mapper = new PVZLegacyBoardCoordinateMapper(9, 4, false);
            Assert.AreEqual(1, mapper.GetRowFromWorldPosition(2f, 2.03f));
            Assert.AreEqual(3, mapper.GetRowFromWorldPosition(2f, -100f));
        }

        [Test]
        public void SpecialBoardMode_UsesSeparateXBranches()
        {
            PVZLegacyBoardCoordinateMapper mapper = new PVZLegacyBoardCoordinateMapper(9, 5, true);
            Assert.AreEqual(0, mapper.GetRowFromWorldPosition(2f, 3.71f));
            Assert.AreEqual(1, mapper.GetRowFromWorldPosition(2f, 2.55f));
            Assert.AreEqual(2, mapper.GetRowFromWorldPosition(0f, -1.2f));
        }

        [Test]
        public void CellCenter_UsesRecoveredLegacyOffsets()
        {
            PVZLegacyBoardCoordinateMapper sixRows = new PVZLegacyBoardCoordinateMapper(9, 6, false);
            Assert.AreEqual(new Vector2(-3.45f, 0.85f), sixRows.GetCellCenter(1, 1));
            PVZLegacyBoardCoordinateMapper otherRows = new PVZLegacyBoardCoordinateMapper(9, 4, false);
            Assert.AreEqual(new Vector2(-3.45f, 0.63f), otherRows.GetCellCenter(1, 1));
        }

        [Test]
        public void NonFiniteWorldCoordinates_AreRejectedExplicitly()
        {
            PVZLegacyBoardCoordinateMapper mapper = new PVZLegacyBoardCoordinateMapper(9, 5, false);
            Assert.Throws<System.ArgumentOutOfRangeException>(() => mapper.GetColumnFromWorldX(float.NaN));
            Assert.Throws<System.ArgumentOutOfRangeException>(() => mapper.GetRowFromWorldPosition(0f, float.PositiveInfinity));
        }
    }
}
