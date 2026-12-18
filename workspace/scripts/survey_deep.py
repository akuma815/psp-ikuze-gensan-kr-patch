"""Deep initial survey: M_*.BIN text, BOOT.BIN text volume/regions, SSD text check, PGF0 header."""

from __future__ import annotations

import json
import struct
from pathlib import Path

from survey_text_and_font import scan_clean_sjis, scan_clean_utf8


def parse_pgf0_header(blob: bytes) -> dict:
    # PSP PGF0 header layout (standard 0x188 = 392 bytes):
    # 0x00: uint16 header_start, uint16 header_size
    # 0x04: char[4] magic "PGF0"
    # 0x08: uint32 revision, uint32 version
    # 0x10: uint32 charmap_len, uint32 charptr_len, uint32 charmap_bpe, uint32 charptr_bpe
    # 0x20: uint8[4] pad/unk
    # 0x24: uint32 bpp? Actually at 0x28/0x2C: hSize, vSize; 0x30/0x34: hRes, vRes
    # 0x38: char[64] font_name, 0x78: char[64] font_type
    # 0xB8: uint16 first_glyph, uint16 last_glyph
    header_start, header_size = struct.unpack_from("<HH", blob, 0)
    magic = blob[4:8].decode("ascii", errors="replace")
    revision, version = struct.unpack_from("<II", blob, 8)
    charmap_len, charptr_len, charmap_bpe, charptr_bpe = struct.unpack_from("<IIII", blob, 0x10)
    h_size, v_size, h_res, v_res = struct.unpack_from("<IIII", blob, 0x28)
    font_name = blob[0x38:0x78].split(b"\x00", 1)[0].decode("ascii", errors="replace")
    font_type = blob[0x78:0xB8].split(b"\x00", 1)[0].decode("ascii", errors="replace")
    first_glyph, last_glyph = struct.unpack_from("<HH", blob, 0xB8)
    return {
        "header_start": header_start,
        "header_size": header_size,
        "magic": magic,
        "revision": revision,
        "version": version,
        "charmap_len": charmap_len,
        "charptr_len": charptr_len,
        "charmap_bpe": charmap_bpe,
        "charptr_bpe": charptr_bpe,
        "h_size_26_6": h_size,
        "v_size_26_6": v_size,
        "h_res": h_res,
        "v_res": v_res,
        "font_name": font_name,
        "font_type": font_type,
        "first_glyph": f"0x{first_glyph:04X}",
        "last_glyph": f"0x{last_glyph:04X}",
    }


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    extracted = root / "extracted"

    # 1. All MAP M_*.BIN overlays
    map_bins = sorted((extracted / "PSP_GAME/USRDIR/MAP").rglob("*.BIN"))
    print(f"=== MAP M_*.BIN overlays ({len(map_bins)} files) ===")
    total_map_sjis = 0
    map_samples = []
    for mb in map_bins:
        data = mb.read_bytes()
        sjis = scan_clean_sjis(data, min_jp_chars=2)
        utf8 = scan_clean_utf8(data, min_jp_chars=2)
        total_map_sjis += len(sjis)
        rel = mb.relative_to(extracted / "PSP_GAME/USRDIR")
        print(f"  {str(rel):32s} size={len(data):7,d}  sjis={len(sjis):4d}  utf8={len(utf8):2d}")
        if sjis and len(map_samples) < 20:
            for off, txt in sjis[:5]:
                map_samples.append((str(rel), off, txt))
    print(f"  Total MAP M_*.BIN Shift-JIS candidates: {total_map_sjis}")
    print("  Sample MAP M_*.BIN strings:")
    for rel, off, txt in map_samples[:20]:
        print(f"    {rel} @ 0x{off:06X}: {txt!r}")

    # 2. Check BOOT.BIN string distribution (min_jp_chars=2 vs 3)
    boot = (extracted / "PSP_GAME/SYSDIR/BOOT.BIN").read_bytes()
    boot_sjis_2 = scan_clean_sjis(boot, min_jp_chars=2)
    boot_utf8_2 = scan_clean_utf8(boot, min_jp_chars=2)
    # Filter to .data region (0x15A984..0x1BA000)
    boot_data_sjis = [(o, t) for o, t in boot_sjis_2 if o >= 0x15A984]
    boot_data_utf8 = [(o, t) for o, t in boot_utf8_2 if o >= 0x15A984]
    print(f"\n=== BOOT.BIN .data text candidates ===")
    print(f"  Shift-JIS (>=2 JP chars): {len(boot_data_sjis)} strings, {sum(len(t) for _, t in boot_data_sjis):,} chars")
    if boot_data_sjis:
        print(f"  Range: 0x{boot_data_sjis[0][0]:06X} .. 0x{boot_data_sjis[-1][0]:06X}")
    print(f"  UTF-8 (>=2 JP chars): {len(boot_data_utf8)} strings, {sum(len(t) for _, t in boot_data_utf8):,} chars")
    if boot_data_utf8:
        print(f"  Range: 0x{boot_data_utf8[0][0]:06X} .. 0x{boot_data_utf8[-1][0]:06X}")

    # 3. Check SSD files in CMN.DAT for any embedded Shift-JIS/UTF-8 text
    cmn_inv = json.loads((root / "workspace/analysis/cmn_inventory.json").read_text(encoding="utf-8"))
    cmn_dat = extracted / "PSP_GAME/USRDIR/CMN.DAT"
    ssd_sjis_hits = 0
    ssd_utf8_hits = 0
    ssd_samples = []
    with cmn_dat.open("rb") as df:
        for e in cmn_inv["cmn_entries"]:
            if e["name"].startswith("SSD/"):
                df.seek(e["offset"])
                blob = df.read(e["size"])
                s = scan_clean_sjis(blob, min_jp_chars=3)
                u = scan_clean_utf8(blob, min_jp_chars=3)
                if s:
                    ssd_sjis_hits += len(s)
                    if len(ssd_samples) < 10:
                        ssd_samples.append((e["name"], s[0]))
                if u:
                    ssd_utf8_hits += len(u)

        # 4. Parse PGF0 header properly
        pgf_entry = cmn_inv["cmn_entries"][2]
        df.seek(pgf_entry["offset"])
        pgf_blob = df.read(pgf_entry["size"])
        pgf_info = parse_pgf0_header(pgf_blob)

    print(f"\n=== CMN.DAT SSD text scan (1,188 files) ===")
    print(f"  Shift-JIS hits: {ssd_sjis_hits}, UTF-8 hits: {ssd_utf8_hits}")
    for name, hit in ssd_samples:
        print(f"    {name}: {hit!r}")

    print(f"\n=== FONT/DFKANTEIRYUW6.PGF header ===")
    print(json.dumps(pgf_info, indent=2))


if __name__ == "__main__":
    main()
