#!/usr/bin/env python3
"""Extract focused ARM64 native disassembly for IL2CPP gameplay methods."""
import argparse
import re
from pathlib import Path

TARGET_TYPES = {
    "ParticleManager", "ParticlePoolManager", "Particle",
    "DamageSpriteComponent", "DamageSpriteStage", "Board",
    "ShootComponent", "Shooter", "Bullet", "BulletEntity", "BulletPoolManager", "BulletHelper",
    "Mouse", "CamaraFollowMouse", "CameraControl", "CameraControl.", "LevelManager.", "InitBoard", "GridManager", "InputManager",
    "BoardInput", "InputItem", "Input_Planting", "Input_Planting_zombie",
    "Input_FusionShortcut", "FusionShortcut", "Input_Tool", "Input_Glove",
    "PlacementPreview", "Card", "EntityManager", "ObjectPool", "ObjectPool`1", "Grid", "PlantEntity",
    "PlantDataAsset", "GameEntity", "EntityComponent",
    "ConditionalPlantComponent", "PlantFusionRecipes", "ResourcesManager",
    "AnimComponent", "MovementComponent", "ProximityFireRateComponent",
    "BoardHealthDisplay", "BoardHealthDisplay.Target", "PlantHealthView",
    "UIManager", "LoseMenu", "HealthComponent", "FirstArmorComponent",
    "SecondArmorComponent", "ArmorComponent",
}
TYPE_RE = re.compile(
    r"^\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly)\s+)*"
    r"(?:class|struct|enum|interface)\s+([^\s:{<]+)"
)
RVA_RE = re.compile(r"^//\s*RVA:\s*(0x[0-9A-Fa-f]+)")
METHOD_END_RE = re.compile(r"(?:;|\{\s*\})$")


def parse_target_methods(dump_text):
    methods = []
    active_type = None
    depth = 0
    pending_rva = None
    for line_number, raw in enumerate(dump_text.splitlines(), 1):
        line = raw.strip()
        declaration = TYPE_RE.match(raw)
        if declaration:
            active_type = declaration.group(1)
            depth = raw.count("{") - raw.count("}")
            pending_rva = None
            continue
        if active_type is not None:
            rva_match = RVA_RE.match(line)
            if rva_match:
                pending_rva = rva_match.group(1)
            elif ("(" in line and ")" in line and METHOD_END_RE.search(line)
                  and not line.startswith("//")):
                if active_type in TARGET_TYPES and pending_rva:
                    methods.append({
                        "type": active_type,
                        "signature": line,
                        "rva": int(pending_rva, 16),
                        "line": line_number,
                    })
                pending_rva = None
            depth += raw.count("{") - raw.count("}")
            if depth <= 0:
                active_type = None
                pending_rva = None
    return methods


def map_rva_to_file_offset(rva, segments):
    for segment in segments:
        if segment["p_type"] != "PT_LOAD":
            continue
        start = int(segment["p_vaddr"])
        file_size = int(segment["p_filesz"])
        if start <= rva < start + file_size:
            return int(segment["p_offset"]) + rva - start
    return None


def extract(binary_path, dump_path, output_path, max_bytes=1536):
    try:
        from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
        from elftools.elf.elffile import ELFFile
    except ImportError as exc:
        raise SystemExit(
            "Install dependencies with: python3 -m pip install capstone pyelftools"
        ) from exc

    methods = parse_target_methods(Path(dump_path).read_text(
        encoding="utf-8", errors="replace"))
    if not methods:
        raise SystemExit(
            "No target methods with RVA markers were parsed from dump.cs; "
            "check IL2CPP dump method-body formatting."
        )
    methods.sort(key=lambda item: (item["rva"], item["type"], item["signature"]))
    with open(binary_path, "rb") as binary:
        elf = ELFFile(binary)
        segments = [
            {key: segment[key] for key in ("p_type", "p_vaddr", "p_filesz", "p_offset")}
            for segment in elf.iter_segments()
        ]
        decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        output = [
            "PVZ Fusion Android ARM64 focused IL2CPP disassembly",
            "Addresses are dump.cs RVAs mapped through ELF PT_LOAD segments.",
            "Windows/Android machine code is analysis evidence only; it is not an iOS binary.",
            f"Parsed target methods: {len(methods)}",
            "",
        ]
        extracted = 0
        for index, method in enumerate(methods):
            offset = map_rva_to_file_offset(method["rva"], segments)
            output.append(
                f"## {method['type']} {method['signature']} "
                f"(RVA {method['rva']:#x}, dump line {method['line']})"
            )
            if offset is None:
                output.append("UNMAPPED: RVA is outside file-backed PT_LOAD segments.")
                output.append("")
                continue
            next_rvas = [
                item["rva"] for item in methods[index + 1:]
                if item["rva"] > method["rva"]
            ]
            window = min(max_bytes, next_rvas[0] - method["rva"]) if next_rvas else max_bytes
            binary.seek(offset)
            code = binary.read(max(4, window))
            instructions = list(decoder.disasm(code, method["rva"]))
            if not instructions:
                output.append("NO INSTRUCTIONS: address could not be decoded as ARM64.")
            else:
                extracted += 1
                for ins in instructions:
                    raw_bytes = " ".join(f"{byte:02x}" for byte in ins.bytes)
                    output.append(
                        f"  {ins.address:#010x}: {raw_bytes:<12} "
                        f"{ins.mnemonic} {ins.op_str}".rstrip()
                    )
            output.append("")
    Path(output_path).write_text("\n".join(output), encoding="utf-8")
    if extracted == 0:
        raise SystemExit(
            f"Parsed {len(methods)} target methods, but decoded no ARM64 instructions; "
            "check RVA-to-ELF mapping and binary architecture."
        )
    return {"method_count": len(methods), "disassembled_count": extracted,
            "output": str(output_path)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True)
    parser.add_argument("--dump", required=True)
    parser.add_argument("--output", default="native-disassembly-report.txt")
    parser.add_argument("--max-bytes", type=int, default=1536)
    args = parser.parse_args()
    result = extract(args.binary, args.dump, args.output, args.max_bytes)
    print(result)


if __name__ == "__main__":
    main()
