#!/usr/bin/env python3
"""Source-contract checks for the legacy scene lifetime save-once host."""
from pathlib import Path

source = Path("ios-port/Assets/Scripts/Compatibility/LegacySceneLifetimeHost.cs").read_text(encoding="utf-8")
tests = Path("ios-port/Assets/Tests/Editor/LegacySceneLifetimeHostTests.cs").read_text(encoding="utf-8")

for token in (
    "private Action _savePlayerData;",
    "private bool _saveAttempted;",
    "private void OnApplicationQuit()",
    "private void OnDestroy()",
    "private void SaveOnce()",
    "_saveAttempted = true;",
    "_savePlayerData = null;",
    "callback.Invoke();",
):
    if token not in source:
        raise SystemExit("Legacy scene lifetime host is missing required save-once contract: " + token)

for test_name in (
    "QuitAndDestroy_InvokeSaveCallbackAtMostOnce",
    "SaveCallback_IsClearedBeforeInvocationAndCannotReenter",
    "Reconfigure_InstallsOneNewSaveAttempt",
    "MissingSaveCallback_DoesNotThrow",
):
    if test_name not in tests:
        raise SystemExit("Missing legacy scene lifetime EditMode test: " + test_name)

print("Legacy scene lifetime save-once source contracts passed.")
