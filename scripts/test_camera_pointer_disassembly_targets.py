#!/usr/bin/env python3
"""Ensure focused native disassembly covers pointer, planting, and fusion input paths."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_il2cpp_native_disassembly import TARGET_TYPES, parse_target_methods

required = {
    "Mouse", "CamaraFollowMouse", "CameraControl", "InitBoard",
    "GridManager", "InputManager", "BoardInput", "InputItem",
    "Input_Planting", "Input_Planting_zombie", "Input_FusionShortcut",
    "FusionShortcut", "Input_Tool", "Input_Glove", "PlacementPreview", "Card",
    "EntityManager", "ObjectPool", "ObjectPool`1", "Grid", "PlantEntity", "PlantDataAsset", "BulletEntity", "BulletPoolManager",
    "GameEntity", "EntityComponent", "ConditionalPlantComponent", "PlantFusionRecipes", "ResourcesManager",
    "AnimComponent", "MovementComponent", "ProximityFireRateComponent",
    "BoardHealthDisplay", "BoardHealthDisplay.Target", "PlantHealthView",
    "UIManager", "LoseMenu", "HealthComponent", "FirstArmorComponent",
    "SecondArmorComponent", "ArmorComponent",
}
assert required <= TARGET_TYPES
sample = """
public class Mouse // TypeDefIndex: 2455
{
// RVA: 0x244BD1C Offset: 0x244BD1C VA: 0x244BD1C
private void Update() { }
}
namespace NewPVZ {
public class GridManager // TypeDefIndex: 14218
{
// RVA: 0x3EF8958 Offset: 0x3EF8958 VA: 0x3EF8958
public bool TryGetGridFromScreenPoint(Camera camera, Vector3 screenPosition, out Vector2Int grid) { }
}
public class InputManager // TypeDefIndex: 14225
{
// RVA: 0x3EFB508 Offset: 0x3EFB508 VA: 0x3EFB508
private void UpdateMouseGrid() { }
}
public class Card // TypeDefIndex: 14365
{
// RVA: 0x3F35478 Offset: 0x3F35478 VA: 0x3F35478
public void OnPointerDown(PointerEventData eventData) { }
}
public class ResourcesManager // TypeDefIndex: 2435
{
// RVA: 0x2440978 Offset: 0x2440978 VA: 0x2440978
public void .ctor() { }
// RVA: 0x244164C Offset: 0x244164C VA: 0x244164C
private void LoadPlant() { }
// RVA: 0x244A598 Offset: 0x244A598 VA: 0x244A598
private void LoadPlant(PlantType thePlantType, string path, string prefabSuffix = "prefab", string previewSuffix = "preview") { }
}

public class BulletPoolManager : MonoBehaviour
{
    // RVA: 0x243A900 Offset: 0x2436900 VA: 0x243A900
    private void Awake() { }
    // RVA: 0x243ACDC Offset: 0x2436CDC VA: 0x243ACDC
    private Bullet CreateBullet(BulletType theBulletType) { }
    // RVA: 0x243B1A8 Offset: 0x24371A8 VA: 0x24371A8
    private void GetBullet(Bullet obj) { }
    // RVA: 0x243B1D4 Offset: 0x24371D4 VA: 0x243B1D4
    private void ReleaseBullet(Bullet obj) { }
    // RVA: 0x243B1D8 Offset: 0x24371D8 VA: 0x24371D8
    private void DestoryBullet(Bullet obj) { }
}
public class BulletEntity : GameEntity
{
    // RVA: 0x3F0A150 Offset: 0x3F06150 VA: 0x3F0A150
    protected virtual void Awake() { }
    // RVA: 0x3F0A1A8 Offset: 0x3F061A8 VA: 0x3F0A1A8
    public virtual void InitData() { }
    // RVA: 0x3F0A21C Offset: 0x3F0621C VA: 0x3F0A21C
    internal virtual void Launch(Vector2 velocity) { }
    // RVA: 0x3F0A2EC Offset: 0x3F062EC VA: 0x3F0A2EC
    protected override void OnDeath() { }
    // RVA: 0x3F0A394 Offset: 0x3F06394 VA: 0x3F0A394
    protected virtual void OnTriggerEnter2D(Collider2D collision) { }
}

public class ShootComponent : EntityComponent
{
// RVA: 0x3F0C000 Offset: 0x3F08000 VA: 0x3F0C000
public override void InitComponent() { }
}
public sealed class ProximityFireRateComponent : EntityComponent
{
// RVA: 0x3F17C04 Offset: 0x3F13C04 VA: 0x3F17C04
internal float GetCooldownRate(float baseInterval) { }
}
public class AnimComponent : EntityComponent
{
// RVA: 0x3F0AAF4 Offset: 0x3F06AF4 VA: 0x3F0AAF4
public override string get_Name() { }
// RVA: 0x3F0AB34 Offset: 0x3F06B34 VA: 0x3F0AB34
public override void InitComponent() { }
// RVA: 0x3F0AB90 Offset: 0x3F06B90 VA: 0x3F0AB90
public override void HandleNotice(NoticeType noticeType) { }
// RVA: 0x3F0ABE4 Offset: 0x3F06BE4 VA: 0x3F06BE4
public void OnAnimMove(Vector2 delta) { }
// RVA: 0x3F0ABF8 Offset: 0x3F06BF8 VA: 0x3F06BF8
public override void OnFixedUpdate(float dt) { }
}
public class MovementComponent : EntityComponent
{
// RVA: 0x3F12E18 Offset: 0x3F0EE18 VA: 0x3F12E18
public override string get_Name() { }
// RVA: 0x3F119C4 Offset: 0x3F0D9C4 VA: 0x3F0D9C4
public override void InitComponent() { }
// RVA: 0x3F1274C Offset: 0x3F0E74C VA: 0x3F0E74C
public override void OnFixedUpdate(float dt) { }
// RVA: 0x3F0ACF0 Offset: 0x3F06CF0 VA: 0x3F06CF0
public void Move(Vector2 position) { }
// RVA: 0x3F12E6C Offset: 0x3F0EE6C VA: 0x3F0EE6C
private void UpdateGridPosition() { }
}
public class EntityManager // TypeDefIndex: 14314
{
// RVA: 0x3F18998 Offset: 0x3F14998 VA: 0x3F18998
public BulletEntity CreateBullet(Board board, BulletType bulletType, int theRow, Vector3 position) { }
}
public class ObjectPool<T>
{
// RVA: 0x3F20000 Offset: 0x3F20000 VA: 0x3F20000
public T Get() { }
// RVA: 0x3F20040 Offset: 0x3F20040 VA: 0x3F20040
public void Release(T item) { }
}
public class PlantDataAsset // TypeDefIndex: 14245
{
// RVA: 0x3EFEB5C Offset: 0x3EFEB5C VA: 0x3EFEB5C
public void CreateRunTimeData(PlantEntity plant) { }
// RVA: 0x3EFEE50 Offset: 0x3EFEE50 VA: 0x3EFEE50
private void AddRuntimeComponent(PlantEntity plant, EntityComponent config) { }
}
public class GameEntity // TypeDefIndex: 14319
{
// RVA: 0x3F1EBB0 Offset: 0x3F1EBB0 VA: 0x3F1EBB0
public void AddEntityComponent(EntityComponent component) { }
// RVA: 0x3F1ECB8 Offset: 0x3F1ECB8 VA: 0x3F1ECB8
public void Notice(NoticeType noticeType) { }
}
public class EntityComponent
{
// RVA: 0x3F19A9C Offset: 0x3F19A9C VA: 0x3F19A9C
public void InitComponent(GameEntity entity) { }
}
}
namespace NewPVZ {
internal sealed class BoardHealthDisplay // TypeDefIndex: 14258
{
// RVA: 0x3F01568 Offset: 0x3EFD568 VA: 0x3F01568
internal void Flush() { }
}
private sealed class BoardHealthDisplay.Target // TypeDefIndex: 14257
{
// RVA: 0x3F05ADC Offset: 0x3F01ADC VA: 0x3F05ADC
internal void UpdateHealthText() { }
}
public class PlantHealthView : MonoBehaviour // TypeDefIndex: 14380
{
// RVA: 0x3F390C8 Offset: 0x3F350C8 VA: 0x3F390C8
internal void Follow(Transform anchor, PlantType type) { }
}
public class UIManager // TypeDefIndex: 14233
{
// RVA: 0x3EFDBEC Offset: 0x3EF9BEC VA: 0x3EFDBEC
internal void PopAll() { }
}
public class LoseMenu : BaseMenu // TypeDefIndex: 14361
{
// RVA: 0x3F33E78 Offset: 0x3F2FE78 VA: 0x3F33E78
internal void BindBoard(Board board) { }
}
}
namespace NewPVZ.Game.BoardInput {
public class BoardInput // TypeDefIndex: 14383
{
// RVA: 0x3F39E4C Offset: 0x3F39E4C VA: 0x3F39E4C
public void OnUpdate() { }
}
public abstract class InputItem // TypeDefIndex: 14384
{
// RVA: 0x3F39EFC Offset: 0x3F39EFC VA: 0x3F39EFC
public virtual void MouseLeftDown(BoardInput boardInput) { }
}
public class Input_Planting // TypeDefIndex: 14387
{
// RVA: 0x3F3B0B8 Offset: 0x3F3B0B8 VA: 0x3F3B0B8
public override void MouseLeftDown(BoardInput boardInput) { }
// RVA: 0x3F3B0E4 Offset: 0x3F3B0E4 VA: 0x3F3B0E4
internal void PlaceAtScreenPoint(BoardInput boardInput, Vector2 screenPosition) { }
}
public class Input_Planting_zombie // TypeDefIndex: 14386
{
// RVA: 0x3F3A300 Offset: 0x3F3A300 VA: 0x3F3A300
public override void MouseLeftDown(BoardInput boardInput) { }
}
public class Input_FusionShortcut // TypeDefIndex: 14392
{
// RVA: 0x3F3D430 Offset: 0x3F3D430 VA: 0x3F3D430
public override void MouseLeftDown(BoardInput boardInput) { }
// RVA: 0x3F3D45C Offset: 0x3F3D45C VA: 0x3F3D45C
internal void PlaceAtScreenPoint(BoardInput boardInput, Vector2 screenPosition) { }
}
public class FusionShortcut // TypeDefIndex: 14390
{
// RVA: 0x3F3CCD8 Offset: 0x3F3CCD8 VA: 0x3F3CCD8
internal bool CanPick() { }
}
public abstract class Input_Tool // TypeDefIndex: 14395
{
// RVA: 0x3F3E9B8 Offset: 0x3F3E9B8 VA: 0x3F3E9B8
public override void MouseLeftDown(BoardInput boardInput) { }
}
public class Input_Glove // TypeDefIndex: 14393
{
// RVA: 0x3F3DD08 Offset: 0x3F3DD08 VA: 0x3F3DD08
internal override void ClickAt(BoardInput boardInput, Vector2 screenPosition) { }
}
public class PlacementPreview // TypeDefIndex: 14396
{
// RVA: 0x3F3A568 Offset: 0x3F3A568 VA: 0x3F3A568
public void OnUpdate() { }
}
}
"""
rows = parse_target_methods(sample)
found = {(x["type"], x["rva"]) for x in rows}
expected = {
    ("Mouse", 0x244BD1C), ("GridManager", 0x3EF8958),
    ("InputManager", 0x3EFB508), ("Card", 0x3F35478),
    ("BoardInput", 0x3F39E4C), ("InputItem", 0x3F39EFC),
    ("Input_Planting", 0x3F3B0B8), ("Input_Planting", 0x3F3B0E4),
    ("Input_Planting_zombie", 0x3F3A300),
    ("Input_FusionShortcut", 0x3F3D430), ("Input_FusionShortcut", 0x3F3D45C),
    ("FusionShortcut", 0x3F3CCD8), ("Input_Tool", 0x3F3E9B8),
    ("Input_Glove", 0x3F3DD08), ("PlacementPreview", 0x3F3A568),
    ("ResourcesManager", 0x2440978), ("ResourcesManager", 0x244164C), ("ResourcesManager", 0x244A598),
    ("PlantDataAsset", 0x3EFEB5C), ("PlantDataAsset", 0x3EFEE50),
    ("EntityManager", 0x3F18998),
    ("ObjectPool", 0x3F20000), ("ObjectPool", 0x3F20040),
    ("GameEntity", 0x3F1EBB0), ("GameEntity", 0x3F1ECB8),
    ("EntityComponent", 0x3F19A9C),
    ("BulletPoolManager", 0x243A900), ("BulletPoolManager", 0x243ACDC),
    ("BulletPoolManager", 0x243B1A8), ("BulletPoolManager", 0x243B1D4),
    ("BulletPoolManager", 0x243B1D8),
    ("BulletEntity", 0x3F0A150), ("BulletEntity", 0x3F0A1A8),
    ("BulletEntity", 0x3F0A21C), ("BulletEntity", 0x3F0A2EC),
    ("BulletEntity", 0x3F0A394),
    ("AnimComponent", 0x3F0AAF4), ("AnimComponent", 0x3F0AB34),
    ("AnimComponent", 0x3F0AB90), ("AnimComponent", 0x3F0ABE4),
    ("AnimComponent", 0x3F0ABF8),
    ("MovementComponent", 0x3F12E18), ("MovementComponent", 0x3F119C4),
    ("MovementComponent", 0x3F1274C), ("MovementComponent", 0x3F0ACF0),
    ("MovementComponent", 0x3F12E6C),
    ("BoardHealthDisplay", 0x3F01568),
    ("BoardHealthDisplay.Target", 0x3F05ADC),
    ("PlantHealthView", 0x3F390C8),
    ("UIManager", 0x3EFDBEC),
    ("LoseMenu", 0x3F33E78),
}
assert expected <= found, f"missing targets: {expected - found}"
print("Pointer, planting, tool, and fusion input disassembly targets: PASS")
