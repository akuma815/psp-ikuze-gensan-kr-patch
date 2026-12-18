"""Primary reproducible product build for Ikuze! Gen-san (ULJS-00141 v1.01).

Usage:
    py -B workspace/scripts/build_product.py [--policy development|release_candidate] [--iso PATH] [--pgf PATH] [--out PATH]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from gim_codec import replace_gim_from_png
from kr_encoding import HangulSjisCodec, validate_tokens

SECTOR_SIZE = 2048


@dataclass(frozen=True)
class ExpectedWrite:
    writer_id: str
    offset: int
    expected: bytes
    replacement: bytes


def apply_expected_writes(immutable_src: bytes, writes: list[ExpectedWrite]) -> bytes:
    """Verify all writes atomically against immutable source (no overlap, exact expected bytes)."""
    ordered = sorted(writes, key=lambda w: w.offset)
    for i, w in enumerate(ordered):
        if len(w.expected) != len(w.replacement):
            raise ValueError(
                f"ExpectedWrite length mismatch for {w.writer_id}: "
                f"expected={len(w.expected)} vs replacement={len(w.replacement)}"
            )
        end = w.offset + len(w.expected)
        if w.offset < 0 or end > len(immutable_src):
            raise ValueError(f"ExpectedWrite out of bounds for {w.writer_id}: [{w.offset:#x},{end:#x})")
        actual = immutable_src[w.offset : end]
        if actual != w.expected:
            raise ValueError(
                f"ExpectedWrite source mismatch for {w.writer_id} at 0x{w.offset:06X}"
            )
        if i > 0:
            prev = ordered[i - 1]
            prev_end = prev.offset + len(prev.expected)
            if prev_end > w.offset:
                raise ValueError(
                    f"Overlapping ExpectedWrites: {prev.writer_id} [{prev.offset:#x},{prev_end:#x}) "
                    f"vs {w.writer_id} [{w.offset:#x},{end:#x})"
                )

    out = bytearray(immutable_src)
    for w in ordered:
        out[w.offset : w.offset + len(w.replacement)] = w.replacement
    return bytes(out)


def find_iso_dir_record_offset(iso_data: bytes | bytearray, target_path: str) -> int:
    pvd_off = 16 * SECTOR_SIZE
    if iso_data[pvd_off : pvd_off + 6] != b"\x01CD001":
        raise ValueError("Invalid ISO9660 PVD")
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


def patch_binary_strings(
    rel_path: str,
    orig_buf: bytes,
    file_entries: list[dict],
    codec: HangulSjisCodec,
    policy: str,
) -> tuple[bytes, dict]:
    """Reinsert translated strings into a single binary (BOOT.BIN or MWo3 overlay) with pool packing.

    Strategy:
      - Entries with code_xref_offsets (no data_ptr_offsets): kept strictly in-place (never touches .text).
      - Entries with data_ptr_offsets:
          * If all entries in a binary are untouched (development mode with 0 translations for that file),
            returns orig_buf untouched.
          * Otherwise, every translated entry that fits in-place (and is not part of a shared_tail pair)
            may stay in-place, OR when any entry overflows its original slot or shares a tail, all
            relocatable data-pointer entries are deduplicated and packed into the coalesced arenas
            formed by their own verified original string slots, updating every data_ptr_offset!
    """
    translated_count = 0
    untranslated_count = 0
    desired_bytes: dict[str, bytes] = {}

    for e in file_entries:
        eid = e["id"]
        status = e.get("status", "untranslated")
        tr = e.get("translation", "")
        use_tr = False

        if policy == "release_candidate":
            if status != "distribution_eligible" or not tr:
                raise ValueError(
                    f"Release candidate policy rejected {eid} (status={status!r}, empty={not tr})"
                )
            use_tr = True
        else:
            # development policy: apply any non-empty translation, preserve original source otherwise
            if tr:
                use_tr = True

        if use_tr:
            validate_tokens(e["source_text"], tr)
            enc = codec.encode_sjis(tr) if e["encoding"] == "sjis" else codec.encode_utf8(tr)
            desired_bytes[eid] = enc + b"\x00"
            translated_count += 1
        else:
            desired_bytes[eid] = bytes.fromhex(e["raw_hex"]) + b"\x00"
            untranslated_count += 1

    if translated_count == 0:
        return orig_buf, {
            "source_file": rel_path,
            "translated": 0,
            "untranslated": untranslated_count,
            "relocated": 0,
            "modified": False,
        }

    # Separate code-only entries (in-place only) from data-pointer entries (relocatable)
    shared_tail_parents = {e["shared_tail_of"] for e in file_entries if e.get("shared_tail_of")}
    writes: list[ExpectedWrite] = []
    relocatable: list[dict] = []
    in_place_only: list[dict] = []

    for e in file_entries:
        if e["code_xref_offsets"] and not e["data_ptr_offsets"]:
            in_place_only.append(e)
        else:
            relocatable.append(e)

    # 1. Handle code-only entries strictly in-place
    for e in in_place_only:
        eid = e["id"]
        fo = e["file_offset"]
        new_b = desired_bytes[eid]
        orig_raw = bytes.fromhex(e["raw_hex"]) + b"\x00"
        if new_b == orig_raw:
            continue
        cap = e["padded_slot_bytes"]
        if len(new_b) > cap:
            raise ValueError(
                f"Code-referenced entry {eid} overflowed in-place slot: {len(new_b)} > {cap}"
            )
        expected = orig_buf[fo : fo + cap]
        replacement = new_b + b"\x00" * (cap - len(new_b))
        writes.append(ExpectedWrite(f"inplace:{eid}", fo, expected, replacement))

    # 2. Check if all translated relocatable entries fit in-place without shared-tail conflict
    needs_pool_packing = False
    for e in relocatable:
        eid = e["id"]
        new_b = desired_bytes[eid]
        orig_raw = bytes.fromhex(e["raw_hex"]) + b"\x00"
        if new_b != orig_raw:
            if e.get("shared_tail_of") or eid in shared_tail_parents or len(new_b) > e["slot_bytes"]:
                needs_pool_packing = True
                break

    relocated_count = 0
    if not needs_pool_packing:
        for e in relocatable:
            eid = e["id"]
            fo = e["file_offset"]
            new_b = desired_bytes[eid]
            orig_raw = bytes.fromhex(e["raw_hex"]) + b"\x00"
            if new_b == orig_raw:
                continue
            expected = orig_buf[fo : fo + len(orig_raw)]
            replacement = new_b + b"\x00" * (len(orig_raw) - len(new_b))
            writes.append(ExpectedWrite(f"inplace:{eid}", fo, expected, replacement))
    else:
        # Build coalesced arenas from all relocatable entries' verified slots.
        # Clamp any trailing NUL padding to 4-byte alignment and never touch any data_ptr_offset
        # or any byte range owned by an in_place_only entry!
        reserved_bytes: set[int] = set()
        for e in file_entries:
            for ptr_hex in e["data_ptr_offsets"]:
                p_off = int(ptr_hex, 16)
                reserved_bytes.update((p_off, p_off + 1, p_off + 2, p_off + 3))
        for e in in_place_only:
            s0 = e["file_offset"]
            for b in range(s0, s0 + e["padded_slot_bytes"]):
                reserved_bytes.add(b)

        reloc_starts = {e["file_offset"] for e in relocatable if not e.get("shared_tail_of")}
        intervals: list[tuple[int, int]] = []
        for e in relocatable:
            if e.get("shared_tail_of"):
                continue
            s = e["file_offset"]
            end = s + e["slot_bytes"]
            # Allow trailing NUL padding up to 4-byte alignment, or up to 8-byte alignment
            # when another verified extracted string begins immediately at that 8-byte boundary.
            align4_end = (end + 3) & ~3
            align8_end = (end + 7) & ~7
            target_end = align8_end if align8_end in reloc_starts else align4_end
            while end < target_end and end < len(orig_buf) and orig_buf[end] == 0 and end not in reserved_bytes:
                end += 1
            # Exclude any subrange overlapping reserved_bytes (e.g. an in_place_only shared tail)
            cur_s = None
            for pos in range(s, end):
                if pos not in reserved_bytes:
                    if cur_s is None:
                        cur_s = pos
                else:
                    if cur_s is not None:
                        intervals.append((cur_s, pos))
                        cur_s = None
            if cur_s is not None:
                intervals.append((cur_s, end))
        intervals.sort()
        arenas: list[list[int]] = []
        for s, end in intervals:
            if arenas and s <= arenas[-1][1]:
                arenas[-1][1] = max(arenas[-1][1], end)
            else:
                arenas.append([s, end])

        # Compute base delta (va - file_offset) from first relocatable entry
        va_delta = int(relocatable[0]["va"], 16) - relocatable[0]["file_offset"]

        # Deduplicate unique payloads (longest first for best-fit packing)
        payload_to_entries: dict[bytes, list[dict]] = defaultdict(list)
        for e in relocatable:
            payload_to_entries[desired_bytes[e["id"]]].append(e)

        unique_payloads = sorted(payload_to_entries.keys(), key=len, reverse=True)
        arena_cursors = [a[0] for a in arenas]
        arena_bufs = [bytearray(a[1] - a[0]) for a in arenas]
        payload_va: dict[bytes, int] = {}

        for payload in unique_payloads:
            placed = False
            # Best-fit across coalesced arenas
            best_idx = -1
            best_rem = 1 << 30
            for idx, (a_start, a_end) in enumerate(arenas):
                rem = a_end - arena_cursors[idx]
                if len(payload) <= rem < best_rem:
                    best_rem = rem
                    best_idx = idx
            if best_idx != -1:
                pos = arena_cursors[best_idx]
                rel_pos = pos - arenas[best_idx][0]
                arena_bufs[best_idx][rel_pos : rel_pos + len(payload)] = payload
                arena_cursors[best_idx] += len(payload)
                payload_va[payload] = pos + va_delta
                placed = True
            if not placed:
                total_cap = sum(a[1] - a[0] for a in arenas)
                total_req = sum(len(p) for p in unique_payloads)
                raise ValueError(
                    f"String pool overflow in {rel_path}: failed to place {len(payload)}B payload "
                    f"(total_req={total_req}B, total_cap={total_cap}B)"
                )

        # Register ExpectedWrites for every arena
        for idx, (a_start, a_end) in enumerate(arenas):
            expected = orig_buf[a_start:a_end]
            replacement = bytes(arena_bufs[idx])
            if expected != replacement:
                writes.append(ExpectedWrite(f"arena:{rel_path}:{idx}", a_start, expected, replacement))

        # Register ExpectedWrites for every relocated data pointer (deduplicated by pointer offset)
        ptr_writes: dict[int, tuple[int, int, str]] = {}
        for payload, ents in payload_to_entries.items():
            new_va = payload_va[payload]
            for e in ents:
                old_va = int(e["va"], 16)
                if new_va != old_va:
                    relocated_count += 1
                for ptr_hex in e["data_ptr_offsets"]:
                    ptr_off = int(ptr_hex, 16)
                    if ptr_off in ptr_writes:
                        prev_old, prev_new, prev_id = ptr_writes[ptr_off]
                        if prev_new != new_va:
                            raise ValueError(
                                f"Conflicting pointer write at 0x{ptr_off:06X}: {prev_id} vs {e['id']}"
                            )
                        continue
                    ptr_writes[ptr_off] = (old_va, new_va, e["id"])

        for ptr_off, (old_va, new_va, eid) in ptr_writes.items():
            if old_va != new_va:
                writes.append(
                    ExpectedWrite(
                        f"ptr:{eid}:0x{ptr_off:06X}",
                        ptr_off,
                        struct.pack("<I", old_va),
                        struct.pack("<I", new_va),
                    )
                )

    patched_buf = apply_expected_writes(orig_buf, writes)
    return patched_buf, {
        "source_file": rel_path,
        "translated": translated_count,
        "untranslated": untranslated_count,
        "relocated": relocated_count,
        "write_count": len(writes),
        "modified": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Primary reproducible product build")
    parser.add_argument(
        "--policy",
        choices=("development", "release_candidate"),
        default=None,
        help="Input eligibility policy",
    )
    parser.add_argument("--iso", type=Path, default=None, help="Override immutable source ISO")
    parser.add_argument("--pgf", type=Path, default=None, help="Override PGF font path")
    parser.add_argument("--out", type=Path, default=None, help="Override output ISO path")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    bprof = json.loads((root / "workspace/config/build_profile.json").read_text(encoding="utf-8"))
    sprof = json.loads((root / bprof["source_profile_path"]).read_text(encoding="utf-8"))
    ssot = json.loads((root / bprof["ssot_path"]).read_text(encoding="utf-8"))

    policy = args.policy or bprof["default_input_policy"]
    iso_path = args.iso if args.iso else (root / sprof["default_relative_path"])
    pgf_path = args.pgf if args.pgf else Path(bprof["font"]["pgf_path"])
    if not pgf_path.is_absolute():
        pgf_path = (root / pgf_path).resolve()

    if not iso_path.is_file():
        raise FileNotFoundError(f"Source ISO not found: {iso_path}")
    if not pgf_path.is_file():
        raise FileNotFoundError(f"PGF font not found: {pgf_path}")

    # 1. Verify immutable source ISO identity
    iso_src = iso_path.read_bytes()
    if len(iso_src) != sprof["size_bytes"]:
        raise ValueError(f"ISO size mismatch: {len(iso_src)} != {sprof['size_bytes']}")
    iso_sha = hashlib.sha256(iso_src).hexdigest().upper()
    if iso_sha != sprof["sha256"]:
        raise ValueError(f"ISO SHA-256 mismatch: {iso_sha} != {sprof['sha256']}")

    codec = HangulSjisCodec(start_row=bprof["font"]["jis2ucs_hangul_start_row"])

    # Group SSOT entries by binary file
    by_file: dict[str, list[dict]] = defaultdict(list)
    for e in ssot["entries"]:
        by_file[e["source_file"]].append(e)

    iso_out = bytearray(iso_src)
    file_reports: list[dict] = []

    # 2. Patch BOOT.BIN and place into EBOOT.BIN extent
    boot_rel = "PSP_GAME/SYSDIR/BOOT.BIN"
    boot_rec = find_iso_dir_record_offset(iso_src, boot_rel)
    boot_lba = struct.unpack_from("<I", iso_src, boot_rec + 2)[0]
    boot_size = struct.unpack_from("<I", iso_src, boot_rec + 10)[0]
    boot_orig = iso_src[boot_lba * SECTOR_SIZE : boot_lba * SECTOR_SIZE + boot_size]
    boot_patched, boot_rep = patch_binary_strings(
        boot_rel, boot_orig, by_file[boot_rel], codec, policy
    )
    file_reports.append(boot_rep)

    eboot_rec = find_iso_dir_record_offset(iso_out, "PSP_GAME/SYSDIR/EBOOT.BIN")
    eboot_lba = struct.unpack_from("<I", iso_out, eboot_rec + 2)[0]
    eboot_orig_size = struct.unpack_from("<I", iso_out, eboot_rec + 10)[0]
    assert len(boot_patched) <= eboot_orig_size
    eboot_off = eboot_lba * SECTOR_SIZE
    iso_out[eboot_off : eboot_off + len(boot_patched)] = boot_patched
    iso_out[eboot_off + len(boot_patched) : eboot_off + eboot_orig_size] = b"\x00" * (
        eboot_orig_size - len(boot_patched)
    )
    struct.pack_into("<I", iso_out, eboot_rec + 10, len(boot_patched))
    struct.pack_into(">I", iso_out, eboot_rec + 14, len(boot_patched))

    # 3. Patch all 14 MAP MWo3 overlays in-place at their exact original LBAs
    for rel_path, ents in sorted(by_file.items()):
        if rel_path == boot_rel:
            continue
        rec = find_iso_dir_record_offset(iso_src, rel_path)
        lba = struct.unpack_from("<I", iso_src, rec + 2)[0]
        sz = struct.unpack_from("<I", iso_src, rec + 10)[0]
        orig_buf = iso_src[lba * SECTOR_SIZE : lba * SECTOR_SIZE + sz]
        patched_buf, rep = patch_binary_strings(rel_path, orig_buf, ents, codec, policy)
        assert len(patched_buf) == sz
        if rep["modified"]:
            iso_out[lba * SECTOR_SIZE : lba * SECTOR_SIZE + sz] = patched_buf
        file_reports.append(rep)

    # 4. Update CMN.FAT + CMN.DAT (JIS2UCS.BIN + PGF0 font)
    fat_rec = find_iso_dir_record_offset(iso_src, "PSP_GAME/USRDIR/CMN.FAT")
    fat_lba = struct.unpack_from("<I", iso_src, fat_rec + 2)[0]
    fat_size = struct.unpack_from("<I", iso_src, fat_rec + 10)[0]
    fat_buf = bytearray(iso_src[fat_lba * SECTOR_SIZE : fat_lba * SECTOR_SIZE + fat_size])

    dat_rec = find_iso_dir_record_offset(iso_src, "PSP_GAME/USRDIR/CMN.DAT")
    dat_lba = struct.unpack_from("<I", iso_src, dat_rec + 2)[0]
    dat_size = struct.unpack_from("<I", iso_src, dat_rec + 10)[0]
    dat_buf = bytearray(iso_src[dat_lba * SECTOR_SIZE : dat_lba * SECTOR_SIZE + dat_size])

    entry_off = struct.unpack_from("<I", fat_buf, 0xF4)[0]
    jis_off, jis_size, _, _ = struct.unpack_from("<IIII", fat_buf, entry_off + 0 * 16)
    _, pgf_orig_size, _, _ = struct.unpack_from("<IIII", fat_buf, entry_off + 2 * 16)
    assert jis_size == 131072 and pgf_orig_size == 1255632

    for jis_code, ucs_code in codec.jis_to_ucs.items():
        struct.pack_into("<H", dat_buf, jis_off + jis_code * 2, ucs_code)

    pgf_bytes = pgf_path.read_bytes()
    if pgf_bytes[4:8] != b"PGF0":
        raise ValueError(f"Invalid PGF0 magic in {pgf_path}")
    pgf_sha = hashlib.sha256(pgf_bytes).hexdigest().upper()

    if len(dat_buf) % 64 != 0:
        dat_buf.extend(b"\x00" * (64 - (len(dat_buf) % 64)))
    new_pgf_off = len(dat_buf)
    dat_buf.extend(pgf_bytes)
    if len(dat_buf) % 64 != 0:
        dat_buf.extend(b"\x00" * (64 - (len(dat_buf) % 64)))
    struct.pack_into("<II", fat_buf, entry_off + 2 * 16, new_pgf_off, len(pgf_bytes))

    # Apply any rendered Korean GIM replacements from workspace/graphics/rendered/*_ko.png
    rendered_dir = root / "workspace/graphics/rendered"
    gim_replaced: list[str] = []
    if rendered_dir.is_dir():
        # Build name -> (offset, size) lookup from CMN.FAT
        fat_count = struct.unpack_from("<I", fat_buf, 4)[0]
        fat_name_map: dict[str, tuple[int, int]] = {}
        for i in range(fat_count):
            eo = entry_off + i * 16
            d_off, d_sz, _, n_off = struct.unpack_from("<IIII", fat_buf, eo)
            n_end = fat_buf.index(b"\x00", n_off)
            fname = fat_buf[n_off:n_end].decode("ascii", errors="replace")
            fat_name_map[fname] = (d_off, d_sz)

        for png_path in sorted(rendered_dir.glob("*_ko.png")):
            stem = png_path.stem[:-3]  # strip '_ko'
            gim_key = f"GIM/{stem}.GIM"
            if gim_key not in fat_name_map:
                raise FileNotFoundError(f"Rendered GIM target not found in CMN.FAT: {gim_key}")
            g_off, g_sz = fat_name_map[gim_key]
            orig_gim = bytes(dat_buf[g_off : g_off + g_sz])
            new_gim = replace_gim_from_png(orig_gim, png_path)
            if len(new_gim) != g_sz:
                raise ValueError(f"GIM size changed for {gim_key}: {len(new_gim)} != {g_sz}")
            dat_buf[g_off : g_off + g_sz] = new_gim
            gim_replaced.append(gim_key)

        # Also replace any stage background GIMs from rendered_map/*.png that are duplicated inside CMN.DAT!
        map_gim_dir_cmn = root / "workspace/graphics/rendered_map"
        if map_gim_dir_cmn.is_dir():
            map_hash_to_png = {p.stem: p for p in map_gim_dir_cmn.glob("*.png")}
            if map_hash_to_png:
                for fname, (g_off, g_sz) in fat_name_map.items():
                    if not fname.upper().endswith(".GIM") or fname in gim_replaced:
                        continue
                    orig_gim = bytes(dat_buf[g_off : g_off + g_sz])
                    h = hashlib.sha256(orig_gim).hexdigest()[:16]
                    if h in map_hash_to_png:
                        new_gim = replace_gim_from_png(orig_gim, map_hash_to_png[h])
                        if len(new_gim) != g_sz:
                            raise ValueError(f"CMN duplicate MAP GIM size changed for {fname}: {len(new_gim)} != {g_sz}")
                        dat_buf[g_off : g_off + g_sz] = new_gim
                        gim_replaced.append(fname)

        # If GIM/08107.GIM is replaced, patch SSD/GAMEOVER.SSD so the 7-char banner renders
        # symmetrically as [blank] 게 임 [space] 오 버 [blank] (positions 2,3,5,6 -> u=0,48,96,144).
        if "GIM/08107.GIM" in gim_replaced and "SSD/GAMEOVER.SSD" in fat_name_map:
            s_off, s_sz = fat_name_map["SSD/GAMEOVER.SSD"]
            ssd_orig = bytes(dat_buf[s_off : s_off + s_sz])
            assert ssd_orig[:4] == b"SSDD"
            # Node offsets for nodes 1..7 are 0x00F2 + (k-1)*0x5C; u,v,w,h,cx,cy start at +6 (12 bytes)
            gameover_nodes = [
                (0x00F2 + 6, (0, 0, 48, 55, 24, 28), (0, 0, 0, 0, 0, 0)),        # pos 1: hidden
                (0x014E + 6, (48, 0, 40, 55, 20, 28), (0, 0, 48, 55, 24, 28)),   # pos 2: 게
                (0x01AA + 6, (88, 0, 40, 55, 20, 28), (48, 0, 48, 55, 24, 28)),  # pos 3: 임
                (0x0206 + 6, (128, 0, 40, 55, 20, 28), (0, 0, 0, 0, 0, 0)),      # pos 4: space
                (0x0262 + 6, (48, 0, 40, 55, 20, 28), (96, 0, 48, 55, 24, 28)),  # pos 5: 오
                (0x02BE + 6, (168, 0, 47, 55, 20, 28), (144, 0, 48, 55, 24, 28)),# pos 6: 버
                (0x031A + 6, (48, 0, 40, 55, 20, 28), (0, 0, 0, 0, 0, 0)),       # pos 7: hidden
            ]
            ssd_writes = [
                ExpectedWrite(
                    f"ssd:GAMEOVER:0x{off:04X}",
                    off,
                    struct.pack("<6H", *exp),
                    struct.pack("<6H", *rep),
                )
                for off, exp, rep in gameover_nodes
            ]
            dat_buf[s_off : s_off + s_sz] = apply_expected_writes(ssd_orig, ssd_writes)

    # Also replace save-data ICON/ICON0.PNG and ICON/PIC0.PNG inside CMN.DAT (updating CMN.FAT entry)
    xmb_dir = root / "workspace/graphics/xmb"
    if xmb_dir.is_dir():
        fat_count_x = struct.unpack_from("<I", fat_buf, 4)[0]
        for xmb_name in ("ICON0.PNG", "PIC0.PNG"):
            xp = xmb_dir / xmb_name
            if not xp.is_file():
                continue
            target_key = f"ICON/{xmb_name}"
            xbytes = xp.read_bytes()
            for fi in range(fat_count_x):
                eo = entry_off + fi * 16
                d_off, d_sz, _, n_off = struct.unpack_from("<IIII", fat_buf, eo)
                n_end = fat_buf.index(b"\x00", n_off)
                if fat_buf[n_off:n_end].decode("ascii", errors="replace") == target_key:
                    if len(xbytes) <= d_sz:
                        dat_buf[d_off : d_off + len(xbytes)] = xbytes
                        dat_buf[d_off + len(xbytes) : d_off + d_sz] = b"\x00" * (d_sz - len(xbytes))
                        new_x_off = d_off
                    else:
                        if len(dat_buf) % 64 != 0:
                            dat_buf.extend(b"\x00" * (64 - (len(dat_buf) % 64)))
                        new_x_off = len(dat_buf)
                        dat_buf.extend(xbytes)
                        if len(dat_buf) % 64 != 0:
                            dat_buf.extend(b"\x00" * (64 - (len(dat_buf) % 64)))
                    struct.pack_into("<II", fat_buf, eo, new_x_off, len(xbytes))
                    break

    # Write CMN.FAT in-place, append CMN.DAT at end of ISO
    iso_out[fat_lba * SECTOR_SIZE : fat_lba * SECTOR_SIZE + fat_size] = fat_buf
    if len(iso_out) % SECTOR_SIZE != 0:
        iso_out.extend(b"\x00" * (SECTOR_SIZE - (len(iso_out) % SECTOR_SIZE)))
    new_dat_lba = len(iso_out) // SECTOR_SIZE
    iso_out.extend(dat_buf)
    if len(iso_out) % SECTOR_SIZE != 0:
        iso_out.extend(b"\x00" * (SECTOR_SIZE - (len(iso_out) % SECTOR_SIZE)))

    struct.pack_into("<I", iso_out, dat_rec + 2, new_dat_lba)
    struct.pack_into(">I", iso_out, dat_rec + 6, new_dat_lba)
    struct.pack_into("<I", iso_out, dat_rec + 10, len(dat_buf))
    struct.pack_into(">I", iso_out, dat_rec + 14, len(dat_buf))

    # 5. Apply any subtitled PMF movie replacements from workspace/graphics/pmf/*.pmf
    pmf_dir = root / "workspace/graphics/pmf"
    pmf_replaced: list[str] = []
    if pmf_dir.is_dir():
        for pmf_path in sorted(pmf_dir.glob("*.pmf")):
            rel_pmf = f"PSP_GAME/USRDIR/PSMF/{pmf_path.name}"
            pmf_rec = find_iso_dir_record_offset(iso_out, rel_pmf)
            pmf_orig_lba = struct.unpack_from("<I", iso_out, pmf_rec + 2)[0]
            pmf_orig_sz = struct.unpack_from("<I", iso_out, pmf_rec + 10)[0]
            pmf_bytes = pmf_path.read_bytes()
            if pmf_bytes[:8] != b"PSMF0015":
                raise ValueError(f"Invalid PSMF0015 magic in {pmf_path}")
            if len(pmf_bytes) <= pmf_orig_sz:
                # Write in-place at original LBA extent (zero ISO LBA shift!)
                base_off = pmf_orig_lba * SECTOR_SIZE
                iso_out[base_off : base_off + len(pmf_bytes)] = pmf_bytes
                iso_out[base_off + len(pmf_bytes) : base_off + pmf_orig_sz] = b"\x00" * (
                    pmf_orig_sz - len(pmf_bytes)
                )
                new_pmf_lba = pmf_orig_lba
            else:
                if len(iso_out) % SECTOR_SIZE != 0:
                    iso_out.extend(b"\x00" * (SECTOR_SIZE - (len(iso_out) % SECTOR_SIZE)))
                new_pmf_lba = len(iso_out) // SECTOR_SIZE
                iso_out.extend(pmf_bytes)
                if len(iso_out) % SECTOR_SIZE != 0:
                    iso_out.extend(b"\x00" * (SECTOR_SIZE - (len(iso_out) % SECTOR_SIZE)))
            struct.pack_into("<I", iso_out, pmf_rec + 2, new_pmf_lba)
            struct.pack_into(">I", iso_out, pmf_rec + 6, new_pmf_lba)
            struct.pack_into("<I", iso_out, pmf_rec + 10, len(pmf_bytes))
            struct.pack_into(">I", iso_out, pmf_rec + 14, len(pmf_bytes))
            pmf_replaced.append(rel_pmf)

    # 6. Apply stage 3D background sign/prop GIM replacements in-place inside MAP/*.DAT
    map_gim_dir = root / "workspace/graphics/rendered_map"
    map_idx_path = root / "workspace/analysis/map_gims_index.json"
    map_gims_replaced = 0
    if map_gim_dir.is_dir() and map_idx_path.is_file():
        map_idx = json.loads(map_idx_path.read_text(encoding="utf-8"))
        hash_to_occs = {item["hash"]: item["occurrences"] for item in map_idx}
        dat_lba_cache: dict[str, tuple[int, int]] = {}
        for png_path in sorted(map_gim_dir.glob("*.png")):
            h = png_path.stem
            if h not in hash_to_occs:
                continue
            for occ in hash_to_occs[h]:
                rel_dat = occ["dat"]
                if rel_dat not in dat_lba_cache:
                    d_rec = find_iso_dir_record_offset(iso_out, rel_dat)
                    dat_lba_cache[rel_dat] = (
                        struct.unpack_from("<I", iso_out, d_rec + 2)[0],
                        struct.unpack_from("<I", iso_out, d_rec + 10)[0],
                    )
                d_lba, _ = dat_lba_cache[rel_dat]
                abs_off = d_lba * SECTOR_SIZE + occ["offset"]
                g_sz = occ["size"]
                orig_gim = bytes(iso_out[abs_off : abs_off + g_sz])
                new_gim = replace_gim_from_png(orig_gim, png_path)
                if len(new_gim) != g_sz:
                    raise ValueError(f"MAP GIM size changed for {rel_dat}+0x{occ['offset']:X}: {len(new_gim)} != {g_sz}")
                iso_out[abs_off : abs_off + g_sz] = new_gim
                map_gims_replaced += 1

    # 7. Patch PSP_GAME/PARAM.SFO TITLE to Korean ("가자! 겐씨 ~석양의 목수 이야기~")
    sfo_rec = find_iso_dir_record_offset(iso_out, "PSP_GAME/PARAM.SFO")
    sfo_lba = struct.unpack_from("<I", iso_out, sfo_rec + 2)[0]
    sfo_sz = struct.unpack_from("<I", iso_out, sfo_rec + 10)[0]
    sfo_buf = bytearray(iso_out[sfo_lba * SECTOR_SIZE : sfo_lba * SECTOR_SIZE + sfo_sz])
    _, _, sfo_key_off, sfo_data_off, sfo_cnt = struct.unpack_from("<4sIIII", sfo_buf, 0)
    ko_title = "가자! 겐씨 ~석양의 목수 이야기~\x00".encode("utf-8")
    for si in range(sfo_cnt):
        koff, dfmt, dlen, dmax, doff = struct.unpack_from("<HHIII", sfo_buf, 20 + si * 16)
        kend = sfo_buf.index(b"\x00", sfo_key_off + koff)
        if sfo_buf[sfo_key_off + koff : kend] == b"TITLE":
            if len(ko_title) > dmax:
                raise ValueError(f"Korean PARAM.SFO TITLE too long: {len(ko_title)} > {dmax}")
            struct.pack_into("<I", sfo_buf, 20 + si * 16 + 4, len(ko_title))
            abs_d = sfo_data_off + doff
            sfo_buf[abs_d : abs_d + dmax] = ko_title + b"\x00" * (dmax - len(ko_title))
            break
    iso_out[sfo_lba * SECTOR_SIZE : sfo_lba * SECTOR_SIZE + sfo_sz] = sfo_buf

    # 8. Replace PSP_GAME/ICON0.PNG and PSP_GAME/PIC0.PNG if Korean XMB images exist
    for xmb_name in ("ICON0.PNG", "PIC0.PNG"):
        icon0_path = root / "workspace/graphics/xmb" / xmb_name
        if icon0_path.is_file():
            icon_rec = find_iso_dir_record_offset(iso_out, f"PSP_GAME/{xmb_name}")
            icon_lba = struct.unpack_from("<I", iso_out, icon_rec + 2)[0]
            icon_orig_sz = struct.unpack_from("<I", iso_out, icon_rec + 10)[0]
            icon_bytes = icon0_path.read_bytes()
            if len(icon_bytes) <= icon_orig_sz:
                base_off = icon_lba * SECTOR_SIZE
                iso_out[base_off : base_off + len(icon_bytes)] = icon_bytes
                iso_out[base_off + len(icon_bytes) : base_off + icon_orig_sz] = b"\x00" * (icon_orig_sz - len(icon_bytes))
                new_icon_lba = icon_lba
            else:
                if len(iso_out) % SECTOR_SIZE != 0:
                    iso_out.extend(b"\x00" * (SECTOR_SIZE - (len(iso_out) % SECTOR_SIZE)))
                new_icon_lba = len(iso_out) // SECTOR_SIZE
                iso_out.extend(icon_bytes)
                if len(iso_out) % SECTOR_SIZE != 0:
                    iso_out.extend(b"\x00" * (SECTOR_SIZE - (len(iso_out) % SECTOR_SIZE)))
            struct.pack_into("<I", iso_out, icon_rec + 2, new_icon_lba)
            struct.pack_into(">I", iso_out, icon_rec + 6, new_icon_lba)
            struct.pack_into("<I", iso_out, icon_rec + 10, len(icon_bytes))
            struct.pack_into(">I", iso_out, icon_rec + 14, len(icon_bytes))

    total_sectors = len(iso_out) // SECTOR_SIZE
    pvd_off = 16 * SECTOR_SIZE
    struct.pack_into("<I", iso_out, pvd_off + 80, total_sectors)
    struct.pack_into(">I", iso_out, pvd_off + 84, total_sectors)

    out_iso = args.out or (
        root / "build" / ("ikuze_gensan_kr_rc.iso" if policy == "release_candidate" else "ikuze_gensan_kr_dev.iso")
    )
    out_iso.parent.mkdir(parents=True, exist_ok=True)
    out_iso.write_bytes(iso_out)
    out_sha = hashlib.sha256(iso_out).hexdigest().upper()

    manifest = {
        "schema_version": 1,
        "input_policy": policy,
        "distributable": policy == "release_candidate" and bprof["font"]["status"] == "approved_release_pgf",
        "source_iso_sha256": iso_sha,
        "output_iso_path": out_iso.relative_to(root).as_posix() if out_iso.is_relative_to(root) else str(out_iso),
        "output_iso_size": len(iso_out),
        "output_iso_sha256": out_sha,
        "font": {
            "status": bprof["font"]["status"],
            "pgf_name": pgf_path.name,
            "pgf_size": len(pgf_bytes),
            "pgf_sha256": pgf_sha,
            "jis2ucs_mapped_syllables": len(codec.jis_to_ucs),
        },
        "totals": {
            "translated_entries": sum(r["translated"] for r in file_reports),
            "untranslated_entries": sum(r["untranslated"] for r in file_reports),
            "relocated_entries": sum(r["relocated"] for r in file_reports),
            "replaced_gims": len(gim_replaced),
            "replaced_map_gims": map_gims_replaced,
            "replaced_pmfs": len(pmf_replaced),
        },
        "replaced_gims": gim_replaced,
        "replaced_pmfs": pmf_replaced,
        "files": file_reports,
    }
    manifest_path = root / "build" / "build_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Product build PASS (policy={policy})")
    print(f"  Output ISO: {out_iso} ({len(iso_out):,} bytes, sha256={out_sha[:16]}..)")
    print(f"  Totals:     {manifest['totals']}")
    print(f"  Manifest:   {manifest_path}")


if __name__ == "__main__":
    main()
