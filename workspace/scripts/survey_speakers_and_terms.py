"""Extract all speaker names, sample lines per speaker, jobs, and key recurring terms from text_ssot.json."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    ssot = json.loads((root / "workspace/translation/text_ssot.json").read_text(encoding="utf-8"))
    entries = ssot["entries"]

    print("=== Early BOOT_SJIS (jobs, UI, ranks, 0..55) ===")
    for e in entries[:55]:
        print(f"  {e['id']}: {e['source_text']!r}")

    # Collect speakers: short name entry immediately followed by longer dialogue in the same file
    speaker_samples: defaultdict[str, list[str]] = defaultdict(list)
    for i in range(len(entries) - 1):
        cur = entries[i]
        nxt = entries[i + 1]
        t = cur["source_text"]
        nt = nxt["source_text"]
        if (
            cur["source_file"] == nxt["source_file"]
            and "\n" not in t
            and 2 <= len(t) <= 14
            and len(nt) >= 8
            and not any(p in t for p in ("。", "！", "？", "：", "「", "$", "、"))
        ):
            if any(p in nt for p in ("。", "！", "？", "…", "\n")):
                speaker_samples[t].append(nt)

    print(f"\n=== Speakers detected ({len(speaker_samples)}) ===")
    for spk, lines in sorted(speaker_samples.items(), key=lambda x: -len(x[1]))[:45]:
        print(f"\n[{spk}] ({len(lines)} lines)")
        for sample in lines[:4]:
            print(f"    {sample!r}")

    # Also search for key lore keywords across the whole SSOT
    keywords = ["源さん", "源の字", "源三", "源六", "カンナ", "ミカ", "クロモク", "黒木", "桐島", "べらんめ", "てやんで", "テヤンデー", "人情", "弁当", "べらんめえ"]
    print("\n=== Lore keyword frequency ===")
    for kw in keywords:
        cnt = sum(1 for e in entries if kw in e["source_text"])
        print(f"  {kw:12s}: {cnt:4d} entries")


if __name__ == "__main__":
    main()
