#!/usr/bin/env python3
"""Classify method-signature evidence inside combat/fusion pipeline candidates.

This is a lexical triage report only; signatures do not establish runtime execution.
"""
import json
import re
from collections import Counter
from pathlib import Path

SOURCE = Path("il2cpp-combat-core-pipeline-candidates-report.json")
OUT = Path("il2cpp-combat-method-evidence-report.json")
if not SOURCE.exists():
    raise SystemExit(f"Required report missing: {SOURCE}")
data = json.loads(SOURCE.read_text(encoding="utf-8"))

RULES = [
    ("projectile_creation", r"\b(Shoot\w*|AnimShoot|CreateBullet|Fire\w*)\b"),
    ("target_selection", r"\b(GetNearest\w*|CheckZombie|AllowSputter)\b"),
    ("hit_or_damage", r"\b(Hit\w*|Damage\w*|Blocked|CrashEntity|Rebound\w*)\b"),
    ("zombie_attack_or_eating", r"\b(AttackPlant|Eat\w*|AttackEffect)\b"),
    ("plant_lifecycle", r"\b(OnPlantCreate|OnPlantDie|SetEvePlants)\b"),
    ("zombie_spawn", r"\b(Spawn\w*|CreateZombie|ApplyZombieTypeSpecificEffects)\b"),
    ("fusion_or_card_ui", r"\b(Fusion|Card|SeedChooser|SeedBank)\b"),
    ("animation_or_effect", r"\b(Anim\w*|Effect|PlaySound)\b"),
]
compiled = [(name, re.compile(pattern, re.I)) for name, pattern in RULES]
records = []
seen = set()
for pipeline in data.get("supported_pipeline_candidates", []):
    for leg in pipeline.get("legs", []):
        for signature in leg.get("member_signature_samples", []):
            key = (pipeline["pipeline_id"], leg["from"], leg["to"], signature)
            if key in seen:
                continue
            seen.add(key)
            roles = [name for name, pattern in compiled if pattern.search(signature)]
            if roles:
                records.append({
                    "pipeline_id": pipeline["pipeline_id"],
                    "source_type": leg["from"],
                    "target_type": leg["to"],
                    "signature": signature,
                    "heuristic_roles": roles,
                })
counts = Counter(role for row in records for role in row["heuristic_roles"])
out = {
    "source_report": str(SOURCE),
    "classified_signature_count": len(records),
    "role_counts": dict(sorted(counts.items())),
    "method_signature_evidence": records,
    "limitations": [
        "Classification is based on method and member names only.",
        "A matching signature is evidence of a declared API/member, not proof the method executes in a particular pipeline.",
        "Method bodies, native-code control flow, and runtime behavior remain unverified."
    ]
}
OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Wrote {OUT}: {len(records)} classified signature records")
