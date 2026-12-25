# Unity iOS reconstruction scaffold

This directory is a **source scaffold**, not a complete Unity project and not a buildable IPA.

## Target editor

- Unity: 2022.3.62f1 (matching the Android game's reported editor version)
- Initial target: iOS
- Current evidence source: Android ARM64 IL2CPP static analysis

## Included

- `Assets/Scripts/Compatibility/LegacySceneLifecycleBridge.cs`: a configurable implementation of the statically observed scene-loaded bridge.
- `Assets/Scripts/Compatibility/LegacySceneLifetimeHost.cs`: an at-most-once save callback host.

## How to integrate

1. Create/open a clean Unity 2022.3.62f1 project on a machine with Unity installed.
2. Copy the `Assets` directory from this scaffold into that project.
3. Configure the three type/member names in `LegacySceneLifecycleBridge` after confirming them against the original metadata and serialized objects.
4. Recreate/import the actual scenes and prefabs. The current AssetRipper export did not recover Unity `.unity` scene files or `.prefab` files.
5. Set the build scene order to:
   - `Assets/Scenes/Main.unity`
   - `Assets/ANewPVZ/NewPVZ.unity`
6. Validate the bridge in Editor first, then build an Xcode project on macOS.

## Important evidence limits

The Android binary statically supports this broad flow:

- A BeforeSceneLoad method registers a `SceneManager.sceneLoaded` callback.
- The callback gates on `LoadSceneMode.Single` and the new-scene path.
- It finds the legacy app singleton, moves its GameObject into the new scene, finds a save component and creates a save delegate.
- Quit and destroy callbacks share a save-once path.

The exact reflection strings, generic AddComponent type, and runtime object identities are not fully proven. The scaffold therefore exposes names as configuration and logs failed bindings instead of silently assuming success.

This code has not been compiled in Unity or tested on iOS. Android `.so` files and ARM64 machine code are not iOS-compatible binaries.
