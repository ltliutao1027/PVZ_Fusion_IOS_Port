using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZGridSpatialLayoutTests
    {
        [Test]
        public void DefaultDirectionSigns_MapFromFirstCellCorner()
        {
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.zero, Vector3.zero, 5, 3, 2f, 1f);

            Vector2Int grid;
            Assert.IsTrue(layout.TryGetGridFromPosition(new Vector3(2.1f, -1.1f, 0f), out grid));
            Assert.AreEqual(new Vector2Int(1, 1), grid);
        }

        [Test]
        public void ExplicitNegativeColumnAndPositiveRowDirections_AreRespected()
        {
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                new Vector3(10f, 20f, 0f),
                Vector3.left, Vector3.up, 4, 4, 2f, 3f);

            Vector2Int grid;
            Assert.IsTrue(layout.TryGetGridFromPosition(new Vector3(7f, 24f, 0f), out grid));
            Assert.AreEqual(new Vector2Int(1, 1), grid);
        }

        [Test]
        public void OutsideAndNegativeCoordinates_AreRejected()
        {
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 2, 2, 1f, 1f);

            Vector2Int grid;
            Assert.IsFalse(layout.TryGetGridFromPosition(new Vector3(-0.01f, 0f, 0f), out grid));
            Assert.IsFalse(layout.TryGetGridFromPosition(new Vector3(2f, 0f, 0f), out grid));
            Assert.IsFalse(layout.TryGetGridFromPosition(new Vector3(0f, 1f, 0f), out grid));
        }

        [Test]
        public void RawProjection_PreservesNegativeAndRightEdgeColumns()
        {
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 5, 3, 1f, 1f);

            Vector2Int grid;
            Assert.IsTrue(layout.TryGetRawGridFromPosition(new Vector3(-0.2f, -1.2f, 0f), out grid));
            Assert.AreEqual(new Vector2Int(-1, 1), grid);

            Assert.IsTrue(layout.TryGetRawGridFromPosition(new Vector3(5.2f, -1.2f, 0f), out grid));
            Assert.AreEqual(new Vector2Int(5, 1), grid);

            Assert.IsFalse(layout.ContainsGrid(grid.x, grid.y));
        }

        [Test]
        public void RawProjection_RejectsNonFiniteWorldCoordinates()
        {
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 5, 3, 1f, 1f);

            Vector2Int grid;
            Assert.IsFalse(layout.TryGetRawGridFromPosition(
                new Vector3(float.PositiveInfinity, 0f, 0f), out grid));
        }

        [Test]
        public void CellCenterAndBounds_UseConfiguredDimensions()
        {
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                new Vector3(1f, 2f, 0f), Vector3.right, Vector3.down, 3, 2, 2f, 4f);

            Assert.AreEqual(new Vector3(4f, -4f, 0f), layout.GetCellCenter(1, 1));
            Bounds bounds = layout.GetCellBounds(1, 1);
            Assert.AreEqual(new Vector3(2f, 4f, 0f), bounds.size);
        }

        [Test]
        public void NegativeWidths_AreNormalizedToAbsoluteNativeWidths()
        {
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 3, 3, -2f, -4f);

            Assert.AreEqual(2f, layout.ColumnWidth);
            Assert.AreEqual(4f, layout.RowWidth);
            Vector2Int grid;
            Assert.IsTrue(layout.TryGetGridFromPosition(new Vector3(2.1f, -4.1f, 0f), out grid));
            Assert.AreEqual(new Vector2Int(1, 1), grid);
        }

        [Test]
        public void ZeroWidths_UseRecoveredMinimumCellWidth()
        {
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 4, 4, 0f, 0f);

            Assert.AreEqual(0.0001f, layout.ColumnWidth);
            Assert.AreEqual(0.0001f, layout.RowWidth);
            Vector2Int grid;
            Assert.IsTrue(layout.TryGetGridFromPosition(new Vector3(0.00015f, -0.00015f, 0f), out grid));
            Assert.AreEqual(new Vector2Int(1, 1), grid);
        }

        [Test]
        public void ExactCellBoundary_UsesFloorToNextCell()
        {
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 4, 4, 2f, 1f);

            Vector2Int grid;
            Assert.IsTrue(layout.TryGetGridFromPosition(new Vector3(2f, -1f, 0f), out grid));
            Assert.AreEqual(new Vector2Int(1, 1), grid);
        }

        [Test]
        public void RecoveredLevel1SceneValues_MapTenByFiveBoard()
        {
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 10, 5, 1f, 1.2f);

            Assert.AreEqual(new Vector3(0.5f, -0.6f, 0f), layout.GetCellCenter(0, 0));
            Assert.AreEqual(new Vector3(9.5f, -5.4f, 0f), layout.GetCellCenter(9, 4));

            Vector2Int grid;
            Assert.IsTrue(layout.TryGetGridFromPosition(new Vector3(9.99f, -5.99f, 0f), out grid));
            Assert.AreEqual(new Vector2Int(9, 4), grid);
            Assert.IsFalse(layout.TryGetGridFromPosition(new Vector3(10f, -6f, 0f), out grid));
        }

        [Test]
        public void ScreenProjection_UsesRecoveredGridStartPlane()
        {
            GameObject cameraObject = new GameObject("Projection Test Camera");
            try
            {
                Camera camera = cameraObject.AddComponent<Camera>();
                camera.orthographic = true;
                camera.pixelRect = new Rect(0f, 0f, 100f, 100f);
                cameraObject.transform.position = new Vector3(0f, 0f, -10f);
                cameraObject.transform.rotation = Quaternion.identity;

                PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                    Vector3.zero, Vector3.right, Vector3.down, 10, 5, 1f, 1.2f);

                Vector2Int grid;
                Assert.IsTrue(PVZGridScreenProjection.TryGetGridFromScreenPoint(
                    camera, new Vector2(50f, 50f), layout, out grid));
                Assert.AreEqual(new Vector2Int(0, 0), grid);
            }
            finally
            {
                Object.DestroyImmediate(cameraObject);
            }
        }

        [Test]
        public void BoardRuntimeHost_UsesRecoveredGridLayoutForScreenProjection()
        {
            GameObject boardObject = new GameObject("Board Runtime Host Test");
            GameObject cameraObject = new GameObject("Board Runtime Camera");
            try
            {
                PVZBoardRuntimeHost host = boardObject.AddComponent<PVZBoardRuntimeHost>();
                host.ConfigureGridLayout(
                    Vector3.zero, Vector3.right, Vector3.down,
                    new Vector2Int(10, 5), 1f, 1.2f);

                Camera camera = cameraObject.AddComponent<Camera>();
                camera.orthographic = true;
                camera.pixelRect = new Rect(0f, 0f, 100f, 100f);
                camera.orthographicSize = 4.5f;
                cameraObject.transform.position = new Vector3(5f, -2.5f, -10f);
                cameraObject.transform.rotation = Quaternion.identity;

                Vector2Int grid;
                Assert.IsTrue(host.TryGetGridFromScreenPoint(
                    camera, new Vector2(50f, 50f), out grid));
                Assert.AreEqual(new Vector2Int(5, 2), grid);
            }
            finally
            {
                Object.DestroyImmediate(cameraObject);
                Object.DestroyImmediate(boardObject);
            }
        }

        [Test]
        public void NonFiniteWidths_AreRejected()
        {
            Assert.Throws<System.ArgumentOutOfRangeException>(() =>
                new PVZGridSpatialLayout(Vector3.zero, Vector3.right, Vector3.down, 2, 2, float.NaN, 1f));
        }
    }
}
