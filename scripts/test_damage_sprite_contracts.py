#!/usr/bin/env python3
"""Static source-contract checks for the reconstructed DamageSprite adapter."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
runtime = (ROOT / "ios-port/Assets/Scripts/Core/PVZDamageSpriteComponentRuntime.cs").read_text(encoding="utf-8")
tests = (ROOT / "ios-port/Assets/Tests/Editor/PVZDamageSpriteComponentRuntimeTests.cs").read_text(encoding="utf-8")
def require(condition, message):
    if not condition:
        raise SystemExit("DAMAGE SPRITE CONTRACT FAILED: " + message)
for token in ("float.NegativeInfinity", "float.PositiveInfinity", "candidateThreshold < previousThreshold",
              "deltaTime > 0f", "Mathf.Abs(ratio)", "Mathf.Abs(threshold)",
              "deltaTime) * 8f", "LastTransitionParticle"):
    require(token in runtime, "missing runtime behavior: " + token)
require("candidateThreshold < previousThreshold" in runtime and "IsFinite(candidateThreshold)" in runtime,
        "transition must require a finite, strictly lower threshold")
require("deltaTime > 0f" in runtime, "transition must be gated by positive delta time")
require("GetComponent<ParticleSystem>" not in runtime and "AddComponent<ParticleSystem>" not in runtime,\n        "do not instantiate or bind a generic ParticleSystem as the unresolved native Particle prefab")
for test_name in ("ConstructorThreshold_IsNegativeInfinity", "InitialRefresh_DoesNotCountAsDamageTransition",
                  "CrossingToLowerThreshold_ReportsDamageTransition", "RecoveryToHigherThreshold_DoesNotReportDamageTransition",
                  "SameThresholdAndZeroDeltaTime_DoNotReportDamageTransition"):
    require(test_name in tests, "missing focused test: " + test_name)
print("PASS: DamageSprite threshold transition source contracts.")
print("LIMIT: static source assertions only; no C# execution, Unity compilation, or runtime parity.")
