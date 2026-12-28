import struct
import unittest
from scripts.analyze_il2cpp_health_display_static_data import ELFImage

def fake_elf(vaddr=0x1000, payload=b"\0" * 256):
    data = bytearray(64 + 56 + len(payload))
    data[:4] = b"\x7fELF"
    data[4:6] = b"\x02\x01"
    struct.pack_into("<H", data, 18, 183)
    struct.pack_into("<Q", data, 32, 64)
    struct.pack_into("<HH", data, 54, 56, 1)
    struct.pack_into("<IIQQQQQ", data, 64, 1, 4, 120, vaddr, 0, len(payload), len(payload))
    data[120:] = payload
    return bytes(data)

class HealthDisplayStaticDataTests(unittest.TestCase):
    def test_virtual_address_maps_to_file_backed_load_segment(self):
        payload = bytearray(256)
        struct.pack_into("<f", payload, 32, 1.75)
        elf = ELFImage(fake_elf(payload=payload))
        self.assertEqual(elf.read_float(0x1020)["value"], 1.75)

    def test_il2cpp_string_utf16_payload(self):
        payload = bytearray(256)
        text = "Default"
        struct.pack_into("<i", payload, 0x40 + 0x10, len(text))
        payload[0x40 + 0x14:0x40 + 0x14 + len(text) * 2] = text.encode("utf-16le")
        elf = ELFImage(fake_elf(payload=payload))
        self.assertEqual(elf.read_il2cpp_string(0x1040)["value"], text)

    def test_rejects_non_aarch64_elf(self):
        data = bytearray(fake_elf())
        struct.pack_into("<H", data, 18, 62)
        with self.assertRaisesRegex(ValueError, "AArch64"):
            ELFImage(bytes(data))

if __name__ == "__main__":
    unittest.main()
