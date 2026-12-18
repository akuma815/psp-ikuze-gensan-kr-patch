"""Build a custom PSP PGF0 (rev 2, ver 6) Korean font from a TTF using PowerShell GDI+ + pure Python.

Renders:
  - ASCII 0x0020..0x007E with narrow half-width metrics (width <= 8px, advance = 9px) matching
    DFKANTEIRYUW6.PGF so in-game %03d / No.001 digits never overlap!
  - Essential CJK / full-width punctuation, symbols, and alphanumerics (U+2010..U+26FF, U+3000..U+303F, U+FF01..U+FF5E)
  - All 2,350 KS X 1001 Hangul syllables (U+AC00..U+D7A3)

Usage:
    py -B workspace/scripts/build_pgf.py --ttf "G:/Downloads/Korean Traslate Project/Font/RiaSans-Bold.ttf" --out workspace/font/RiaSans_Bold.pgf
"""

from __future__ import annotations

import argparse
import json
import struct
import subprocess
import tempfile
from pathlib import Path


def collect_codepoints() -> list[int]:
    cps: set[int] = set()
    # 1. Printable ASCII
    for c in range(0x0020, 0x007F):
        cps.add(c)
    # 2. Common punctuation, arrows, symbols, box chars
    for c in (
        0x00A0, 0x00B7, 0x00D7, 0x00F7,
        0x2010, 0x2014, 0x2015, 0x2018, 0x2019, 0x201C, 0x201D, 0x2025, 0x2026, 0x203B,
        0x2190, 0x2191, 0x2192, 0x2193,
        0x25A0, 0x25A1, 0x25B2, 0x25B3, 0x25BC, 0x25BD, 0x25C6, 0x25C7, 0x25CB, 0x25CE, 0x25CF,
        0x2605, 0x2606, 0x266A, 0x266B,
    ):
        cps.add(c)
    # 3. CJK punctuation (space, 、, 。, 「, 」, 『, 』, 【, 】, ・, ー)
    for c in range(0x3000, 0x301E):
        cps.add(c)
    cps.add(0x30FB)
    cps.add(0x30FC)
    # 4. Full-width ASCII alphanumerics & punctuation (！..～)
    for c in range(0xFF01, 0xFF5F):
        cps.add(c)
    # 5. All 2,350 KS X 1001 Hangul syllables
    for b1 in range(0xB0, 0xC9):
        for b2 in range(0xA1, 0xFF):
            ch = bytes([b1, b2]).decode("euc-kr")
            cps.add(ord(ch))
    return sorted(cps)


def render_glyphs_via_powershell(ttf_path: Path, codepoints: list[int], work_dir: Path) -> tuple[list[dict], bytes]:
    """Use Windows GDI+ (System.Drawing) to rasterize all codepoints to 4-bit grayscale bitmaps."""
    cp_json = work_dir / "codepoints.json"
    meta_json = work_dir / "glyphs_meta.json"
    raw_bin = work_dir / "glyphs_raw.bin"
    cp_json.write_text(json.dumps(codepoints), encoding="utf-8")

    ps_script = work_dir / "rasterize.ps1"
    ps_code = rf"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$ttfPath = '{str(ttf_path).replace("'", "''")}'
$cps = Get-Content '{str(cp_json).replace("'", "''")}' -Raw | ConvertFrom-Json

$pfc = New-Object System.Drawing.Text.PrivateFontCollection
$pfc.AddFontFile($ttfPath)
$fam = $pfc.Families[0]

# Fallback font for symbols missing from primary TTF (e.g., Malgun Gothic)
$fbFam = New-Object System.Drawing.FontFamily('Malgun Gothic')

$sf = [System.Drawing.StringFormat]::GenericTypographic
$sf.FormatFlags = [System.Drawing.StringFormatFlags]::MeasureTrailingSpaces -bor [System.Drawing.StringFormatFlags]::NoWrap

