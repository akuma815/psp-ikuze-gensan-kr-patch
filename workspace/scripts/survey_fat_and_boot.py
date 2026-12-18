"""Inspect FAT/DAT archive headers and BOOT.BIN ELF metadata/strings for initial survey."""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path


def hexdump(data: bytes, length: int = 128) -> str:
    lines = []
    for off in range(0, min(len(data), length), 16):
        chunk = data[off : off + 16]
        hex_part = " ".join(f"{b:02X}" for b in chunk)
        asc_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"  {off:04X}: {hex_part:<47}  {asc_part}")
    return "\n".join(lines)


def inspect_elf(boot_path: Path) -> dict:
    data = boot_path.read_bytes()
    if data[:4] != b"\x7fELF":
        return {"error": "Not an ELF file"}
    e_type, e_machine, e_version, e_entry, e_phoff, e_shoff = struct.unpack_from("<HHIIII", data, 16)
    e_flags, e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx = struct.unpack_from(
        "<IHHHHHH", data, 36
    )

    # Parse section headers if present
    sections = []
    if e_shoff and e_shnum:
        shstr_off = e_shoff + e_shstrndx * e_shentsize
        shstr_file_off = struct.unpack_from("<I", data, shstr_off + 16)[0]
        for i in range(e_shnum):
            off = e_shoff + i * e_shentsize
            sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size = struct.unpack_from(
                "<IIIIII", data, off
            )
            name_end = data.index(b"\x00", shstr_file_off + sh_name)
            name = data[shstr_file_off + sh_name : name_end].decode("ascii", errors="replace")
            sections.append(
                {
                    "name": name,
                    "addr": f"0x{sh_addr:08X}",
                    "offset": f"0x{sh_offset:08X}",
                    "size": sh_size,
                }
            )

    # Extract interesting ASCII strings (libraries, file paths, font/text references)
    ascii_strings = [m.group(0).decode("ascii") for m in re.finditer(rb"[\x20-\x7e]{4,}", data)]
    lib_names = sorted(
        {
            s
            for s in ascii_strings
            if s.startswith(("sce", "SysMem", "ThreadMan", "IoFileMgr", "ModuleMgr", "LoadExec"))
            and len(s) < 40
        }
    )
    file_refs = sorted(
        {
            s
            for s in ascii_strings
            if any(
                ext in s.lower()
                for ext in (
                    ".fat",
                    ".dat",
                    ".pgf",
                    ".gim",
                    ".gmo",
                    ".bin",
                    ".msg",
                    ".txt",
                    ".fnt",
                    ".font",
                    ".prx",
                    "flash0:",
                    "disc0:",
                )
            )
            and len(s) < 100
        }
    )

    return {
        "e_type": e_type,
        "e_machine": e_machine,
        "e_entry": f"0x{e_entry:08X}",
        "phnum": e_phnum,
        "shnum": e_shnum,
        "sections": sections,
        "lib_names_sample": lib_names[:60],
        "file_refs_sample": file_refs[:120],
    }


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    extracted = root / "extracted"

    print("=== CMN.FAT header ===")
    cmn_fat = (extracted / "PSP_GAME/USRDIR/CMN.FAT").read_bytes()
    print(f"Size: {len(cmn_fat)}")
    print(hexdump(cmn_fat, 256))

    print("\n=== M_01_01_02.FAT header ===")
    map_fat = (extracted / "PSP_GAME/USRDIR/MAP/MAP01/M_01_01_02.FAT").read_bytes()
    print(f"Size: {len(map_fat)}")
    print(hexdump(map_fat, 256))

    print("\n=== BOOT.BIN ELF ===")
    elf_info = inspect_elf(extracted / "PSP_GAME/SYSDIR/BOOT.BIN")
    print(f"Entry: {elf_info.get('e_entry')}, phnum={elf_info.get('phnum')}, shnum={elf_info.get('shnum')}")
    print("Sections:")
    for s in elf_info.get("sections", []):
        if s["size"] > 0:
            print(f"  {s['name']:24s} addr={s['addr']} off={s['offset']} size={s['size']:,}")
    print("\nLibrary/API strings (sample):")
    for s in elf_info.get("lib_names_sample", []):
        print(f"  {s}")
    print("\nFile/path references (sample):")
    for s in elf_info.get("file_refs_sample", []):
        print(f"  {s}")


if __name__ == "__main__":
    main()
