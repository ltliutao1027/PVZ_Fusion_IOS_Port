#!/usr/bin/env python3
"""Tests for focused IL2CPP native-disassembly address extraction."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).with_name("extract_il2cpp_native_disassembly.py")
spec = importlib.util.spec_from_file_location("native_disassembly", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

# Il2CppDumper's actual dump.cs emits method bodies as "{ }", not ";".
FIXTURE = """namespace Game
{
    public class ParticleManager
    {
        // RVA: 0x00123456
        // Offset: 0x00123456
        public Particle CreateParticle(Board board, ParticleType type, int row, Vector3 position) { }
    }

    public class DamageSpriteComponent
    {
        // RVA: 0x003F0B380
        public void ApplyHealth(float currentHealth, float maxHealth) { }
    }

    public class PlantDataAsset
    {
        // RVA: 0x003EFEB5C
        public void CreateRunTimeData(PlantEntity plant) { }

        // RVA: 0x003EFEE50
        private static void AddRuntimeComponent(PlantEntity plant, EntityComponent config) { }
    }

    public class GameEntity
    {
        // RVA: 0x003F1E000
        public void Notice(NoticeType noticeType) { }
    }

    public class ObjectPool<T>
    {
        // RVA: 0x003F20000
        public T Get() { }
        // RVA: 0x003F20040
        public void Release(T item) { }
    }

    public class CameraControl.<Idle>d__7
    {
        // RVA: 0x003F097D8
        public void MoveNext() { }
    }

    public class CameraControl.<Selecting>d__6
    {
        // RVA: 0x003F09C94
        public void MoveNext() { }
    }

    public class LevelManager.<LevelStart>d__23
    {
        // RVA: 0x003F45BB4
        public void MoveNext() { }
    }

    public class UnrelatedManager
    {
        // RVA: 0x00111111
        public void Ignore() { }
    }
}
"""


def main():
    methods = module.parse_target_methods(FIXTURE)
    methods.sort(key=lambda item: item["rva"])
    assert len(methods) == 10, methods
    assert methods[0]["type"] == "ParticleManager"
    assert methods[0]["rva"] == 0x00123456
    assert "CreateParticle" in methods[0]["signature"]
    assert methods[1]["type"] == "PlantDataAsset"
    assert methods[1]["rva"] == 0x003EFEB5C
    assert "CreateRunTimeData" in methods[1]["signature"]
    assert methods[2]["type"] == "PlantDataAsset"
    assert methods[2]["rva"] == 0x003EFEE50
    assert methods[3]["type"] == "DamageSpriteComponent"
    assert methods[3]["rva"] == 0x003F0B380
    assert methods[4]["type"] == "GameEntity"
    assert methods[4]["rva"] == 0x003F1E000
    assert methods[5]["type"] == "ObjectPool"
    assert methods[5]["rva"] == 0x003F20000
    assert "Get()" in methods[5]["signature"]
    assert methods[6]["type"] == "ObjectPool"
    assert methods[6]["rva"] == 0x003F20040
    assert "Release" in methods[6]["signature"]
    generated = [item for item in methods if item["type"] in {"CameraControl.", "LevelManager."}]
    assert len(generated) == 3, generated
    assert {item["rva"] for item in generated} == {0x003F097D8, 0x003F09C94, 0x003F45BB4}
    assert all("MoveNext" in item["signature"] for item in generated)
    segments = [
        {"p_type": "PT_LOAD", "p_vaddr": 0x1000, "p_filesz": 0x2000, "p_offset": 0x400},
        {"p_type": "PT_LOAD", "p_vaddr": 0x5000, "p_filesz": 0x100, "p_offset": 0x3000},
    ]
    assert module.map_rva_to_file_offset(0x1234, segments) == 0x634
    assert module.map_rva_to_file_offset(0x5001, segments) == 0x3001
    assert module.map_rva_to_file_offset(0x9000, segments) is None
    print("PASS: actual dump.cs method bodies, target RVAs, and ELF PT_LOAD mapping")


if __name__ == "__main__":
    main()
