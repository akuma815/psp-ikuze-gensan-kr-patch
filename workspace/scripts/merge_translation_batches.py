"""Merge translated batch_XX_ko.json files into text_ssot.json with strict mechanical checks.

Checks enforced:
  - Protected source_text and encoding match immutable text_ssot.json baseline.
  - Every $XX control token is preserved (validate_tokens).
  - Every SJIS translation encodes cleanly under HangulSjisCodec (KS X 1001 2,350 + safe punctuation).
  - Any code-only entry fits strictly within its in-place slot.
  - Updates status to 'needs_review' (never skips human review to distribution_eligible).
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from kr_encoding import HangulSjisCodec, validate_tokens


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    ssot_path = root / "workspace/translation/text_ssot.json"
    ssot = json.loads(ssot_path.read_text(encoding="utf-8"))
    batch_dir = root / "workspace/translation/batches"
    manifest = json.loads((batch_dir / "manifest.json").read_text(encoding="utf-8"))

    codec = HangulSjisCodec()
    lookup: dict[tuple[str, str], str] = {}
    errors: list[str] = []

    for binfo in manifest["batches"]:
        bid = binfo["batch_id"]
        src_batch = json.loads((batch_dir / f"{bid}.json").read_text(encoding="utf-8"))
        ko_path = batch_dir / f"{bid}_ko.json"
        if not ko_path.is_file():
            errors.append(f"Missing translated batch file: {ko_path.name}")
            continue
        ko_batch = json.loads(ko_path.read_text(encoding="utf-8"))
        ko_by_uid = {item["uid"]: item for item in ko_batch.get("items", [])}

        for src_item in src_batch["items"]:
            uid = src_item["uid"]
            if uid not in ko_by_uid:
                errors.append(f"{bid}/{uid}: missing in {ko_path.name}")
                continue
            ko_item = ko_by_uid[uid]
            if ko_item.get("source_text") != src_item["source_text"]:
                errors.append(f"{bid}/{uid}: protected source_text was modified")
                continue
            tr = ko_item.get("translation", "")
            if not tr:
                errors.append(f"{bid}/{uid}: empty translation")
                continue
            try:
                validate_tokens(src_item["source_text"], tr)
                enc_bytes = (
                    codec.encode_sjis(tr)
                    if src_item["encoding"] == "sjis"
                    else codec.encode_utf8(tr)
                )
                if src_item.get("code_only") and (len(enc_bytes) + 1) > src_item["min_slot_bytes"]:
                    errors.append(
                        f"{bid}/{uid}: code_only entry overflow ({len(enc_bytes)+1} > {src_item['min_slot_bytes']}): {tr!r}"
                    )
                    continue
            except ValueError as exc:
                errors.append(f"{bid}/{uid}: {exc} (tr={tr!r})")
                continue

            lookup[(src_item["encoding"], src_item["source_text"])] = tr

    if errors:
        print(f"MERGE FAILED with {len(errors)} error(s):")
        for err in errors[:40]:
            print("  -", err)
        if len(errors) > 40:
            print(f"  ... ({len(errors) - 40} more)")
        raise SystemExit(1)

    merged = 0
    for e in ssot["entries"]:
        key = (e["encoding"], e["source_text"])
        if key not in lookup:
            raise ValueError(f"Unmatched SSOT entry {e['id']}: {key!r}")
        e["translation"] = lookup[key]
        if e.get("status") == "untranslated":
            e["status"] = "needs_review"
        merged += 1

    ssot_path.write_text(json.dumps(ssot, indent=2, ensure_ascii=False), encoding="utf-8")

    # Regenerate derived CSV view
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
        for e in ssot["entries"]:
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

    print(f"MERGE PASS: {merged} physical entries ({len(lookup)} unique strings) updated to needs_review.")


if __name__ == "__main__":
    main()
