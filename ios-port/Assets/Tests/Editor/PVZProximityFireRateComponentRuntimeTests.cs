using NUnit.Framework;
using UnityEngine;
using PVZFusion.IOSPort.Core;

public sealed class PVZProximityFireRateComponentRuntimeTests
{
    private GameObject boardObject;
    private GameObject ownerObject;
    private GameObject nearObject;
    private GameObject farObject;

    [TearDown]
    public void TearDown()
    {
        if (boardObject != null) Object.DestroyImmediate(boardObject);
        if (ownerObject != null) Object.DestroyImmediate(ownerObject);
        if (nearObject != null) Object.DestroyImmediate(nearObject);
        if (farObject != null) Object.DestroyImmediate(farObject);
    }

    [Test]
    public void SelectsNearestForwardEnemyOnSameRowAndBoard()
    {
        boardObject = new GameObject("board");
        var board = boardObject.AddComponent<PVZBoardRuntimeHost>();
        ownerObject = new GameObject("owner");
        var owner = ownerObject.AddComponent<PVZGameEntityRuntimeHost>();
        owner.Team = PVZEntityTeam.Player;
        owner.SetGridPosition(0, 2);
        owner.transform.position = Vector3.zero;
        owner.Board = board;

        farObject = new GameObject("far");
        var far = farObject.AddComponent<PVZZombieEntityRuntimeHost>();
        far.Team = PVZEntityTeam.AI;
        far.SetGridPosition(5, 2);
        far.transform.position = new Vector3(5f, 0f, 0f);
        far.Board = board;

        nearObject = new GameObject("near");
        var near = nearObject.AddComponent<PVZZombieEntityRuntimeHost>();
        near.Team = PVZEntityTeam.AI;
        near.SetGridPosition(2, 2);
        near.transform.position = new Vector3(2f, 0f, 0f);
        near.Board = board;

        var proximity = ownerObject.AddComponent<PVZProximityFireRateComponentRuntime>();
        Assert.IsTrue(owner.AttachComponent(proximity));
        Assert.AreSame(near, proximity.FindNearestForwardTarget());
    }

    [Test]
    public void CooldownRateUsesInjectedNativeMinimumAndClampedDistanceFraction()
    {
        boardObject = new GameObject("board");
        var board = boardObject.AddComponent<PVZBoardRuntimeHost>();
        ownerObject = new GameObject("owner");
        var owner = ownerObject.AddComponent<PVZGameEntityRuntimeHost>();
        owner.Team = PVZEntityTeam.Player;
        owner.SetGridPosition(0, 0);
        owner.Board = board;

        nearObject = new GameObject("target");
        var target = nearObject.AddComponent<PVZZombieEntityRuntimeHost>();
        target.Team = PVZEntityTeam.AI;
        target.SetGridPosition(0, 0);
        target.transform.position = new Vector3(2f, 0f, 0f);
        target.Board = board;

        var proximity = ownerObject.AddComponent<PVZProximityFireRateComponentRuntime>();
        Assert.IsTrue(owner.AttachComponent(proximity));
        Assert.IsTrue(proximity.Configure(1f, 3f, 0.5f, 0.25f));
        Assert.AreEqual(1.6f, proximity.GetCooldownRate(2f, 1f), 0.0001f);
    }
}