$cellW = 24
$cellH = 24
$bmp = New-Object System.Drawing.Bitmap($cellW, $cellH, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias

# Pre-create fonts: full-width (14.5px, matching kr0.pgf 16.5px advance so no extra line wraps!)
$fontFull = New-Object System.Drawing.Font($fam, 14.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$fontAscii = New-Object System.Drawing.Font($fam, 13.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$fontFb = New-Object System.Drawing.Font($fbFam, 14.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)

$rawStream = New-Object System.IO.MemoryStream
$metaList = New-Object System.Collections.Generic.List[object]

foreach ($cp in $cps) {{
    $ch = [char]$cp
    $isAscii = ($cp -ge 0x20 -and $cp -le 0x7E)
    $isAsciiDigit = ($cp -ge 0x30 -and $cp -le 0x39)
    $isSpace = ($cp -eq 0x20 -or $cp -eq 0x3000 -or $cp -eq 0x00A0)

    if ($isSpace) {{
        $advX = if ($cp -eq 0x3000) {{ 16.5 }} else {{ 8.0 }}
        $metaList.Add(@{{
            cp = $cp; w = 0; h = 0; left = 0; top = 0;
            adv_x = $advX; dim_w = $advX; dim_h = 16.0; off = 0
        }})
        continue
    }}

    $g.Clear([System.Drawing.Color]::Transparent)
    $g.ResetTransform()
    # Use fallback font for geometric/arrow/music symbols that RiaSans may lack
    $useFont = if ($isAscii) {{ $fontAscii }} elseif ($cp -ge 0x2190 -and $cp -le 0x26FF) {{ $fontFb }} else {{ $fontFull }}
    if ($isAscii) {{
        $g.ScaleTransform(0.76, 1.0)
        $g.DrawString([string]$ch, $useFont, [System.Drawing.Brushes]::White, 2.0, 2.0, $sf)
    }} else {{
        $g.DrawString([string]$ch, $useFont, [System.Drawing.Brushes]::White, 2.0, 2.0, $sf)
    }}

    # Find tight bounding box of non-zero alpha pixels
    $minX = $cellW; $minY = $cellH; $maxX = -1; $maxY = -1
    for ($y = 0; $y -lt $cellH; $y++) {{
        for ($x = 0; $x -lt $cellW; $x++) {{
            if ($bmp.GetPixel($x, $y).A -ge 12) {{
                if ($x -lt $minX) {{ $minX = $x }}
                if ($x -gt $maxX) {{ $maxX = $x }}
                if ($y -lt $minY) {{ $minY = $y }}
                if ($y -gt $maxY) {{ $maxY = $y }}
            }}
        }}
    }}

    if ($maxX -lt $minX) {{
        $advX = if ($isAscii) {{ 8.0 }} else {{ 16.5 }}
        $metaList.Add(@{{
            cp = $cp; w = 0; h = 0; left = 0; top = 0;
            adv_x = $advX; dim_w = $advX; dim_h = 16.0; off = 0
        }})
        continue
    }}

    $gw = $maxX - $minX + 1
    $gh = $maxY - $minY + 1
    if ($gw -gt 18) {{ $gw = 18 }}
    if ($gh -gt 18) {{ $gh = 18 }}

    $off = $rawStream.Position
    for ($y = 0; $y -lt $gh; $y++) {{
        for ($x = 0; $x -lt $gw; $x++) {{
            $a = $bmp.GetPixel($minX + $x, $minY + $y).A
            $v4 = [byte]([math]::Min(15, [math]::Round($a * 15.0 / 255.0)))
            $rawStream.WriteByte($v4)
        }}
    }}

    if ($isAsciiDigit) {{
        # Match DFKANTEIRYUW6.PGF exact left=0, adv=18.0 so BOTH No.001 spacing AND "감자 × 2" clip box fit cleanly!
        $advX = 18.0
        $left = 0
        $top = [int](19 - $minY)
    }} elseif ($isAscii) {{
        $advX = [math]::Max(9.0, [math]::Min(11.0, $gw + 2.0))
        $left = 1
        $top = [int](19 - $minY)
    }} else {{
        # Match kr0.pgf 16.5px Hangul advance so 1-line profile/dialogue boxes never wrap prematurely!
        $advX = 16.5
        $left = [int][math]::Floor((16.5 - $gw) / 2.0)
        if ($left -lt 0) {{ $left = 0 }}
        $top = [int](19 - $minY)
    }}
    if ($top -gt 17) {{ $top = 17 }}
    if ($top -lt 1) {{ $top = 1 }}

    $metaList.Add(@{{
        cp = $cp; w = $gw; h = $gh; left = $left; top = $top;
        adv_x = $advX; dim_w = [double]$gw; dim_h = [double]$gh; off = $off
    }})
}}

[System.IO.File]::WriteAllBytes('{str(raw_bin).replace("'", "''")}', $rawStream.ToArray())
$metaList | ConvertTo-Json -Compress | Set-Content -Encoding utf8 '{str(meta_json).replace("'", "''")}'
$g.Dispose(); $bmp.Dispose(); $fontFull.Dispose(); $fontAscii.Dispose(); $fontFb.Dispose(); $pfc.Dispose()
Write-Output ('RASTERIZED=' + $metaList.Count)
"""
    ps_script.write_text(ps_code, encoding="utf-8")
    res = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_script)], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"PowerShell rasterize failed:\n{res.stdout}\n{res.stderr}")
    print(res.stdout.strip())
    meta = json.loads(meta_json.read_text(encoding="utf-8-sig"))
    raw = raw_bin.read_bytes()
    return meta, raw


class BitWriter:
    def __init__(self) -> None:
        self.buf = bytearray()
        self.bit_pos = 0

    def write_bits(self, val: int, nbits: int) -> None:
        if val < 0:
            val = (1 << nbits) + val
        for i in range(nbits):
            b = (val >> i) & 1
            byte_i = self.bit_pos >> 3
            bit_i = self.bit_pos & 7
            if byte_i >= len(self.buf):
                self.buf.append(0)
            if b:
                self.buf[byte_i] |= 1 << bit_i
            self.bit_pos += 1

    def pad_to_byte(self) -> None:
        while self.bit_pos & 7:
            self.write_bits(0, 1)

    def pad_to_u32(self) -> None:
        self.pad_to_byte()
        while len(self.buf) & 3:
            self.buf.append(0)
            self.bit_pos += 8


def rle_encode_4bit(pixels: bytes) -> bytes:
    """Encode 4-bit pixel values (0..15) using PSP PGF0 4-bit RLE."""
    nibs: list[int] = []
    i = 0
    n = len(pixels)
    while i < n:
        # Check run length of identical pixels (max 8 per repeat code 0..7)
        run = 1
        while i + run < n and pixels[i + run] == pixels[i] and run < 8:
            run += 1
        if run >= 2:
            nibs.append(run - 1)  # code 1..7 -> repeat (code+1) times
            nibs.append(pixels[i] & 0xF)
            i += run
        else:
            # Collect literal run (up to 8 pixels) until a repeat of >=2 starts
            lit_start = i
            lit_len = 1
            i += 1
            while i < n and lit_len < 8:
                if i + 1 < n and pixels[i] == pixels[i + 1]:
                    break
                lit_len += 1
                i += 1
            nibs.append(16 - lit_len)  # code 8..15 -> (16 - code) literal nibbles
            for k in range(lit_start, lit_start + lit_len):
                nibs.append(pixels[k] & 0xF)

    if len(nibs) & 1:
        nibs.append(0)
    out = bytearray(len(nibs) // 2)
    for idx in range(0, len(nibs), 2):
        out[idx >> 1] = (nibs[idx] & 0xF) | ((nibs[idx + 1] & 0xF) << 4)
    return bytes(out)


def build_pgf(meta: list[dict], raw: bytes, template_pgf: bytes, family: str, style: str) -> bytes:
    # Build deduplicated metric tables (max 255 entries each!)
    dim_map: dict[tuple[int, int], int] = {}
    dim_list: list[tuple[int, int]] = []
    adv_map: dict[tuple[int, int], int] = {}
    adv_list: list[tuple[int, int]] = []

    def get_dim_idx(w_px: float, h_px: float) -> int:
        k = (int(round(w_px * 64)), int(round(h_px * 64)))
        if k not in dim_map:
            dim_map[k] = len(dim_list)
            dim_list.append(k)
        return dim_map[k]

    def get_adv_idx(adv_x: float) -> int:
        k = (int(round(adv_x * 64)), 0)
        if k not in adv_map:
            adv_map[k] = len(adv_list)
            adv_list.append(k)
        return adv_map[k]

    xadj_list = [(0, 0)]
    yadj_list = [(0, 0)]

    # Build charData and charPtrs (4-byte aligned, scale=4)
    char_data = bytearray()
    char_ptrs: list[int] = []
    cp_to_gi: dict[int, int] = {}

    for gi, m in enumerate(meta):
        cp_to_gi[m["cp"]] = gi
        w, h = int(m["w"]), int(m["h"])
        left, top = int(m["left"]), int(m["top"])
        dim_i = get_dim_idx(m["dim_w"], m["dim_h"])
        adv_i = get_adv_idx(m["adv_x"])

        # Horizontal RLE bitmap
        if w > 0 and h > 0:
            pix = raw[m["off"] : m["off"] + w * h]
            rle = rle_encode_4bit(pix)
        else:
            rle = b""

        # Glyph header = 96 bits (12 bytes):
        # sz(14), w(7), h(7), left(7s), top(7s), flags(6=0x3D), sh_flag(7=0), sh_id(9=0),
        # dim_i(8), xadj_i(8=0), yadj_i(8=0), adv_i(8)
        total_sz = 12 + len(rle)
        bw = BitWriter()
        bw.write_bits(total_sz, 14)
        bw.write_bits(w, 7)
        bw.write_bits(h, 7)
        bw.write_bits(left, 7)
        bw.write_bits(top, 7)
        bw.write_bits(0x3D, 6)  # H_RLE (1) | DIM (4) | XADJ (8) | YADJ (16) | ADV (32)
        bw.write_bits(0, 7)     # shadow_flag
        bw.write_bits(0, 9)     # shadow_id
        bw.write_bits(dim_i, 8)
        bw.write_bits(0, 8)     # xadj_i
        bw.write_bits(0, 8)     # yadj_i
        bw.write_bits(adv_i, 8)
        assert len(bw.buf) == 12

        # Align glyph start to 4-byte boundary (charPtrScaleFactor = 4)
        while len(char_data) & 3:
            char_data.append(0)
        char_ptrs.append(len(char_data) // 4)
        char_data.extend(bw.buf)
        char_data.extend(rle)

    while len(char_data) & 3:
        char_data.append(0)

    assert len(dim_list) <= 255, f"dim_list overflow: {len(dim_list)}"
    assert len(adv_list) <= 255, f"adv_list overflow: {len(adv_list)}"

    first_g = min(cp_to_gi.keys())
    last_g = max(cp_to_gi.keys())
    cmap_len = last_g - first_g + 1
    cptr_len = len(char_ptrs)

    # Choose minimal bit widths
    cmap_bpe = max(1, (cptr_len + 1).bit_length())  # reserve all-1s sentinel for unmapped!
    unmapped_val = (1 << cmap_bpe) - 1
    max_ptr = max(char_ptrs) if char_ptrs else 1
    cptr_bpe = max(1, max_ptr.bit_length())

    # Encode charMap
    cm_bw = BitWriter()
    for u in range(first_g, last_g + 1):
        cm_bw.write_bits(cp_to_gi.get(u, unmapped_val), cmap_bpe)
    cm_bw.pad_to_u32()

    # Encode charPtr
    cp_bw = BitWriter()
    for p in char_ptrs:
        cp_bw.write_bits(p, cptr_bpe)
    cp_bw.pad_to_u32()

    # Build 0x188-byte PGF0 header cloned from original DFKANTEIRYUW6.PGF template
    hdr = bytearray(template_pgf[:0x188])
    struct.pack_into("<HH", hdr, 0, 0, 0x188)
    hdr[4:8] = b"PGF0"
    struct.pack_into("<II", hdr, 8, 2, 6)
    struct.pack_into("<IIII", hdr, 16, cmap_len, cptr_len, cmap_bpe, cptr_bpe)
    # Font name & style
    fam_b = family.encode("ascii", errors="ignore")[:63]
    sty_b = style.encode("ascii", errors="ignore")[:63]
    hdr[0x35 : 0x35 + 64] = fam_b + b"\x00" * (64 - len(fam_b))
    hdr[0x75 : 0x75 + 64] = sty_b + b"\x00" * (64 - len(sty_b))
    struct.pack_into("<HH", hdr, 0xB6, first_g, last_g)
    # Table lengths & scale
    hdr[0x100] = 4  # charPtrScaleFactor
    hdr[0x102] = len(dim_list)
    hdr[0x103] = len(xadj_list)
    hdr[0x104] = len(yadj_list)
    hdr[0x105] = len(adv_list)

    out = bytearray(hdr)
    for a, b in dim_list:
        out.extend(struct.pack("<ii", a, b))
    for a, b in xadj_list:
        out.extend(struct.pack("<ii", a, b))
    for a, b in yadj_list:
        out.extend(struct.pack("<ii", a, b))
    for a, b in adv_list:
        out.extend(struct.pack("<ii", a, b))
    out.extend(cm_bw.buf)
    out.extend(cp_bw.buf)
    out.extend(char_data)
    return bytes(out)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build custom PSP PGF0 Korean font from TTF")
    parser.add_argument("--ttf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--family", default="RiaSans-Bold")
    parser.add_argument("--style", default="Bold")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    # Load original DFKANTEIRYUW6.PGF header template from extracted CMN.DAT
    fat = (root / "extracted/PSP_GAME/USRDIR/CMN.FAT").read_bytes()
    dat = (root / "extracted/PSP_GAME/USRDIR/CMN.DAT").read_bytes()
    eo = struct.unpack_from("<I", fat, 0xF4)[0]
    d_off, d_sz, _, _ = struct.unpack_from("<IIII", fat, eo + 2 * 16)
    template_pgf = dat[d_off : d_off + d_sz]

    cps = collect_codepoints()
    print(f"Building PGF0 for {len(cps)} codepoints from {args.ttf.name}...")
    with tempfile.TemporaryDirectory() as td:
        meta, raw = render_glyphs_via_powershell(args.ttf, cps, Path(td))
    pgf_bytes = build_pgf(meta, raw, template_pgf, args.family, args.style)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(pgf_bytes)
    print(f"Wrote {args.out}: {len(pgf_bytes):,} bytes (orig DFKANTEIRYUW6={d_sz:,} bytes)")


if __name__ == "__main__":
    main()
