#!/usr/bin/env python3
"""Tests for focused IL2CPP declaration extraction."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).with_name("extract_il2cpp_particle_declarations.py")
spec = importlib.util.spec_from_file_location("particle_declarations", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

FIXTURE = """namespace Legacy
{
    public class Board // TypeDefIndex: 10
    {
        public ParticlePoolManager particlePoolManager; // 0x70
        // RVA: 0x1000
        public void Awake() { }
    }
    public enum ParticleType // TypeDefIndex: 11
    {
        None = 0,
        Hit = 1,
    }
}
namespace NewSystem
{
    public class Particle // TypeDefIndex: 12
    {
        public int generation; // 0x10
    }
}
"""


def main():
    result = module.extract(FIXTURE)
    assert len(result) == 3, result
    board = next(x for x in result if x["name"] == "Board")
    assert board["namespace"] == "Legacy"
    assert board["typedef"] == "10"
    enum = next(x for x in result if x["name"] == "ParticleType")
    assert "Hit = 1" in "\n".join(enum["lines"])
    particle = next(x for x in result if x["name"] == "Particle")
    assert particle["namespace"] == "NewSystem"
    duplicate_enums = module.extract("public enum ParticleType // TypeDefIndex: 13\n{\n    LegacyLast = 21,\n}\npublic enum ParticleType // TypeDefIndex: 14\n{\n    NewLast = 185,\n}\n")
    assert len(duplicate_enums) == 2, duplicate_enums
    assert {x["typedef"] for x in duplicate_enums} == {"13", "14"}
    enum_blocks = ["\\n".join(x["lines"]) for x in duplicate_enums]
    assert any("LegacyLast = 21" in block for block in enum_blocks)
    assert any("NewLast = 185" in block for block in enum_blocks)
    rendered = module.render(result)
    assert "particlePoolManager" in rendered
    assert "generation" in rendered
    print("PASS: focused IL2CPP declaration extraction")


if __name__ == "__main__":
    main()
