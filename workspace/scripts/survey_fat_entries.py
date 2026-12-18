"""Parse FAT/DAT archive tables and survey all contained files + BOOT.BIN text/font clues."""

from __future__ import annotations

import json
import re
import struct
from collections import Counter
from pathlib import Path


def parse_fat(fat_path: Path, dat_path: Path) -> dict:
    data = fat_path.read_bytes()
    if data[:4] != b"FAT ":
        raise ValueError(f"Invalid FAT magic in {fat_path}")
    count = struct.unpack_from("<I", data, 4)[0]
    entry_off = struct.unpack_from("<I", data, 0xF4)[0]
    name_off = struct.unpack_from("<I", data, 0xF8)[0]

    dat_size = dat_path.stat().st_size
    entries = []
    with dat_path.open("rb") as df:
        for i in range(count):
            off = entry_off + i * 16
            # Inspect the 4 uint32s
            u0, u1, u2, u3 = struct.unpack_from("<IIII", data, off)
            # Determine which fields are offset/size/name_off
            entries.append((u0, u1, u2, u3))

    # Print raw sample of first 5 entries and name table start
    return {
        "count": count,
        "entry_off": entry_off,
        "name_off": name_off,
        "fat_size": len(data),
        "dat_size": dat_size,
        "raw_first_10": entries[:10],
        "name_table_head": data[name_off : name_off + 256],
        "data": data,
    }


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    extracted = root / "extracted"

    for fat_rel, dat_rel in [
        ("PSP_GAME/USRDIR/CMN.FAT", "PSP_GAME/USRDIR/CMN.DAT"),
        ("PSP_GAME/USRDIR/MAP/MAP01/M_01_01_02.FAT", "PSP_GAME/USRDIR/MAP/MAP01/M_01_01_02.DAT"),
    ]:
        info = parse_fat(extracted / fat_rel, extracted / dat_rel)
        print(f"=== {fat_rel} (count={info['count']}, dat_size={info['dat_size']:,}) ===")
        print(f"  entry_off=0x{info['entry_off']:X}, name_off=0x{info['name_off']:X}, fat_size=0x{info['fat_size']:X}")
        for idx, (u0, u1, u2, u3) in enumerate(info["raw_first_10"]):
            print(f"  [{idx:3d}] u0=0x{u0:08X} ({u0:10d})  u1=0x{u1:08X} ({u1:10d})  u2=0x{u2:08X}  u3=0x{u3:08X}")
        print("  name_table_head:", info["name_table_head"][:160])

    # Now parse all names/entries properly once we see layout, or try decoding right away:
    # Let's also check BOOT.BIN for sceLibFont NIDs and Shift-JIS / UTF-8 Japanese strings
    boot = (extracted / "PSP_GAME/SYSDIR/BOOT.BIN").read_bytes()
    print("\n=== BOOT.BIN Japanese string candidates (Shift-JIS) ===")
    # Look for Shift-JIS sequences of >= 4 Japanese chars in .data (0x15A984..end)
    sjis_matches = []
    pos = 0x15A984
    while pos < len(boot):
        if (0x81 <= boot[pos] <= 0x9F or 0xE0 <= boot[pos] <= 0xFC):
            start = pos
            while pos < len(boot) and boot[pos] != 0:
                pos += 1
            raw = boot[start:pos]
            if len(raw) >= 6:
                try:
                    txt = raw.decode("cp932")
                    if any("\u3040" <= ch <= "\u30ff" or "\u4e00" <= ch <= "\u9fff" for ch in txt):
                        sjis_matches.append((start, txt))
                except UnicodeDecodeError:
                    pass
        pos += 1
    print(f"  Found {len(sjis_matches)} Shift-JIS strings in BOOT.BIN .data")
    for off, txt in sjis_matches[:30]:
        print(f"  0x{off:06X}: {txt!r}")

    print("\n=== BOOT.BIN UTF-8 Japanese string candidates ===")
    utf8_matches = []
    for m in re.finditer(rb"(?:[\xe3-\xe9][\x80-\xbf]{2}){2,}", boot):
        try:
            txt = m.group(0).decode("utf-8")
            utf8_matches.append((m.start(), txt))
        except UnicodeDecodeError:
            pass
    print(f"  Found {len(utf8_matches)} UTF-8 Japanese sequences in BOOT.BIN")
    for off, txt in utf8_matches[:20]:
        print(f"  0x{off:06X}: {txt!r}")


if __name__ == "__main__":
    main()
