#!/usr/bin/env python3
"""Regression test for compact IL2CPP focused declaration extraction."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUMMARIZER = ROOT / "scripts" / "summarize_il2cpp_dump.py"
ANALYZER = ROOT / "scripts" / "analyze_il2cpp_gameplay_system_map.py"

FIXTURE = """namespace Game
{
    public sealed class ParticleManager : Singleton<ParticleManager>
    {
        public Dictionary<ParticleType, Particle> particlePrefabs;
        // RVA: 0x00123456
        public Particle CreateParticle(Board board, ParticleType particleType, int theRow, Vector3 position);
    }

    public sealed class ParticlePoolManager : IDisposable
    {
        private readonly Board board;
        public Dictionary<ParticleType, ObjectPool<Particle>> pools;
        // RVA: 0x00123478
        private Particle CreateParticle(ParticleType particleType);
        // RVA: 0x00123490
        private void GetParticle(Particle obj);
        // RVA: 0x001234A0
        private void ReleaseParticle(Particle obj);
        // RVA: 0x001234B0
        private void DestroyParticle(Particle obj);
        // RVA: 0x001234C0
        public void Dispose();
    }

    public class Particle
    {
        public ParticleType particleType;
        public ParticleSystem particle;
        public Board board;
        public ObjectPool<Particle> pool;
        public int theRow;
        // RVA: 0x00123500
        public virtual void InitData();
        // RVA: 0x00123510
        public virtual void Play();
        // RVA: 0x00123520
        public virtual void OnUpdate(float dt);
        // RVA: 0x00123530
        public void Die();
        // RVA: 0x00123540
        internal virtual void ResetForPool();
    }

    public class Board
    {
        public List<Particle> particles;
        public ParticlePoolManager particlePoolManager;
    }

    public enum ParticleType
    {
        PeaSplat = 0,
        ZombieBodyPart = 1,
        Sun = 2,
        PlantDirt = 21
    }

    public struct BoardRow
    {
        public int Index;
    }

    public class DamageSpriteStage
    {
        public float maxHealthRatio;
        public Sprite sprite;
        public Particle particle;
        public Vector2 particleOffset;
    }

    public class DamageSpriteComponent
    {
        public string rendererPath;
        public bool useEntityHealth;
        public Sprite intactSprite;
        public List<DamageSpriteStage> stages;
        // RVA: 0x00123600
        public void ApplyHealth(float currentHealth, float maxHealth);
    }

    public class UnrelatedManager
    {
        public int Value;
    }
}
"""


def main():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        dump_dir = root / "work" / "dump" / "android-arm64"
        dump_dir.mkdir(parents=True)
        (dump_dir / "dump.cs").write_text(FIXTURE, encoding="utf-8")
        subprocess.run([sys.executable, str(SUMMARIZER)], cwd=root, check=True)
        report = json.loads((root / "analysis-report.json").read_text(encoding="utf-8"))
        data = report["il2cpp_dumper"]["platforms"]["android_arm64"]
        assert data["status"] == "dump_generated", data["status"]
        found = {item["name"]: item for item in data["particle_board_row_types"]}
        expected = {"ParticleManager", "ParticlePoolManager", "Particle", "ParticleType", "Board", "BoardRow",
                    "DamageSpriteComponent", "DamageSpriteStage"}
        assert expected <= set(found), f"missing {expected - set(found)}; got {set(found)}"
        assert "UnrelatedManager" not in found

        manager = "\n".join(found["ParticleManager"]["declaration_block"])
        assert "Dictionary<ParticleType, Particle> particlePrefabs" in manager
        assert "CreateParticle(Board board, ParticleType particleType, int theRow, Vector3 position)" in manager
        assert "RVA: 0x00123456" in manager

        pool = "\n".join(found["ParticlePoolManager"]["declaration_block"])
        for token in ("Dictionary<ParticleType, ObjectPool<Particle>> pools",
                      "CreateParticle(ParticleType particleType)",
                      "GetParticle(Particle obj)", "ReleaseParticle(Particle obj)",
                      "DestroyParticle(Particle obj)", "Dispose()"):
            assert token in pool, f"missing pool contract: {token}"

        particle = "\n".join(found["Particle"]["declaration_block"])
        for token in ("public ParticleSystem particle", "public Board board",
                      "public ObjectPool<Particle> pool", "public int theRow",
                      "ResetForPool()"):
            assert token in particle, f"missing particle contract: {token}"

        board = "\n".join(found["Board"]["declaration_block"])
        assert "List<Particle> particles" in board
        assert "ParticlePoolManager particlePoolManager" in board

        enum = found["ParticleType"]
        enum_values = {item["name"]: item["value"] for item in enum["enum_values"]}
        assert enum_values.get("PeaSplat") == "0", enum_values
        assert enum_values.get("ZombieBodyPart") == "1", enum_values
        assert enum_values.get("PlantDirt") == "21", enum_values

        damage_sprite = "\n".join(found["DamageSpriteComponent"]["declaration_block"])
        assert "rendererPath" in damage_sprite and "ApplyHealth(float currentHealth, float maxHealth)" in damage_sprite
        assert "RVA: 0x00123600" in damage_sprite

        import os
        env = os.environ.copy()
        env["IL2CPP_DUMP_CS"] = str(dump_dir / "dump.cs")
        subprocess.run([sys.executable, str(ANALYZER)], cwd=root, env=env, check=True)
        system_map = json.loads((root / "il2cpp-gameplay-system-map-report.json").read_text(encoding="utf-8"))
        systems = {item["name"]: item for item in system_map["systems"]}
        assert expected - {"BoardRow"} <= set(systems)
        apply_health = next(member for member in systems["DamageSpriteComponent"]["members"]
                            if "ApplyHealth(float currentHealth, float maxHealth)" in member["signature"])
        assert apply_health["rva"] == "0x00123600", apply_health
        create_particle = next(member for member in systems["ParticleManager"]["members"]
                               if "CreateParticle(Board board, ParticleType particleType, int theRow, Vector3 position)" in member["signature"])
        assert create_particle["rva"] == "0x00123456", create_particle
        manager_map = systems["ParticleManager"]
        assert any("Dictionary<ParticleType, Particle> particlePrefabs" in field["declaration"]
                   for field in manager_map["fields"])
        assert any("CreateParticle(Board board, ParticleType particleType, int theRow, Vector3 position)" in member["signature"]
                   for member in manager_map["members"])
        assert system_map["dump_cs_bytes"] > 0
        print("PASS: compact summary and gameplay map preserve particle manager, board pool, particle lifecycle, enum values, signatures, RVAs, and offsets")


if __name__ == "__main__":
    main()
