"""Build Visibility PoC ISO (R-01 + R-02) for Ikuze! Gen-san (ULJS-00141 v1.01).

Proves:
  1. Unencrypted BOOT.BIN placed at EBOOT.BIN boots cleanly in PPSSPP.
  2. CMN.FAT + CMN.DAT repacking with a larger PGF font (temporary kr0.pgf) loads via
     sceFontOpenUserMemory without error.
  3. Remapping JIS X 0208 rows 0x30..0x48 in FONT/JIS2UCS.BIN to KS X 1001 Hangul UCS-2
     renders Hangul text in-game through the real Shift-JIS -> sceCcc -> sceLibFont path.

NOTE: Temporary PoC script using PPSSPP's bundled kr0.pgf as a visibility glyph source only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

SECTOR_SIZE = 2048


def jis_to_sjis(j1: int, j2: int) -> tuple[int, int]:
    """Standard JIS X 0208 (0x21..0x7E, 0x21..0x7E) -> Shift-JIS."""
    if j1 & 1:
        s1 = ((j1 + 1) >> 1) + 0x70
        s2 = j2 + 0x1F
        if s2 >= 0x7F:
            s2 += 1
    else:
        s1 = (j1 >> 1) + 0x70
        s2 = j2 + 0x7E
    if s1 >= 0xA0:
        s1 += 0x40
    return s1, s2


def build_ksx1001_table() -> tuple[dict[str, tuple[int, int, int]], list[tuple[int, int]]]:
    """Map all 2,350 KS X 1001 Hangul syllables to JIS X 0208 rows 0x30..0x48 (94 cols/row)."""
    syllables: list[str] = []
    for b1 in range(0xB0, 0xC9):
        for b2 in range(0xA1, 0xFF):
            ch = bytes([b1, b2]).decode("euc-kr")
            syllables.append(ch)
    assert len(syllables) == 2350

    char_to_enc: dict[str, tuple[int, int, int]] = {}
    jis_ucs_pairs: list[tuple[int, int]] = []
    for idx, ch in enumerate(syllables):
        j1 = 0x30 + (idx // 94)
        j2 = 0x21 + (idx % 94)
        s1, s2 = jis_to_sjis(j1, j2)
        jis_code = (j1 << 8) | j2
        char_to_enc[ch] = (s1, s2, jis_code)
        jis_ucs_pairs.append((jis_code, ord(ch)))
    return char_to_enc, jis_ucs_pairs


def encode_kr_sjis(text: str, char_to_enc: dict[str, tuple[int, int, int]]) -> bytes:
    out = bytearray()
    for ch in text:
        if ch in char_to_enc:
            s1, s2, _ = char_to_enc[ch]
            out.append(s1)
            out.append(s2)
        elif ord(ch) < 0x80:
            out.append(ord(ch))
        else:
            # Keep punctuation/symbols via cp932 (e.g. 「」)
            out.extend(ch.encode("cp932"))
    return bytes(out)


def find_iso_dir_record_offset(iso_data: bytearray, target_path: str) -> int:
    """Locate the byte offset of target_path's ISO9660 directory record inside iso_data."""
    pvd_off = 16 * SECTOR_SIZE
    assert iso_data[pvd_off : pvd_off + 6] == b"\x01CD001"
    root_rec = iso_data[pvd_off + 156 : pvd_off + 156 + iso_data[pvd_off + 156]]
    cur_lba = struct.unpack_from("<I", root_rec, 2)[0]
    cur_size = struct.unpack_from("<I", root_rec, 10)[0]

    parts = target_path.split("/")
    for idx, want in enumerate(parts):
        is_last = idx == len(parts) - 1
        base = cur_lba * SECTOR_SIZE
        pos = 0
        found = False
        while pos < cur_size:
            rec_len = iso_data[base + pos]
            if rec_len == 0:
                pos = ((pos // SECTOR_SIZE) + 1) * SECTOR_SIZE
                continue
            rec_off = base + pos
            pos += rec_len
            name_len = iso_data[rec_off + 32]
            raw_name = bytes(iso_data[rec_off + 33 : rec_off + 33 + name_len])
            if raw_name in (b"\x00", b"\x01"):
                continue
            name = raw_name.decode("ascii", errors="replace").split(";", 1)[0].rstrip(".")
            if name.upper() == want.upper():
                if is_last:
                    return rec_off
                cur_lba = struct.unpack_from("<I", iso_data, rec_off + 2)[0]
                cur_size = struct.unpack_from("<I", iso_data, rec_off + 10)[0]
                found = True
                break
        if not found:
            raise FileNotFoundError(f"ISO9660 entry not found: {target_path}")
    raise FileNotFoundError(target_path)


def patch_iso_record_lba_size(iso_data: bytearray, rec_off: int, new_lba: int, new_size: int) -> None:
    struct.pack_into("<I", iso_data, rec_off + 2, new_lba)
    struct.pack_into(">I", iso_data, rec_off + 6, new_lba)
    struct.pack_into("<I", iso_data, rec_off + 10, new_size)
    struct.pack_into(">I", iso_data, rec_off + 14, new_size)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Hangul visibility PoC ISO")
    parser.add_argument(
        "--pgf",
        type=Path,
        default=Path(r"H:\ppsspp\assets\flash0\font\kr0.pgf"),
        help="Temporary Hangul PGF font for visibility PoC",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    profile = json.loads((root / "workspace/config/source_profile.json").read_text(encoding="utf-8"))
    iso_path = root / profile["default_relative_path"]
    if not iso_path.is_file():
        raise FileNotFoundError(iso_path)
    if not args.pgf.is_file():
        raise FileNotFoundError(f"PoC PGF font not found: {args.pgf}")

    # Verify SJIS <-> JIS formula against original JIS2UCS.BIN ('安' = SJIS 0x88C0 -> JIS 0x3042 -> U+5B89)
    assert jis_to_sjis(0x30, 0x42) == (0x88, 0xC0)

    print("Loading original ISO...")
    iso_bytes = bytearray(iso_path.read_bytes())
    assert len(iso_bytes) == profile["size_bytes"]
    actual_sha = hashlib.sha256(iso_bytes).hexdigest().upper()
    assert actual_sha == profile["sha256"], f"ISO SHA256 mismatch: {actual_sha}"

    # 1. Build Hangul JIS2UCS mapping
    char_to_enc, jis_ucs_pairs = build_ksx1001_table()

    # 2. Patch BOOT.BIN in memory (verified expected source bytes)
    boot_rec = find_iso_dir_record_offset(iso_bytes, "PSP_GAME/SYSDIR/BOOT.BIN")
    boot_lba = struct.unpack_from("<I", iso_bytes, boot_rec + 2)[0]
    boot_size = struct.unpack_from("<I", iso_bytes, boot_rec + 10)[0]
    boot_data = bytearray(iso_bytes[boot_lba * SECTOR_SIZE : boot_lba * SECTOR_SIZE + boot_size])
    assert boot_data[:4] == b"\x7fELF"

    patches = [
        (
            0x1896D8,
            "いくぜっ！源さん ～夕焼け大工物語～",
            "가자! 겐상 ~석양의 목수 이야기~",
        ),
        (
            0x189A34,
            "オプション",
            "옵션",
        ),
        (
            0x189A40,
            "操作設定",
            "조작설정",
        ),
        (
            0x189A4C,
            "ＳＥ音量の設定をします",
            "효과음 음량 설정",
        ),
        (
            0x189A64,
            "ＢＧＭ音量の設定をします",
            "배경음 음량 설정",
        ),
        (
            0x189A80,
            "操作の設定を変更します",
            "조작 설정 변경",
        ),
        (
            0x189A98,
            "ＳＥとＢＧＭの音量を初期状態に戻します",
            "효과음과 배경음 음량 초기화",
        ),
        (
            0x189AC0,
            "ヘルプ画面を見ます",
            "도움말 화면 보기",
        ),
        (
            0x18AAC0,
            "「初心者」向けのモードです\n基本の操作を覚えるにはまず、\nこのモードで腕を磨くのがよいでしょう",
            "「초보자」용 모드입니다\n기본 조작을 익히려면 먼저\n이 모드에서 실력을 닦아 보세요",
        ),
        (
            0x18AB20,
            "「中級者」向けのモードです\n職人としての腕前を試すには、もってこいの\nモードです",
            "「중급자」용 모드입니다\n장인의 실력을 시험하기에\n딱 좋은 모드입니다",
        ),
        # Copy 2 & Copy 3 (Title / New Game difficulty screen)
        (0x18AAB4, "難易度選択", "난이도선택"),
        (0x19601C, "難易度選択", "난이도선택"),
        (0x196D50, "難易度選択", "난이도선택"),
        (
            0x196028,
            "「初心者」向けのモードです\n基本の操作を覚えるにはまず、\nこのモードで腕を磨くのがよいでしょう",
            "「초보자」용 모드입니다\n기본 조작을 익히려면 먼저\n이 모드에서 실력을 닦아 보세요",
        ),
        (
            0x196D5C,
            "「初心者」向けのモードです\n基本の操作を覚えるにはまず、\nこのモードで腕を磨くのがよいでしょう",
            "「초보자」용 모드입니다\n기본 조작을 익히려면 먼저\n이 모드에서 실력을 닦아 보세요",
        ),
        (
            0x196088,
            "「中級者」向けのモードです\n職人としての腕前を試すには、もってこいの\nモードです",
            "「중급자」용 모드입니다\n장인의 실력을 시험하기에\n딱 좋은 모드입니다",
        ),
        (
            0x196DBC,
            "「中級者」向けのモードです\n職人としての腕前を試すには、もってこいの\nモードです",
            "「중급자」용 모드입니다\n장인의 실력을 시험하기에\n딱 좋은 모드입니다",
        ),
        (0x18AC30, "この難易度は現在選択できません", "이 난이도는 현재 선택 불가"),
        (0x196198, "この難易度は現在選択できません", "이 난이도는 현재 선택 불가"),
        (0x196ECC, "この難易度は現在選択できません", "이 난이도는 현재 선택 불가"),
    ]

    for off, orig_jp, new_kr in patches:
        expected = orig_jp.encode("cp932") + b"\x00"
        actual = bytes(boot_data[off : off + len(expected)])
        if actual != expected:
            raise ValueError(f"Expected source mismatch at BOOT.BIN 0x{off:06X}: got {actual!r}")
        encoded = encode_kr_sjis(new_kr, char_to_enc) + b"\x00"
        if len(encoded) > len(expected):
            raise ValueError(
                f"Encoded PoC string too long at 0x{off:06X}: {len(encoded)} > {len(expected)}"
            )
        boot_data[off : off + len(expected)] = encoded + b"\x00" * (len(expected) - len(encoded))
        print(f"  Patched BOOT.BIN 0x{off:06X}: {len(encoded)}/{len(expected)} bytes -> {new_kr!r}")

    # Place patched BOOT.BIN into EBOOT.BIN's existing LBA extent (1,816,512 <= 1,816,848)
    eboot_rec = find_iso_dir_record_offset(iso_bytes, "PSP_GAME/SYSDIR/EBOOT.BIN")
    eboot_lba = struct.unpack_from("<I", iso_bytes, eboot_rec + 2)[0]
    eboot_orig_size = struct.unpack_from("<I", iso_bytes, eboot_rec + 10)[0]
    assert len(boot_data) <= eboot_orig_size
    eboot_off = eboot_lba * SECTOR_SIZE
    iso_bytes[eboot_off : eboot_off + len(boot_data)] = boot_data
    # Zero remaining bytes up to original EBOOT size
    iso_bytes[eboot_off + len(boot_data) : eboot_off + eboot_orig_size] = b"\x00" * (
        eboot_orig_size - len(boot_data)
    )
    patch_iso_record_lba_size(iso_bytes, eboot_rec, eboot_lba, len(boot_data))
    print(f"Replaced EBOOT.BIN at LBA={eboot_lba} with patched unencrypted ELF ({len(boot_data):,} bytes)")

    # 3. Repack CMN.FAT + CMN.DAT (update JIS2UCS.BIN in-place, append kr0.pgf to CMN.DAT)
    fat_rec = find_iso_dir_record_offset(iso_bytes, "PSP_GAME/USRDIR/CMN.FAT")
    fat_lba = struct.unpack_from("<I", iso_bytes, fat_rec + 2)[0]
    fat_size = struct.unpack_from("<I", iso_bytes, fat_rec + 10)[0]
    fat_data = bytearray(iso_bytes[fat_lba * SECTOR_SIZE : fat_lba * SECTOR_SIZE + fat_size])

    dat_rec = find_iso_dir_record_offset(iso_bytes, "PSP_GAME/USRDIR/CMN.DAT")
    dat_lba = struct.unpack_from("<I", iso_bytes, dat_rec + 2)[0]
    dat_size = struct.unpack_from("<I", iso_bytes, dat_rec + 10)[0]
    dat_data = bytearray(iso_bytes[dat_lba * SECTOR_SIZE : dat_lba * SECTOR_SIZE + dat_size])

    # Verify entry 0 = JIS2UCS.BIN, entry 2 = DFKANTEIRYUW6.PGF
    entry_off = struct.unpack_from("<I", fat_data, 0xF4)[0]
    jis_off, jis_size, _, _ = struct.unpack_from("<IIII", fat_data, entry_off + 0 * 16)
    pgf_off, pgf_size, _, _ = struct.unpack_from("<IIII", fat_data, entry_off + 2 * 16)
    assert jis_size == 131072 and pgf_size == 1255632

    # Patch JIS2UCS.BIN in dat_data
    # Verify original entry 0x3042 == 0x5B89 ('安')
    assert struct.unpack_from("<H", dat_data, jis_off + 0x3042 * 2)[0] == 0x5B89
    for jis_code, ucs_code in jis_ucs_pairs:
        struct.pack_into("<H", dat_data, jis_off + jis_code * 2, ucs_code)
    print(f"Patched FONT/JIS2UCS.BIN with {len(jis_ucs_pairs)} KS X 1001 Hangul UCS-2 entries")

    # Append temporary kr0.pgf at 64-byte aligned end of CMN.DAT
    pgf_bytes = args.pgf.read_bytes()
    assert pgf_bytes[4:8] == b"PGF0"
    if len(dat_data) % 64 != 0:
        dat_data.extend(b"\x00" * (64 - (len(dat_data) % 64)))
    new_pgf_off = len(dat_data)
    dat_data.extend(pgf_bytes)
    if len(dat_data) % 64 != 0:
        dat_data.extend(b"\x00" * (64 - (len(dat_data) % 64)))
    # Update entry 2 in CMN.FAT
    struct.pack_into("<II", fat_data, entry_off + 2 * 16, new_pgf_off, len(pgf_bytes))
    print(
        f"Appended PoC PGF ({args.pgf.name}, {len(pgf_bytes):,}B) to CMN.DAT at 0x{new_pgf_off:X}"
    )

    # Write updated CMN.FAT in-place (exact same size!)
    iso_bytes[fat_lba * SECTOR_SIZE : fat_lba * SECTOR_SIZE + fat_size] = fat_data

    # Append updated CMN.DAT at end of ISO (2048-byte aligned) and update ISO9660 record + PVD
    if len(iso_bytes) % SECTOR_SIZE != 0:
        iso_bytes.extend(b"\x00" * (SECTOR_SIZE - (len(iso_bytes) % SECTOR_SIZE)))
    new_dat_lba = len(iso_bytes) // SECTOR_SIZE
    iso_bytes.extend(dat_data)
    if len(iso_bytes) % SECTOR_SIZE != 0:
        iso_bytes.extend(b"\x00" * (SECTOR_SIZE - (len(iso_bytes) % SECTOR_SIZE)))

    patch_iso_record_lba_size(iso_bytes, dat_rec, new_dat_lba, len(dat_data))
    new_total_sectors = len(iso_bytes) // SECTOR_SIZE
    pvd_off = 16 * SECTOR_SIZE
    struct.pack_into("<I", iso_bytes, pvd_off + 80, new_total_sectors)
    struct.pack_into(">I", iso_bytes, pvd_off + 84, new_total_sectors)

    out_iso = root / "build" / "poc_visibility.iso"
    out_iso.parent.mkdir(parents=True, exist_ok=True)
    out_iso.write_bytes(iso_bytes)
    out_sha = hashlib.sha256(iso_bytes).hexdigest().upper()
    print(f"\nBuilt PoC ISO: {out_iso}")
    print(f"  Size: {len(iso_bytes):,} bytes ({new_total_sectors:,} sectors)")
    print(f"  SHA-256: {out_sha}")


if __name__ == "__main__":
    main()
