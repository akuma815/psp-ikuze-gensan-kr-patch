"""Survey all GIM textures in CMN.DAT (1,270) and MAP/*.DAT (904) and convert UI groups to PNG."""

from __future__ import annotations

import json
import struct
import subprocess
from collections import Counter
from pathlib import Path

GIM_FORMATS = {
    0: "RGBA5650",
    1: "RGBA5551",
    2: "RGBA4444",
    3: "RGBA8888",
    4: "INDEX4",
    5: "INDEX8",
    6: "INDEX16",
    7: "INDEX32",
}


def parse_gim_info(blob: bytes) -> dict:
    """Parse PSP GIM (MIG.00.1PSP) image chunk header."""
    if len(blob) < 32 or blob[:8] != b"MIG.00.1":
        return {"error": "bad_magic"}
    pos = 16  # skip 16-byte file header
    width = height = bpp = fmt = order = 0
    has_palette = False
    while pos + 16 <= len(blob):
        ctype, unk, next_off, child_off, data_off = struct.unpack_from("<HHIII", blob, pos)
        if ctype == 0x04:  # IMAGE chunk
            d = pos + data_off
            if d + 20 <= len(blob):
                # GIM image header: u16 header_size, u16 unused, u16 format, u16 order, u16 width, u16 height, u16 bpp
                _, _, fmt, order, width, height, bpp = struct.unpack_from("<HHHHHHH", blob, d)
        elif ctype == 0x05:  # PALETTE chunk
            has_palette = True
        if ctype in (0x02, 0x03) and child_off:
            pos += child_off
        elif next_off:
            pos += next_off
        else:
            break
    return {
        "format": GIM_FORMATS.get(fmt, f"UNK_{fmt}"),
        "swizzled": bool(order),
        "width": width,
        "height": height,
        "bpp": bpp,
        "has_palette": has_palette,
    }


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    cmn_inv = json.loads((root / "workspace/analysis/cmn_inventory.json").read_text(encoding="utf-8"))
    cmn_dat = root / "extracted/PSP_GAME/USRDIR/CMN.DAT"
    gimconv = (root / "../../Tools/GimConv/GimConv.exe").resolve()
    assert gimconv.is_file(), f"GimConv not found: {gimconv}"

    work_raw = root / "work/gim_survey/raw"
    work_png = root / "work/gim_survey/png"
    work_raw.mkdir(parents=True, exist_ok=True)
    work_png.mkdir(parents=True, exist_ok=True)

    fmt_counts: Counter[str] = Counter()
    group_stats: dict[str, dict] = {}
    catalog_entries = []

    ui_groups = {"00", "01", "02", "03", "04", "05", "06", "19"}
    extracted_ui: list[tuple[str, Path]] = []

    with cmn_dat.open("rb") as df:
        for e in cmn_inv["cmn_entries"]:
            if not e["name"].startswith("GIM/"):
                continue
            df.seek(e["offset"])
            blob = df.read(e["size"])
            info = parse_gim_info(blob)
            fmt_counts[info.get("format", "err")] += 1
            stem = Path(e["name"]).stem
            grp = stem[:2] if stem.isdigit() else stem.split("_")[0]
            gs = group_stats.setdefault(grp, {"count": 0, "min_name": stem, "max_name": stem, "samples": []})
            gs["count"] += 1
            gs["min_name"] = min(gs["min_name"], stem)
            gs["max_name"] = max(gs["max_name"], stem)
            if len(gs["samples"]) < 4:
                gs["samples"].append(f"{stem}({info.get('width')}x{info.get('height')},{info.get('format')})")

            catalog_entries.append(
                {
                    "container": "CMN.DAT",
                    "name": e["name"],
                    "group": grp,
                    "size": e["size"],
                    **info,
                    "catalog_state": "uninvestigated",
                }
            )
            if grp in ui_groups:
                raw_path = work_raw / f"{stem}.gim"
                raw_path.write_bytes(blob)
                extracted_ui.append((stem, raw_path))

    # Convert UI groups (246 GIMs) to PNG using GimConv
    print(f"Converting {len(extracted_ui)} UI-group GIMs (00..06, 19) to PNG via GimConv...")
    conv_ok = 0
    for stem, raw_path in extracted_ui:
        png_path = work_png / f"{stem}.png"
        if not png_path.exists():
            res = subprocess.run(
                [str(gimconv), str(raw_path), "-o", str(png_path)],
                capture_output=True,
                text=True,
            )
            if res.returncode == 0 and png_path.is_file():
                conv_ok += 1
        else:
            conv_ok += 1

    print(f"Converted {conv_ok}/{len(extracted_ui)} UI GIMs to PNG.")
    print(f"CMN.DAT GIM formats: {dict(fmt_counts.most_common())}")
    print("\nCMN.DAT GIM groups:")
    for grp, gs in sorted(group_stats.items()):
        print(f"  {grp}xxx ({gs['count']:3d}): {gs['min_name']}..{gs['max_name']}  samples={gs['samples']}")

    # Also check MAP/*.DAT GIM naming patterns
    map_names_sample = []
    map_gims_count = 0
    for mf in sorted((root / "extracted/PSP_GAME/USRDIR/MAP").rglob("*.FAT")):
        data = mf.read_bytes()
        cnt = struct.unpack_from("<I", data, 4)[0]
        eoff = struct.unpack_from("<I", data, 0xF4)[0]
        for i in range(cnt):
            _, _, _, noff = struct.unpack_from("<IIII", data, eoff + i * 16)
            name = data[noff : data.index(b"\x00", noff)].decode("ascii", errors="replace")
            if name.startswith("GIM/"):
                map_gims_count += 1
                if len(map_names_sample) < 15:
                    map_names_sample.append(f"{mf.stem}/{name}")
    print(f"\nMAP/*.DAT GIM count: {map_gims_count}, samples: {map_names_sample[:10]}")

    out_path = root / "workspace/analysis/gim_catalog.json"
    out_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "cmn_gim_count": len(catalog_entries),
                "map_gim_count": map_gims_count,
                "formats": dict(fmt_counts.most_common()),
                "groups": group_stats,
                "entries": catalog_entries,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Saved GIM catalog to {out_path}")


if __name__ == "__main__":
    main()
