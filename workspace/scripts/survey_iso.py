"""Extract PSP ISO9660 filesystem and collect initial inventory metadata.

Usage:
    py -B workspace/scripts/survey_iso.py [--iso PATH] [--extract]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from collections import Counter
from pathlib import Path

SECTOR_SIZE = 2048


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def parse_iso9660(iso_path: Path) -> tuple[dict, list[dict]]:
    entries: list[dict] = []
    with iso_path.open("rb") as f:
        # Locate Primary Volume Descriptor starting at sector 16
        pvd = None
        for sec in range(16, 32):
            f.seek(sec * SECTOR_SIZE)
            buf = f.read(SECTOR_SIZE)
            if len(buf) < SECTOR_SIZE:
                break
            vtype = buf[0]
            ident = buf[1:6]
            if ident != b"CD001":
                continue
            if vtype == 1:
                pvd = buf
                break
            if vtype == 255:
                break
        if pvd is None:
            raise ValueError("ISO9660 Primary Volume Descriptor not found")

        pvd_info = {
            "system_id": pvd[8:40].decode("ascii", errors="replace").strip(),
            "volume_id": pvd[40:72].decode("ascii", errors="replace").strip(),
            "volume_space_sectors": struct.unpack_from("<I", pvd, 80)[0],
            "logical_block_size": struct.unpack_from("<H", pvd, 128)[0],
            "application_id": pvd[574:702].decode("ascii", errors="replace").strip(),
        }

        root_rec = pvd[156 : 156 + pvd[156]]
        root_lba = struct.unpack_from("<I", root_rec, 2)[0]
        root_size = struct.unpack_from("<I", root_rec, 10)[0]

        def walk_dir(lba: int, size: int, prefix: str) -> None:
            f.seek(lba * SECTOR_SIZE)
            data = f.read(size)
            pos = 0
            while pos < len(data):
                rec_len = data[pos]
                if rec_len == 0:
                    # Advance to next sector boundary
                    next_sec = ((pos // SECTOR_SIZE) + 1) * SECTOR_SIZE
                    if next_sec >= len(data):
                        break
                    pos = next_sec
                    continue
                rec = data[pos : pos + rec_len]
                pos += rec_len

                ext_lba = struct.unpack_from("<I", rec, 2)[0]
                ext_size = struct.unpack_from("<I", rec, 10)[0]
                flags = rec[25]
                name_len = rec[32]
                raw_name = rec[33 : 33 + name_len]

                if raw_name in (b"\x00", b"\x01"):
                    continue

                name = raw_name.decode("ascii", errors="replace")
                if ";" in name:
                    name = name.split(";", 1)[0]
                if name.endswith("."):
                    name = name[:-1]

                rel_path = f"{prefix}/{name}" if prefix else name
                is_dir = bool(flags & 0x02)
                if is_dir:
                    walk_dir(ext_lba, ext_size, rel_path)
                else:
                    f.seek(ext_lba * SECTOR_SIZE)
                    head = f.read(min(16, ext_size))
                    entries.append(
                        {
                            "path": rel_path,
                            "lba": ext_lba,
                            "offset": ext_lba * SECTOR_SIZE,
                            "size": ext_size,
                            "flags": flags,
                            "magic_hex": head[:8].hex(),
                            "magic_ascii": "".join(
                                chr(b) if 32 <= b < 127 else "." for b in head[:8]
                            ),
                        }
                    )

        walk_dir(root_lba, root_size, "")

    entries.sort(key=lambda e: e["lba"])
    return pvd_info, entries


def parse_param_sfo(data: bytes) -> dict[str, object]:
    if len(data) < 20 or data[:4] != b"\x00PSF":
        raise ValueError("Invalid PARAM.SFO magic")
    key_table_start, data_table_start, entry_count = struct.unpack_from("<III", data, 8)
    result: dict[str, object] = {}
    for i in range(entry_count):
        off = 20 + i * 16
        key_off, fmt, data_len, data_max, data_off = struct.unpack_from("<HHIII", data, off)
        k_start = key_table_start + key_off
        k_end = data.index(b"\x00", k_start)
        key = data[k_start:k_end].decode("ascii", errors="replace")
        v_start = data_table_start + data_off
        raw_val = data[v_start : v_start + data_len]
        if fmt == 0x0204:  # UTF-8 null-terminated
            val: object = raw_val.rstrip(b"\x00").decode("utf-8", errors="replace")
        elif fmt == 0x0004:  # UTF-8 non-null-terminated
            val = raw_val.decode("utf-8", errors="replace")
        elif fmt == 0x0404 and len(raw_val) == 4:  # uint32
            val = struct.unpack("<I", raw_val)[0]
        else:
            val = raw_val.hex()
        result[key] = val
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract PSP ISO and build inventory")
    parser.add_argument("--iso", type=Path, default=None, help="Override source ISO path")
    parser.add_argument("--extract", action="store_true", help="Extract all files to extracted/")
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[2]
    profile_path = project_root / "workspace" / "config" / "source_profile.json"
    profile = json.loads(profile_path.read_text(encoding="utf-8"))

    iso_path = args.iso if args.iso else (project_root / profile["default_relative_path"])
    if not iso_path.is_file():
        raise FileNotFoundError(f"Source ISO not found: {iso_path}")

    actual_size = iso_path.stat().st_size
    actual_sha256 = sha256_file(iso_path)
    if actual_size != profile["size_bytes"] or actual_sha256 != profile["sha256"]:
        raise ValueError(
            f"Source ISO mismatch: got size={actual_size} sha256={actual_sha256}, "
            f"expected size={profile['size_bytes']} sha256={profile['sha256']}"
        )

    pvd_info, entries = parse_iso9660(iso_path)

    extracted_root = project_root / "extracted"
    if args.extract:
        with iso_path.open("rb") as f:
            for e in entries:
                out_path = extracted_root / Path(e["path"])
                out_path.parent.mkdir(parents=True, exist_ok=True)
                f.seek(e["offset"])
                out_path.write_bytes(f.read(e["size"]))

    umd_data = None
    param_sfo = None
    with iso_path.open("rb") as f:
        for e in entries:
            if e["path"] == "UMD_DATA.BIN":
                f.seek(e["offset"])
                umd_data = f.read(e["size"]).decode("ascii", errors="replace").strip()
            elif e["path"] == "PSP_GAME/PARAM.SFO":
                f.seek(e["offset"])
                param_sfo = parse_param_sfo(f.read(e["size"]))

    ext_counts = Counter(Path(e["path"]).suffix.lower() or "(none)" for e in entries)
    magic_counts = Counter(e["magic_ascii"] for e in entries)

    report = {
        "source": {
            "profile_id": profile["profile_id"],
            "size_bytes": actual_size,
            "sha256": actual_sha256,
        },
        "pvd": pvd_info,
        "umd_data": umd_data,
        "param_sfo": param_sfo,
        "file_count": len(entries),
        "total_file_bytes": sum(e["size"] for e in entries),
        "extensions": dict(ext_counts.most_common()),
        "top_magics": dict(magic_counts.most_common(25)),
        "files": entries,
    }

    out_json = project_root / "workspace" / "analysis" / "iso_inventory.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"UMD_DATA.BIN: {umd_data}")
    print(f"PARAM.SFO: {json.dumps(param_sfo, ensure_ascii=False)}")
    print(f"Files: {len(entries)}, Total bytes: {report['total_file_bytes']:,}")
    print(f"Extensions: {dict(ext_counts.most_common())}")
    print("\n--- File list (first 60) ---")
    for e in entries[:60]:
        print(f"  LBA={e['lba']:6d}  size={e['size']:10d}  [{e['magic_ascii']}]  {e['path']}")
    if len(entries) > 60:
        print(f"  ... ({len(entries) - 60} more files in {out_json.name})")


if __name__ == "__main__":
    main()
