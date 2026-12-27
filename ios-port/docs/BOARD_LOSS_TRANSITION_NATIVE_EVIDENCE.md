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
| `0x3F01DDC` | `BoardHealthDisplay.Dispose()` | Disposes the Board health display. Board field is `HealthDisplay` at offset `0xC0`. |
| `0x3EF5CB8` | `AudioManager.PauseMusic()` | Pauses music through the recovered AudioManager path. |
| indirect vtable call | `Board.levelData` callback | Invoked with the Board instance. The LevelData declaration includes `OnBoardLose(Board)`; exact native vtable-slot-to-declaration mapping still needs confirmation. |
| `0x3EFDBEC` | `UIManager.PopAll()` | Clears the current menu stack. |
| `0x2B988A8` | `UIManager.Push<object>(MenuType)` | Argument is `MenuType.LoseMenu == 6`; returned menu is then passed to LoseMenu.BindBoard. |
| `0x3F33E78` | `LoseMenu.BindBoard(Board)` | Binds the current Board to the loss menu. |
| `0x3EF5D8C` | `AudioManager.PlaySound(SoundType, float)` | Called with enum value `0x26 == 38` (`SoundType.RollIn`) and volume `0.5`. |

Some intervening field dereferences are null-checked; native execution can take a null-reference exception path rather than completing the transition. The port adapter now exposes `PVZBoardDefeatTransitionEffects`, an ordered set of injectable hooks for these side effects. Its Unity default binds the verified time-pause operation directly to `UnityEngine.Time.timeScale = 0`; input, health display, audio, LevelData, and menu hooks remain unbound until a concrete scene component derived from `PVZBoardDefeatServiceAdapter` is assigned. `PVZBoardRuntimeHost` now supports that serialized adapter contract and maps its eight service methods into the recovered hook slots; no concrete manager implementation or scene assignment is present yet. The transition event fires after the ordered hooks complete.

## Movement type-cache findings

- Negative-column cache `0x4EB6000 + 0xDE8`: identified as `ZombieEntity` from the type-gated call to `Board.TryLoseFromZombie(ZombieEntity)`.
- Row-update suppression cache `0x4EB7000 + 0xAB8`: its exact class is still unresolved. It gates whether `theRow` is recalculated; no class name is assigned without further evidence.
- The Board-null right-edge branch loads the 32-bit value at GridManager instance offset `0x5C` and compares it with the column. The matching dump labels this field `yBottomThreshold` (float), so the apparent raw-bit comparison is preserved as an unresolved native quirk rather than reinterpreted as a column count.

## Porting implications

The next implementation unit should be an ordered Board-defeat side-effect adapter that can receive the already-written Defeat state and reproduce input reset, time pause, health-display disposal, music pause, the LevelData loss callback, menu-stack replacement, LoseMenu binding, and RollIn sound in native order. Keep each service injectable until its corresponding Unity-side implementation exists; do not collapse the sequence into a generic game-over flag.
