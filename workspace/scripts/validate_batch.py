"""Validate a single translated batch file batch_XX_ko.json against batch_XX.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from kr_encoding import HangulSjisCodec, validate_tokens


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: py -B workspace/scripts/validate_batch.py batch_01")
        raise SystemExit(2)
    bid = sys.argv[1]
    root = Path(__file__).resolve().parents[2]
    bdir = root / "workspace/translation/batches"
    src = json.loads((bdir / f"{bid}.json").read_text(encoding="utf-8"))
    ko_path = bdir / f"{bid}_ko.json"
    if not ko_path.is_file():
        raise FileNotFoundError(ko_path)
    ko = json.loads(ko_path.read_text(encoding="utf-8"))
    ko_map = {item["uid"]: item for item in ko.get("items", [])}
    codec = HangulSjisCodec()
    errs = []
    for item in src["items"]:
        uid = item["uid"]
        if uid not in ko_map:
            errs.append(f"{uid}: missing")
            continue
        k = ko_map[uid]
        if k.get("source_text") != item["source_text"]:
            errs.append(f"{uid}: source_text mutated")
            continue
        tr = k.get("translation", "")
        if not tr:
            errs.append(f"{uid}: empty translation")
            continue
        try:
            validate_tokens(item["source_text"], tr)
            enc = codec.encode_sjis(tr) if item["encoding"] == "sjis" else codec.encode_utf8(tr)
            if item.get("code_only") and (len(enc) + 1) > item["min_slot_bytes"]:
                errs.append(f"{uid}: code_only overflow {len(enc)+1} > {item['min_slot_bytes']}")
        except ValueError as exc:
            errs.append(f"{uid}: {exc} | tr={tr!r}")
    if errs:
        print(f"VALIDATION FAILED ({bid}): {len(errs)} errors")
        for e in errs[:30]:
            print("  -", e)
        raise SystemExit(1)
    print(f"VALIDATION PASS ({bid}): {len(src['items'])} items verified.")


if __name__ == "__main__":
    main()
