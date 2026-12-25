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
    public sealed class ParticleManager : MonoBehaviour
    {
        private Dictionary<int, Particle> pool;
        // RVA: 0x00123456
        public Particle CreateParticle(Board board, int row);
        private class NestedPool
        {
            public int Count;
        }
    }

    public class Particle
    {
        public Vector3 Position;
        // Offset: 0x18
        public int State;
    }

    public class Board
    {
        public int RowCount;
    }

    public enum ParticleType
    {
        None,
        Explosion
    }

    public struct BoardRow
    {
        public int Index;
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
        expected = {"ParticleManager", "Particle", "ParticleType", "BoardRow"}
        assert expected <= set(found), f"missing {expected - set(found)}; got {set(found)}"
        assert "UnrelatedManager" not in found
        manager = "\n".join(found["ParticleManager"]["declaration_block"])
        assert "Dictionary<int, Particle> pool" in manager
        assert "CreateParticle(Board board, int row)" in manager
        assert "RVA: 0x00123456" in manager
        particle = "\n".join(found["Particle"]["declaration_block"])
        assert "Offset: 0x18" in particle
        assert "public int State" in particle
        assert "UnrelatedManager" not in manager

        import os
        env = os.environ.copy()
        env["IL2CPP_DUMP_CS"] = str(dump_dir / "dump.cs")
        subprocess.run([sys.executable, str(ANALYZER)], cwd=root, env=env, check=True)
        system_map = json.loads((root / "il2cpp-gameplay-system-map-report.json").read_text(encoding="utf-8"))
        systems = {item["name"]: item for item in system_map["systems"]}
        assert {"ParticleManager", "Particle", "Board", "BoardRow"} <= set(systems)
        manager_map = systems["ParticleManager"]
        assert any("Dictionary<int, Particle> pool" in field["declaration"]
                   for field in manager_map["fields"])
        assert any("CreateParticle(Board board, int row)" in member["signature"]
                   for member in manager_map["members"])
        assert system_map["dump_cs_bytes"] > 0
        print("PASS: compact summary and focused gameplay map preserve particle/board declarations, fields, signatures, and offsets")


if __name__ == "__main__":
    main()
