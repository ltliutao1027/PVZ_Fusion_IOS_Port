# Board.TryLoseFromZombie native transition evidence

Source: ARM64 IL2CPP disassembly from the supplied native disassembly archive and the matching `dump.cs` declarations.

## Verified guard and state sequence

Method: `NewPVZ.Board.TryLoseFromZombie(NewPVZ.ZombieEntity)`, RVA `0x3F02374`.

1. One-time runtime metadata initialization.
2. `Board.isExiting` at offset `0x98`: true returns false.
3. Null zombie follows the native null-reference path.
4. Calls `ZombieEntity.get_IsThreat()` at RVA `0x3F20EA4`; false returns false.
5. Reads `GameEntity.team` at offset `0x38`; only `Team.AI == 1` proceeds.
6. Reads `Board.theStatus` at offset `0x80`.
7. For `InGame == 2`, writes `Defeat == 5` before transition side effects.
8. If already `Defeat == 5`, returns true. Other statuses return false.
9. After side effects, the method checks that status is still Defeat before returning true.

The boundary caller's cached type check at `0x4EB6000 + 0xDE8` gates this call. The argument type in the actual method signature is `ZombieEntity`, so this cache is identified as the ZombieEntity runtime type.

## Recovered post-transition call sequence

The following sequence occurs after the Board status write. Calls are listed in native order.

| RVA | Recovered target | Evidence / meaning |
|---|---|---|
| `0x3F355E8` | `BoardInput.ChangeInputType(InputType, object)` | Called with `InputType.None == 0` and null object arguments. |
| `0x498A3FC` | `UnityEngine.Time.set_timeScale(float)` | Called with `0.0`; pauses scaled time. |
| `0x3F01DDC` | `NewPVZ.BoardHealthDisplay.Dispose()` | Confirmed by `dump.cs`: `BoardHealthDisplay` is an `internal sealed class` (TypeDefIndex 14258), and its `Dispose()` declaration has this exact RVA. Board field is `HealthDisplay` at offset `0xC0`. |
| `0x3EF5CB8` | `AudioManager.PauseMusic()` | Pauses music through the recovered AudioManager path. |
| indirect virtual call | `Board.levelData.OnBoardLose(Board)` | `Board.levelData` is at offset `0x78`; the call passes the Board instance as the sole argument. `dump.cs` declares `NewPVZ.GameLevel.LevelData.OnBoardLose(Board)` as a virtual method (base slot 32), with overrides in concrete level classes. This is the matching declaration by receiver and argument signature; the native vtable byte offset is retained in the disassembly rather than guessed as a C# slot index. |
| `0x3EFDBEC` | `UIManager.PopAll()` | Clears the current menu stack. |
| `0x2B988A8` | `UIManager.Push<object>(MenuType)` | Argument is `MenuType.LoseMenu == 6`; returned menu is then passed to LoseMenu.BindBoard. |
| `0x3F33E78` | `LoseMenu.BindBoard(Board)` | Binds the current Board to the loss menu. |
| `0x3EF5D8C` | `AudioManager.PlaySound(SoundType, float)` | Called with enum value `0x26 == 38` (`SoundType.RollIn`) and volume `0.5`. |

