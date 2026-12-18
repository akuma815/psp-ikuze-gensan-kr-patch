"""Unit and contract tests for Hangul codec, Expected Writes, and arena relocation packer."""

from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from build_product import ExpectedWrite, apply_expected_writes, patch_binary_strings
from kr_encoding import HangulSjisCodec, validate_tokens


class TestPipelineContracts(unittest.TestCase):
    def setUp(self) -> None:
        self.codec = HangulSjisCodec()

    def test_ksx1001_codec_covers_2350_and_rejects_unmapped(self) -> None:
        self.assertEqual(len(self.codec.jis_to_ucs), 2350)
        enc = self.codec.encode_sjis("「중급자」용 모드입니다\n$e0 테스트!")
        self.assertGreater(len(enc), 10)
        # Unmapped emoji / rare CJK must fail loudly
        with self.assertRaises(ValueError):
            self.codec.encode_sjis("테스트 😀")
        with self.assertRaises(ValueError):
            self.codec.encode_sjis("테스트 漢")

    def test_token_validation_accepts_preserved_and_rejects_missing(self) -> None:
        validate_tokens("食材「$e0」を「$e1」個", "식재료 「$e0」 $e1개")
        with self.assertRaises(ValueError):
            validate_tokens("食材「$e0」を「$e1」個", "식재료 「$e0」 1개")

    def test_expected_writes_reject_mismatch_and_overlap(self) -> None:
        src = b"AAAABBBBCCCC"
        res = apply_expected_writes(
            src,
            [
                ExpectedWrite("w1", 0, b"AAAA", b"1111"),
                ExpectedWrite("w2", 8, b"CCCC", b"3333"),
            ],
        )
        self.assertEqual(res, b"1111BBBB3333")

        with self.assertRaises(ValueError):
            apply_expected_writes(src, [ExpectedWrite("bad", 0, b"XXXX", b"1111")])

        with self.assertRaises(ValueError):
            apply_expected_writes(
                src,
                [
                    ExpectedWrite("w1", 0, b"AAAA", b"1111"),
                    ExpectedWrite("w2", 2, b"AABB", b"2222"),
                ],
            )

    def test_pool_packing_deduplicates_and_relocates_overflow_entry(self) -> None:
        # Synthetic binary with 3 strings (2 duplicate 8-byte aligned slots + 1 8-byte slot) and 3 pointers
        base_va = 0x08B00000
        buf = bytearray(0x40)
        # Pointers at 0x00, 0x04, 0x08 -> pointing to 0x10, 0x18, 0x20
        s1 = "源さん".encode("cp932") + b"\x00"  # 7 bytes at 0x10..0x18 (4B-aligned = 8)
        s2 = "源さん".encode("cp932") + b"\x00"  # 7 bytes at 0x18..0x20 (4B-aligned = 8)
        s3 = "はい".encode("cp932") + b"\x00"    # 5 bytes at 0x20..0x28 (4B-aligned = 8)
        buf[0x10 : 0x10 + len(s1)] = s1
        buf[0x18 : 0x18 + len(s2)] = s2
        buf[0x20 : 0x20 + len(s3)] = s3
        struct.pack_into("<III", buf, 0, base_va + 0x10, base_va + 0x18, base_va + 0x20)

        entries = [
            {
                "id": "T1",
                "encoding": "sjis",
                "file_offset": 0x10,
                "va": f"0x{base_va + 0x10:08X}",
                "slot_bytes": len(s1),
                "padded_slot_bytes": 8,
                "shared_tail_of": None,
                "raw_hex": s1[:-1].hex(),
                "source_text": "源さん",
                "data_ptr_offsets": ["0x000000"],
                "code_xref_offsets": [],
                "status": "distribution_eligible",
                "translation": "겐상",
            },
            {
                "id": "T2",
                "encoding": "sjis",
                "file_offset": 0x18,
                "va": f"0x{base_va + 0x18:08X}",
                "slot_bytes": len(s2),
                "padded_slot_bytes": 8,
                "shared_tail_of": None,
                "raw_hex": s2[:-1].hex(),
                "source_text": "源さん",
                "data_ptr_offsets": ["0x000004"],
                "code_xref_offsets": [],
                "status": "distribution_eligible",
                "translation": "겐상",
            },
            {
                "id": "T3",
                "encoding": "sjis",
                "file_offset": 0x20,
                "va": f"0x{base_va + 0x20:08X}",
                "slot_bytes": len(s3),
                "padded_slot_bytes": 8,
                "shared_tail_of": None,
                "raw_hex": s3[:-1].hex(),
                "source_text": "はい",
                "data_ptr_offsets": ["0x000008"],
                "code_xref_offsets": [],
                "status": "distribution_eligible",
                # Longer than original 5-byte slot -> triggers coalesced arena packing!
                "translation": "알겠습니다요",
            },
        ]

        patched, rep = patch_binary_strings("TEST.BIN", bytes(buf), entries, self.codec, "release_candidate")
        self.assertTrue(rep["modified"])
        p1, p2, p3 = struct.unpack_from("<III", patched, 0)
        # T1 and T2 should be deduplicated to the exact same VA!
        self.assertEqual(p1, p2)
        # Verify T3 resolves to exact encoded '알겠습니다요\0'
        t3_off = p3 - base_va
        expected_t3 = self.codec.encode_sjis("알겠습니다요") + b"\x00"
        self.assertEqual(patched[t3_off : t3_off + len(expected_t3)], expected_t3)

        # Verify release_candidate rejects untranslated entry
        entries[0]["status"] = "untranslated"
        with self.assertRaises(ValueError):
            patch_binary_strings("TEST.BIN", bytes(buf), entries, self.codec, "release_candidate")


if __name__ == "__main__":
    unittest.main(verbosity=2)
