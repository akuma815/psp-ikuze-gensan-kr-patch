"""Locate text storage candidates in BOOT.BIN, M_*.BIN, and CMN.DAT, and inspect FONT/ files."""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path


def scan_clean_sjis(data: bytes, min_jp_chars: int = 3) -> list[tuple[int, str]]:
    """Find null-terminated Shift-JIS strings containing genuine Japanese text (no control-byte noise)."""
    results = []
    # Split on NUL bytes
    pos = 0
    n = len(data)
    while pos < n:
        end = data.find(b"\x00", pos)
        if end == -1:
            end = n
        chunk = data[pos:end]
        if len(chunk) >= min_jp_chars * 2:
            # Reject chunks containing invalid control bytes (allow \n, \r, \t)
            if all(b >= 0x20 or b in (0x0A, 0x0D, 0x09) for b in chunk):
                try:
                    txt = chunk.decode("cp932")
                    jp_count = sum(
                        1
                        for ch in txt
                        if ("\u3040" <= ch <= "\u30ff")
                        or ("\u4e00" <= ch <= "\u9fff")
                        or ("\u3000" <= ch <= "\u303f")
                    )
                    # Also ensure no halfwidth katakana garbage dominating
                    hw_kata = sum(1 for ch in txt if "\uff61" <= ch <= "\uff9f")
                    if jp_count >= min_jp_chars and hw_kata == 0:
                        results.append((pos, txt))
                except UnicodeDecodeError:
                    pass
        pos = end + 1
    return results


def scan_clean_utf8(data: bytes, min_jp_chars: int = 3) -> list[tuple[int, str]]:
    results = []
    pos = 0
    n = len(data)
    while pos < n:
        end = data.find(b"\x00", pos)
        if end == -1:
            end = n
        chunk = data[pos:end]
        if len(chunk) >= min_jp_chars * 3:
            if all(b >= 0x20 or b in (0x0A, 0x0D, 0x09) for b in chunk):
                try:
                    txt = chunk.decode("utf-8")
                    jp_count = sum(
                        1
                        for ch in txt
                        if ("\u3040" <= ch <= "\u30ff") or ("\u4e00" <= ch <= "\u9fff")
                    )
                    if jp_count >= min_jp_chars:
                        results.append((pos, txt))
                except UnicodeDecodeError:
                    pass
        pos = end + 1
    return results


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    extracted = root / "extracted"

    boot = (extracted / "PSP_GAME/SYSDIR/BOOT.BIN").read_bytes()
    sjis = scan_clean_sjis(boot)
    utf8 = scan_clean_utf8(boot)
    print(f"=== BOOT.BIN ({len(boot):,} bytes) ===")
    print(f"Clean Shift-JIS strings: {len(sjis)}")
    for off, txt in sjis[:40]:
        print(f"  0x{off:06X}: {txt!r}")
    if len(sjis) > 40:
        print(f"  ... ({len(sjis) - 40} more)")
        print("  Last 15 Shift-JIS strings:")
        for off, txt in sjis[-15:]:
            print(f"  0x{off:06X}: {txt!r}")

    print(f"\nClean UTF-8 strings: {len(utf8)}")
    for off, txt in utf8[:20]:
        print(f"  0x{off:06X}: {txt!r}")

    # Check M_01_01_02.BIN header and Shift-JIS/UTF-8
    map_bin = (extracted / "PSP_GAME/USRDIR/MAP/MAP01/M_01_01_02.BIN").read_bytes()
    print(f"\n=== M_01_01_02.BIN ({len(map_bin):,} bytes) ===")
    print("  First 64 bytes:", map_bin[:64].hex())
    print("  Clean Shift-JIS:", len(scan_clean_sjis(map_bin)))
    print("  Clean UTF-8:", len(scan_clean_utf8(map_bin)))

    # Inspect FONT/ files in CMN.DAT
    cmn_inv = json.loads((root / "workspace/analysis/cmn_inventory.json").read_text(encoding="utf-8"))
    cmn_dat = extracted / "PSP_GAME/USRDIR/CMN.DAT"
    with cmn_dat.open("rb") as df:
        for e in cmn_inv["cmn_entries"][:3]:
            df.seek(e["offset"])
            blob = df.read(e["size"])
            print(f"\n=== {e['name']} ({e['size']:,} bytes) ===")
            if e["name"].endswith(".PGF"):
                header_start, header_size = struct.unpack_from("<HH", blob, 0)
                magic = blob[4:8]
                rev, ver = struct.unpack_from("<II", blob, 8)
                font_name = blob[0x1C:0x5C].split(b"\x00", 1)[0].decode("ascii", errors="replace")
                font_type = blob[0x5C:0x9C].split(b"\x00", 1)[0].decode("ascii", errors="replace")
                first_glyph, last_glyph = struct.unpack_from("<HH", blob, 0xA0)
                print(
                    f"  magic={magic!r} header_size={header_size} rev={rev} ver={ver} "
                    f"font_name={font_name!r} font_type={font_type!r} "
                    f"glyph_range=0x{first_glyph:04X}..0x{last_glyph:04X}"
                )
            else:
                # JIS2UCS / UCS2JIS: check non-zero uint16 entries
                vals = struct.unpack(f"<{len(blob)//2}H", blob)
                nz = [(i, v) for i, v in enumerate(vals) if v != 0]
                print(f"  uint16 count={len(vals)}, non-zero={len(nz)}")
                print(f"  samples (first 10 non-zero): {[(hex(i), hex(v)) for i, v in nz[:10]]}")
                # Check if Shift-JIS 0x82A0 ('あ') maps to 0x3042
                print(f"  table[0x82A0] = 0x{vals[0x82A0]:04X}, table[0x3042] = 0x{vals[0x3042]:04X}")
                print(f"  table[0xAC00] = 0x{vals[0xAC00]:04X} (Hangul '가')")


if __name__ == "__main__":
    main()