Some intervening field dereferences are null-checked; native execution can take a null-reference exception path rather than completing the transition. `BoardInput` is a serializable Board-owned object at offset `0x60`, not a standalone MonoBehaviour; its `ChangeInputType(InputType, object)` declaration is in `NewPVZ.Game.BoardInput`. The recovered `InputType` values are None=0, Planting=1, Planting_zombie=2, Shovel=3, Glove=4, Fertilizer=5, FusionShortcut=6. The port now models these enum values and the verified defeat-time switch to None; the six non-None input item implementations remain unported. `UIManager` owns a `Transform canvas`, `Dictionary<MenuType, GameObject> menuPrefabs`, and `Stack<BaseMenu>`; its recovered methods include `PopAll()` and `Push(MenuType)`. `LoseMenu` derives from `BaseMenu` and exposes `BindBoard(Board)`. These declarations establish the target object relationships but do not establish that corresponding port-side scene instances/prefabs have been reconstructed. The port now has a concrete configurable `PVZBoardMenuRuntime` with a Canvas parent, a Stack of instantiated `PVZBaseMenuRuntime` objects, explicit LoseMenu prefab assignment, `PopAll`, `PushLoseMenu`, and `BindCurrentLoseMenu`. `PVZBoardRuntimeHost` binds these three native-order operations when a menu runtime is assigned. The runtime refuses to fabricate a menu when its Canvas or LoseMenu prefab/component is missing; the extracted scene inventory still does not prove that the original LoseMenu prefab has been assigned or reconstructed. The port adapter also exposes `PVZBoardDefeatTransitionEffects`, an ordered set of injectable hooks for these side effects. Its Unity default binds the verified time-pause operation directly to `UnityEngine.Time.timeScale = 0`; input, audio, LevelData, and menu hooks can be supplied by a concrete scene component derived from `PVZBoardDefeatServiceAdapter`. Health display disposal now also has a concrete optional `PVZBoardHealthDisplayRuntime` binding that reproduces the recovered target Hide/Detach, collection/pool clear, and UI-parent deactivate/destroy sequence; target-specific callbacks and real view resources still require scene wiring. `PVZBoardRuntimeHost` now supports that serialized adapter contract and maps its eight service methods into the recovered hook slots; no concrete manager implementation or scene assignment is present yet. The transition event fires after the ordered hooks complete. The port also includes an optional `PVZBoardAudioRuntime`: when explicitly wired in the Board Inspector, its music `AudioSource` is paused and its assigned RollIn `AudioClip` is played through an effects `AudioSource` at volume 0.5. The serialized inventory does not establish the exact native AudioManager source/clip mapping, so no clip or source is guessed; missing references cause the corresponding operation to return false. The port now includes a `PVZLevelDataRuntime` virtual base callback; `PVZBoardRuntimeHost.LevelData` can receive a concrete level runtime, and the Unity defaults dispatch `OnBoardLose(board)` in the recovered fifth position. Concrete game-level overrides and their game-specific behavior remain to be ported.

## Confirmed type and callback declaration checks

- `BoardHealthDisplay` is not merely inferred from the method name: `dump.cs` declares `NewPVZ.BoardHealthDisplay` as an internal sealed class and places `Dispose()` at RVA `0x3F01DDC`.
- `Board.levelData` is declared as `LevelData` at Board offset `0x78`. The matching `NewPVZ.GameLevel.LevelData` base class declares virtual `OnBoardLose(Board)` at slot 32, and concrete level classes override it. The indirect call receives the Board as its argument; this is the matching callback declaration. The disassembly's vtable byte offset is not equated directly with the C# slot number.
- `Board.boardInput` is a serialized `BoardInput` object at offset `0x60`, with `ChangeInputType(InputType, object)`; it is not a scene MonoBehaviour by itself.
- `UIManager` and `LoseMenu` native declarations and ownership fields are now identified, but the iOS port still has no concrete menu prefab stack or native UI implementation.

## Movement type-cache findings

- Negative-column cache `0x4EB6000 + 0xDE8`: identified as `ZombieEntity` from the type-gated call to `Board.TryLoseFromZombie(ZombieEntity)`.
- Row-update suppression cache `0x4EB7000 + 0xAB8`: its exact class is still unresolved. It gates whether `theRow` is recalculated; no class name is assigned without further evidence.
- The Board-null right-edge branch loads the 32-bit value at GridManager instance offset `0x5C` and compares it with the column. The matching dump labels this field `yBottomThreshold` (float), so the apparent raw-bit comparison is preserved as an unresolved native quirk rather than reinterpreted as a column count.

## Porting implications

The next implementation units are health-display disposal and reconstruction/assignment of the real LoseMenu prefab and its visual dependencies. Audio now has an optional concrete Unity runtime helper, but its AudioSource and RollIn clip must be explicitly assigned from verified scene/assets; no native AudioManager mapping is inferred. The LevelData callback now has a virtual port-side base and is dispatched through the default defeat effects; concrete game-level overrides and their game-specific behavior remain to be ported. Keep UI services injectable until corresponding Unity-side implementations and prefab resources exist; do not collapse the sequence into a generic game-over flag.
