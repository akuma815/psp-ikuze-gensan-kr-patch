"""Verify 100% byte-identical unchanged round trip for text_ssot.json across all 15 binaries."""

from __future__ import annotations

import hashlib
import json
import struct
from collections import defaultdict
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    extracted = root / "extracted"
    ssot = json.loads((root / "workspace/translation/text_ssot.json").read_text(encoding="utf-8"))
    entries = ssot["entries"]

    # 1. Unique ID check & grouping by file
    seen_ids: set[str] = set()
    by_file: dict[str, list[dict]] = defaultdict(list)
    for e in entries:
        assert e["id"] not in seen_ids, f"Duplicate ID: {e['id']}"
        seen_ids.add(e["id"])
        by_file[e["source_file"]].append(e)

    # 2. Byte-identical round-trip per file + overlap check + pointer check
    total_checked = 0
    total_ptrs_checked = 0
    for rel_path, file_entries in sorted(by_file.items()):
        orig = (extracted / rel_path).read_bytes()
        rebuilt = bytearray(orig)
        occupied: list[tuple[int, int, str]] = []

        for e in file_entries:
            fo = e["file_offset"]
            enc = "cp932" if e["encoding"] == "sjis" else "utf-8"
            reencoded = e["source_text"].encode(enc)
            assert reencoded.hex() == e["raw_hex"], f"Re-encode mismatch for {e['id']}"
            assert len(reencoded) == e["raw_len"]
            # Check trailing NUL exists in original
            assert orig[fo + len(reencoded)] == 0, f"Missing NUL terminator for {e['id']}"

            # Write back into rebuilt buffer
            rebuilt[fo : fo + len(reencoded) + 1] = reencoded + b"\x00"
            occupied.append((fo, fo + len(reencoded) + 1, e["id"], e.get("shared_tail_of")))

            # Verify every data_ptr_offset holds exact VA
            va = int(e["va"], 16)
            for ptr_hex in e["data_ptr_offsets"]:
                ptr_off = int(ptr_hex, 16)
                actual_va = struct.unpack_from("<I", orig, ptr_off)[0]
                assert actual_va == va, f"Pointer mismatch in {e['id']} at {ptr_hex}"
                total_ptrs_checked += 1

            total_checked += 1

        # Verify zero unmodeled overlapping write extents (only declared shared tails allowed)
        occupied.sort()
        shared_tails = 0
        for i in range(1, len(occupied)):
            prev_s, prev_e, prev_id, _ = occupied[i - 1]
            cur_s, cur_e, cur_id, tail_of = occupied[i]
            if prev_e > cur_s:
                assert cur_e == prev_e and tail_of == prev_id, (
                    f"Unmodeled overlap in {rel_path}: {prev_id} [{prev_s:#x},{prev_e:#x}) vs {cur_id} [{cur_s:#x},{cur_e:#x})"
                )
                shared_tails += 1

        # Assert 100% byte identity
        assert bytes(rebuilt) == orig, f"Round-trip byte mismatch in {rel_path}"
        orig_sha = hashlib.sha256(orig).hexdigest().upper()[:12]
        tail_note = f" (shared_tails={shared_tails})" if shared_tails else ""
        print(f"  PASS {rel_path:42s} entries={len(file_entries):4d}{tail_note}  sha256={orig_sha}.. (byte-identical)")

    print(
        f"\nALL ROUND-TRIP CHECKS PASSED: {total_checked} entries across {len(by_file)} files, "
        f"{total_ptrs_checked} data pointers verified, 0 overlaps."
    )

    # 3. Quick false-positive audit: show shortest 20 entries
    shortest = sorted(entries, key=lambda x: (x["raw_len"], x["file_offset"]))[:20]
    print("\n=== Shortest 20 extracted entries (false-positive check) ===")
    for e in shortest:
        print(f"  {e['id']:18s} len={e['raw_len']:2d} refs={e['ref_count']:2d} {e['source_text']!r}")


if __name__ == "__main__":
    main()
