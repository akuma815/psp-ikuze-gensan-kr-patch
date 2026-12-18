"""Pointer-first lossless text extractor for BOOT.BIN and 14 MAP MWo3 overlays.

Produces:
  - workspace/translation/text_ssot.json   (authoritative translation SSOT)
  - workspace/translation/text_ssot.csv    (derived read-only view)
  - workspace/analysis/text_map.json       (denominator, volume, token & pointer catalog)
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import struct
from collections import Counter
from pathlib import Path

TOKEN_RE = re.compile(r"\$[0-9a-zA-Z]{2}")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def has_jp_or_fw_char(text: str) -> bool:
    for ch in text:
        o = ord(ch)
        if (
            0x3040 <= o <= 0x30FF  # Hiragana / Katakana
            or 0x4E00 <= o <= 0x9FFF  # CJK Unified Ideographs
            or 0xFF01 <= o <= 0xFF5E  # Fullwidth ASCII / punctuation
            or ch in "。、「」『』・ー〜～…！？（）【】★☆♪♂♀"
        ):
            return True
    return False


def is_clean_text_bytes(raw: bytes) -> bool:
    if not raw:
        return False
    return all(b >= 0x20 or b in (0x0A, 0x0D, 0x09) for b in raw)


def collect_refs(
    buf: bytes,
    text_va: int,
    text_fo: int,
    text_sz: int,
    data_va: int,
    data_fo: int,
    data_sz: int,
) -> tuple[dict[int, list[int]], dict[int, list[list[int]]]]:
    """Collect all 4-byte aligned .data pointers and .text lui+addiu/ori refs targeting .data."""
    data_ptrs: dict[int, list[int]] = {}
    data_end_va = data_va + data_sz
    for off in range(data_fo, data_fo + data_sz - 3, 4):
        val = struct.unpack_from("<I", buf, off)[0]
        if data_va <= val < data_end_va:
            data_ptrs.setdefault(val, []).append(off)

    code_ptrs: dict[int, list[list[int]]] = {}
    last_lui: dict[int, tuple[int, int]] = {}
    for off in range(text_fo, text_fo + text_sz, 4):
        w = struct.unpack_from("<I", buf, off)[0]
        op = w >> 26
        if op == 0x0F:  # lui
            rt = (w >> 16) & 0x1F
            last_lui[rt] = (off, (w & 0xFFFF) << 16)
        elif op in (0x09, 0x0D):  # addiu, ori
            rs = (w >> 21) & 0x1F
            if rs in last_lui:
                lui_off, hi = last_lui[rs]
                if off - lui_off <= 64:
                    imm = w & 0xFFFF
                    if op == 0x09 and imm >= 0x8000:
                        imm -= 0x10000
                    va = (hi + imm) & 0xFFFFFFFF
                    if data_va <= va < data_end_va:
                        code_ptrs.setdefault(va, []).append([lui_off, off])
    return data_ptrs, code_ptrs


def classify_string(raw: bytes, allow_utf8: bool) -> tuple[str, str] | None:
    """Return (encoding, decoded_text) or None if not a valid Japanese/UI text string."""
    if not is_clean_text_bytes(raw):
        return None

    # Check UTF-8 first only for known UTF-8 savedata/system strings (3-byte JP sequences)
    if allow_utf8 and any(0xE3 <= b <= 0xEF for b in raw):
        try:
            txt_u8 = raw.decode("utf-8")
            # Ensure genuine multi-byte UTF-8 JP characters (not pure ASCII)
            if any(ord(c) >= 0x3000 for c in txt_u8) and raw == txt_u8.encode("utf-8"):
                # Disambiguate from CP932: valid UTF-8 with kana/kanji/TM that fails clean CP932 or has ™
                jp_u8 = sum(1 for c in txt_u8 if 0x3040 <= ord(c) <= 0x9FFF)
                if jp_u8 >= 2:
                    return ("utf8", txt_u8)
        except UnicodeDecodeError:
            pass

    # Check Shift-JIS (CP932)
    try:
        txt = raw.decode("cp932")
    except UnicodeDecodeError:
        return None
    if not has_jp_or_fw_char(txt):
        return None
    # Reject strings with halfwidth katakana noise unless genuine (almost all game text is fullwidth)
    hw_kata = sum(1 for c in txt if 0xFF61 <= ord(c) <= 0xFF9F)
    if hw_kata > 0:
        return None
    # Reject single rare kanji with ASCII binary punctuation (e.g., 2-byte float fragment)
    if len(raw) <= 3 and not any(0x3040 <= ord(c) <= 0x30FF for c in txt):
        # Allow legitimate 1-kanji UI labels like '匠' or '源' only if exact 2 bytes (no trailing ASCII)
        if len(raw) != 2:
            return None
    # Must round-trip identically under cp932
    try:
        if txt.encode("cp932") != raw:
            return None
    except UnicodeEncodeError:
        return None
    return ("sjis", txt)


def extract_from_binary(
    rel_path: str,
    prefix: str,
    buf: bytes,
    text_va: int,
    text_fo: int,
    text_sz: int,
    data_va: int,
    data_fo: int,
    data_sz: int,
    allow_utf8: bool,
) -> tuple[list[dict], dict]:
    data_ptrs, code_ptrs = collect_refs(buf, text_va, text_fo, text_sz, data_va, data_fo, data_sz)
    all_vas = sorted(set(data_ptrs.keys()) | set(code_ptrs.keys()))

    entries: list[dict] = []
    seq_by_enc: Counter[str] = Counter()
    rejected_ptr_targets = 0

    for va in all_vas:
        fo = data_fo + (va - data_va)
        end = buf.find(b"\x00", fo, data_fo + data_sz)
        if end == -1 or end == fo:
            rejected_ptr_targets += 1
            continue
        raw = buf[fo:end]
        res = classify_string(raw, allow_utf8=allow_utf8)
        if res is None:
            rejected_ptr_targets += 1
            continue
        enc, text = res
        seq_by_enc[enc] += 1

        # Measure trailing NUL padding up to next 4-byte boundary or next non-NUL byte
        pad_end = end + 1
        while pad_end < data_fo + data_sz and buf[pad_end] == 0:
            pad_end += 1
        # Conservative aligned slot (keep at least 1 NUL; don't consume next string's leading NUL if any)
        padded_slot = pad_end - fo

        tokens = TOKEN_RE.findall(text)
        nl_count = text.count("\n")

        if prefix == "BOOT":
            entry_id = f"BOOT_{enc.upper()}_{seq_by_enc[enc]:04d}"
        else:
            entry_id = f"{prefix}_{seq_by_enc[enc]:04d}"

        d_refs = data_ptrs.get(va, [])
        c_refs = code_ptrs.get(va, [])

        entries.append(
            {
                "id": entry_id,
                "source_file": rel_path,
                "encoding": enc,
                "file_offset": fo,
                "va": f"0x{va:08X}",
                "raw_len": len(raw),
                "slot_bytes": len(raw) + 1,
                "padded_slot_bytes": padded_slot,
                "shared_tail_of": None,
                "raw_hex": raw.hex(),
                "source_sha256_8": sha256_bytes(raw)[:8],
                "source_text": text,
                "tokens": tokens,
                "newline_count": nl_count,
                "data_ptr_offsets": [f"0x{o:06X}" for o in d_refs],
                "code_xref_offsets": [[f"0x{a:06X}", f"0x{b:06X}"] for a, b in c_refs],
                "ref_count": len(d_refs) + len(c_refs),
                "status": "untranslated",
                "translation": "",
                "notes": "",
            }
        )

    # Mark shared-tail / interior-string overlaps explicitly
    for i in range(1, len(entries)):
        prev = entries[i - 1]
        cur = entries[i]
        prev_end = prev["file_offset"] + prev["slot_bytes"]
        cur_end = cur["file_offset"] + cur["slot_bytes"]
        if cur["file_offset"] < prev_end and cur_end == prev_end:
            cur["shared_tail_of"] = prev["id"]

    summary = {
        "source_file": rel_path,
        "file_size": len(buf),
        "file_sha256": sha256_bytes(buf),
        "pointer_targets_scanned": len(all_vas),
        "extracted_count": len(entries),
        "sjis_count": seq_by_enc["sjis"],
        "utf8_count": seq_by_enc["utf8"],
        "source_chars": sum(len(e["source_text"]) for e in entries),
        "source_bytes": sum(e["raw_len"] for e in entries),
        "non_text_ptr_targets_excluded": rejected_ptr_targets,
    }
    return entries, summary


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    extracted = root / "extracted"
    profile = json.loads((root / "workspace/config/source_profile.json").read_text(encoding="utf-8"))

    all_entries: list[dict] = []
    file_summaries: list[dict] = []

    # 1. BOOT.BIN
    boot_rel = "PSP_GAME/SYSDIR/BOOT.BIN"
    boot_buf = (extracted / boot_rel).read_bytes()
    assert boot_buf[:4] == b"\x7fELF"
    # Confirmed ELF sections: .text addr=0x08900000 off=0x634 size=1411676; .data addr=0x08A5A350 off=0x15A984 size=390192
    b_entries, b_sum = extract_from_binary(
        rel_path=boot_rel,
        prefix="BOOT",
        buf=boot_buf,
        text_va=0x08900000,
        text_fo=0x634,
        text_sz=1411676,
        data_va=0x08A5A350,
        data_fo=0x15A984,
        data_sz=390192,
        allow_utf8=True,
    )
    all_entries.extend(b_entries)
    file_summaries.append(b_sum)

    # 2. All 14 MAP MWo3 overlays
    map_bins = sorted((extracted / "PSP_GAME/USRDIR/MAP").rglob("*.BIN"))
    for mb in map_bins:
        rel = mb.relative_to(extracted).as_posix()
        buf = mb.read_bytes()
        assert buf[:4] == b"MWo3", f"Unexpected magic in {rel}"
        base, t_sz, d_sz = struct.unpack_from("<III", buf, 8)
        t_fo = 0x40
        d_fo = 0x40 + t_sz
        assert d_fo + d_sz == len(buf), f"MWo3 size mismatch in {rel}"
        prefix = mb.stem  # e.g. M_01_01_02
        m_entries, m_sum = extract_from_binary(
            rel_path=rel,
            prefix=prefix,
            buf=buf,
            text_va=base + t_fo,
            text_fo=t_fo,
            text_sz=t_sz,
            data_va=base + d_fo,
            data_fo=d_fo,
            data_sz=d_sz,
            allow_utf8=False,
        )
        all_entries.extend(m_entries)
        file_summaries.append(m_sum)

    # Compute logical vs physical volume and token catalog
    unique_texts = {}
    token_counts: Counter[str] = Counter()
    for e in all_entries:
        unique_texts.setdefault((e["encoding"], e["source_text"]), []).append(e["id"])
        for tok in e["tokens"]:
            token_counts[tok] += 1

    token_catalog = {}
    for tok, cnt in sorted(token_counts.items()):
        if tok in ("$e0", "$e1", "$e2", "$e4", "$e5", "$ec", "$ed"):
            role = "variable_substitution"
            policy = "preserve"
        else:
            role = "inline_format_or_icon_code_hypothesis"
            policy = "preserve"
        token_catalog[tok] = {
            "count": cnt,
            "byte_width": 3,
            "policy": policy,
            "role": role,
        }

    ssot = {
        "schema_version": 1,
        "source_profile": {
            "profile_id": profile["profile_id"],
            "disc_id": profile["disc_id"],
            "disc_version": profile["disc_version"],
            "iso_sha256": profile["sha256"],
        },
        "protected_fields": [
            "id",
            "source_file",
            "encoding",
            "file_offset",
            "va",
            "raw_len",
            "slot_bytes",
            "padded_slot_bytes",
            "raw_hex",
            "source_sha256_8",
            "source_text",
            "tokens",
            "newline_count",
            "data_ptr_offsets",
            "code_xref_offsets",
            "ref_count",
        ],
        "entry_count": len(all_entries),
        "unique_logical_count": len(unique_texts),
        "entries": all_entries,
    }

    text_map = {
        "schema_version": 1,
        "source_profile": ssot["source_profile"],
        "denominator_status": {
            "boot_and_map_overlays": "established_pointer_first",
            "gim_graphics_text": "unresolved_separate_scope",
            "pmf_video_text": "unresolved_separate_scope",
        },
        "totals": {
            "files": len(file_summaries),
            "physical_entries": len(all_entries),
            "unique_logical_strings": len(unique_texts),
            "duplicate_entries": len(all_entries) - len(unique_texts),
            "sjis_entries": sum(1 for e in all_entries if e["encoding"] == "sjis"),
            "utf8_entries": sum(1 for e in all_entries if e["encoding"] == "utf8"),
            "total_source_chars": sum(len(e["source_text"]) for e in all_entries),
            "unique_source_chars": sum(len(t) for _, t in unique_texts.keys()),
            "total_source_bytes": sum(e["raw_len"] for e in all_entries),
        },
        "control_tokens": token_catalog,
        "files": file_summaries,
    }

    ssot_path = root / "workspace/translation/text_ssot.json"
    ssot_path.parent.mkdir(parents=True, exist_ok=True)
    ssot_path.write_text(json.dumps(ssot, indent=2, ensure_ascii=False), encoding="utf-8")

    map_path = root / "workspace/analysis/text_map.json"
    map_path.parent.mkdir(parents=True, exist_ok=True)
    map_path.write_text(json.dumps(text_map, indent=2, ensure_ascii=False), encoding="utf-8")

    # Derived read-only CSV view
    csv_path = root / "workspace/translation/text_ssot.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "id",
                "source_file",
                "encoding",
                "file_offset",
                "slot_bytes",
                "ref_count",
                "tokens",
                "status",
                "source_text",
                "translation",
            ]
        )
        for e in all_entries:
            w.writerow(
                [
                    e["id"],
                    e["source_file"],
                    e["encoding"],
                    f"0x{e['file_offset']:06X}",
                    e["slot_bytes"],
                    e["ref_count"],
                    " ".join(e["tokens"]),
                    e["status"],
                    e["source_text"],
                    e["translation"],
                ]
            )

    print("=== Extraction Summary ===")
    print(json.dumps(text_map["totals"], indent=2))
    print("\nPer-file counts:")
    for fs in file_summaries:
        print(
            f"  {fs['source_file']:42s} extracted={fs['extracted_count']:4d} "
            f"(sjis={fs['sjis_count']:4d}, utf8={fs['utf8_count']:2d})  chars={fs['source_chars']:6,d}"
        )
    print(f"\nControl tokens ({len(token_catalog)}): {list(token_catalog.keys())}")
    print(f"Wrote SSOT: {ssot_path}")
    print(f"Wrote Map:  {map_path}")
    print(f"Wrote CSV:  {csv_path}")


if __name__ == "__main__":
    main()
