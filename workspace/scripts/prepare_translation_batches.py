"""Split unique logical strings from text_ssot.json into scene-ordered translation batches."""

from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

BATCH_SIZE = 125


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    ssot = json.loads((root / "workspace/translation/text_ssot.json").read_text(encoding="utf-8"))
    entries = ssot["entries"]

    # Deduplicate by (encoding, source_text) while preserving first-occurrence scene order
    unique: OrderedDict[tuple[str, str], dict] = OrderedDict()
    for e in entries:
        key = (e["encoding"], e["source_text"])
        if key not in unique:
            unique[key] = {
                "uid": f"U{len(unique) + 1:04d}",
                "encoding": e["encoding"],
                "source_file": e["source_file"],
                "first_id": e["id"],
                "ids": [e["id"]],
                "source_text": e["source_text"],
                "tokens": e["tokens"],
                "newline_count": e["newline_count"],
                "min_slot_bytes": e["slot_bytes"],
                "code_only": bool(e["code_xref_offsets"] and not e["data_ptr_offsets"]),
                "translation": "",
            }
        else:
            rec = unique[key]
            rec["ids"].append(e["id"])
            rec["min_slot_bytes"] = min(rec["min_slot_bytes"], e["slot_bytes"])
            if e["code_xref_offsets"] and not e["data_ptr_offsets"]:
                rec["code_only"] = True

    items = list(unique.values())
    out_dir = root / "workspace/translation/batches"
    out_dir.mkdir(parents=True, exist_ok=True)
    # Clean old batch source files
    for old in out_dir.glob("batch_*.json"):
        if not old.name.endswith("_ko.json"):
            old.unlink()

    num_batches = (len(items) + BATCH_SIZE - 1) // BATCH_SIZE
    manifest = []
    for b in range(num_batches):
        chunk = items[b * BATCH_SIZE : (b + 1) * BATCH_SIZE]
        bname = f"batch_{b + 1:02d}"
        bpath = out_dir / f"{bname}.json"
        bpath.write_text(
            json.dumps(
                {
                    "batch_id": bname,
                    "count": len(chunk),
                    "items": chunk,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        manifest.append(
            {
                "batch_id": bname,
                "count": len(chunk),
                "first_uid": chunk[0]["uid"],
                "last_uid": chunk[-1]["uid"],
                "first_file": chunk[0]["source_file"],
                "last_file": chunk[-1]["source_file"],
            }
        )

    (out_dir / "manifest.json").write_text(
        json.dumps({"total_unique": len(items), "batches": manifest}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Prepared {num_batches} batches ({len(items)} unique logical strings) in {out_dir}")
    for m in manifest:
        print(
            f"  {m['batch_id']}: {m['count']:3d} items ({m['first_uid']}..{m['last_uid']})  "
            f"[{Path(m['first_file']).name} -> {Path(m['last_file']).name}]"
        )


if __name__ == "__main__":
    main()
