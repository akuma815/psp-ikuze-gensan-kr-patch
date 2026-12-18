"""Enumerate all entries across CMN.FAT/DAT and all MAP FAT/DAT archives."""

from __future__ import annotations

import json
import struct
from collections import Counter, defaultdict
from pathlib import Path


def read_fat(fat_path: Path) -> list[dict]:
    data = fat_path.read_bytes()
    if data[:4] != b"FAT ":
        raise ValueError(f"Bad FAT magic: {fat_path}")
    count = struct.unpack_from("<I", data, 4)[0]
    entry_off = struct.unpack_from("<I", data, 0xF4)[0]
    entries = []
    for i in range(count):
        off = entry_off + i * 16
        dat_off, size, flags, name_off = struct.unpack_from("<IIII", data, off)
        end = data.index(b"\x00", name_off)
        name = data[name_off:end].decode("ascii", errors="replace")
        entries.append(
            {
                "index": i,
                "name": name,
                "offset": dat_off,
                "size": size,
                "flags": flags,
            }
        )
    return entries


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    extracted = root / "extracted" / "PSP_GAME" / "USRDIR"

    cmn_entries = read_fat(extracted / "CMN.FAT")
    cmn_dat = extracted / "CMN.DAT"

    dir_counts: Counter[str] = Counter()
    ext_counts: Counter[str] = Counter()
    dir_ext_bytes: defaultdict[str, int] = defaultdict(int)
    dir_samples: defaultdict[str, list[str]] = defaultdict(list)

    with cmn_dat.open("rb") as df:
        for e in cmn_entries:
            p = Path(e["name"])
            top_dir = p.parts[0] if len(p.parts) > 1 else "(root)"
            ext = p.suffix.lower() or "(none)"
            dir_counts[top_dir] += 1
            ext_counts[ext] += 1
            dir_ext_bytes[f"{top_dir}/{ext}"] += e["size"]
            if len(dir_samples[top_dir]) < 8:
                df.seek(e["offset"])
                head = df.read(min(8, e["size"]))
                magic = "".join(chr(b) if 32 <= b < 127 else "." for b in head)
                dir_samples[top_dir].append(f"{e['name']} ({e['size']:,}B, [{magic}])")

    print(f"=== CMN.FAT: {len(cmn_entries):,} entries ===")
    print("Top directories:")
    for d, c in dir_counts.most_common():
        print(f"  {d:20s}: {c:5d} files")
    print("\nExtensions:")
    for ext, c in ext_counts.most_common():
        print(f"  {ext:12s}: {c:5d} files")
    print("\nSamples per top directory:")
    for d, samples in sorted(dir_samples.items()):
        print(f"  [{d}]")
        for s in samples:
            print(f"    {s}")

    # Also summarize all MAP FAT files
    map_fats = sorted((extracted / "MAP").rglob("*.FAT"))
    map_ext_counts: Counter[str] = Counter()
    map_dir_counts: Counter[str] = Counter()
    map_total = 0
    for mf in map_fats:
        ents = read_fat(mf)
        map_total += len(ents)
        for e in ents:
            p = Path(e["name"])
            top_dir = p.parts[0] if len(p.parts) > 1 else "(root)"
            ext = p.suffix.lower() or "(none)"
            map_dir_counts[top_dir] += 1
            map_ext_counts[ext] += 1

    print(f"\n=== MAP FATs ({len(map_fats)} archives, {map_total:,} entries total) ===")
    print("Top directories:", dict(map_dir_counts.most_common()))
    print("Extensions:", dict(map_ext_counts.most_common()))

    # Save full CMN index for downstream scripts
    out_path = root / "workspace" / "analysis" / "cmn_inventory.json"
    out_path.write_text(
        json.dumps(
            {
                "cmn_count": len(cmn_entries),
                "dir_counts": dict(dir_counts.most_common()),
                "ext_counts": dict(ext_counts.most_common()),
                "map_archive_count": len(map_fats),
                "map_entry_count": map_total,
                "map_dir_counts": dict(map_dir_counts.most_common()),
                "map_ext_counts": dict(map_ext_counts.most_common()),
                "cmn_entries": cmn_entries,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"\nSaved full CMN index to {out_path}")


if __name__ == "__main__":
    main()
