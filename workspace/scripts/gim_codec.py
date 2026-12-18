"""Pure-Python PSP GIM (INDEX4 / INDEX8, swizzled & linear) codec + PNG I/O + round-trip verifier."""

from __future__ import annotations

import json
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class GimParsed:
    width: int
    height: int
    pitch_bytes: int
    aligned_height: int
    img_fmt: int  # 4=INDEX4, 5=INDEX8
    swizzled: bool
    bpp: int
    img_data_off: int
    img_data_len: int
    pal_fmt: int  # 3=RGBA8888, 2=RGBA4444, 1=RGBA5551, 0=RGBA5650
    pal_count: int
    pal_data_off: int
    palette_rgba: list[tuple[int, int, int, int]]
    indices: bytearray  # linear width * height palette indices


def _unswizzle_psp(src: bytes, pitch_bytes: int, aligned_h: int) -> bytearray:
    """Unswizzle PSP GE 16-byte x 8-row tile layout into linear pitch_bytes * aligned_h."""
    out = bytearray(pitch_bytes * aligned_h)
    row_blocks = pitch_bytes // 16
    pos = 0
    for by in range(aligned_h // 8):
        for bx in range(row_blocks):
            dst_base = (by * 8) * pitch_bytes + bx * 16
            for row in range(8):
                out[dst_base + row * pitch_bytes : dst_base + row * pitch_bytes + 16] = src[pos : pos + 16]
                pos += 16
    return out


def _swizzle_psp(linear: bytes | bytearray, pitch_bytes: int, aligned_h: int) -> bytes:
    """Swizzle linear pitch_bytes * aligned_h into PSP GE 16-byte x 8-row tile layout."""
    out = bytearray(pitch_bytes * aligned_h)
    row_blocks = pitch_bytes // 16
    pos = 0
    for by in range(aligned_h // 8):
        for bx in range(row_blocks):
            src_base = (by * 8) * pitch_bytes + bx * 16
            for row in range(8):
                out[pos : pos + 16] = linear[src_base + row * pitch_bytes : src_base + row * pitch_bytes + 16]
                pos += 16
    return bytes(out)


def _decode_palette(pal_bytes: bytes, pal_fmt: int, count: int) -> list[tuple[int, int, int, int]]:
    colors: list[tuple[int, int, int, int]] = []
    if pal_fmt == 3:  # RGBA8888
        for i in range(count):
            r, g, b, a = pal_bytes[i * 4 : i * 4 + 4]
            colors.append((r, g, b, a))
    elif pal_fmt == 2:  # RGBA4444
        for i in range(count):
            v = struct.unpack_from("<H", pal_bytes, i * 2)[0]
            colors.append(((v & 0xF) * 17, ((v >> 4) & 0xF) * 17, ((v >> 8) & 0xF) * 17, ((v >> 12) & 0xF) * 17))
    elif pal_fmt == 1:  # RGBA5551
        for i in range(count):
            v = struct.unpack_from("<H", pal_bytes, i * 2)[0]
            colors.append((((v & 0x1F) * 255) // 31, (((v >> 5) & 0x1F) * 255) // 31, (((v >> 10) & 0x1F) * 255) // 31, 255 if (v >> 15) else 0))
    else:
        raise ValueError(f"Unsupported palette format: {pal_fmt}")
    return colors


def parse_gim(blob: bytes) -> GimParsed:
    if len(blob) < 32 or blob[:8] != b"MIG.00.1":
        raise ValueError("Not a valid PSP GIM file")

    pos = 16
    img_info = None
    pal_info = None
    while pos + 16 <= len(blob):
        ctype, _, next_off, child_off, data_off = struct.unpack_from("<HHIII", blob, pos)
        if ctype == 0x04:
            d = pos + data_off
            _, _, fmt, order, w, h, bpp, p_align, h_align = struct.unpack_from("<HHHHHHHHH", blob, d)
            pix_rel = struct.unpack_from("<I", blob, d + 48)[0]
            total_len = struct.unpack_from("<I", blob, d + 32)[0]
            img_info = (fmt, bool(order), w, h, bpp, p_align, h_align, d + pix_rel, total_len - pix_rel)
        elif ctype == 0x05:
            d = pos + data_off
            _, _, fmt, _, w, _, _ = struct.unpack_from("<HHHHHHH", blob, d)
            pal_rel = struct.unpack_from("<I", blob, d + 48)[0]
            pal_info = (fmt, w, d + pal_rel)
        if ctype in (0x02, 0x03) and child_off:
            pos += child_off
        elif next_off:
            pos += next_off
        else:
            break

    if img_info is None or pal_info is None:
        raise ValueError("Missing IMAGE or PALETTE chunk in GIM")

    fmt, swizzled, w, h, bpp, p_align, h_align, img_off, img_len = img_info
    pal_fmt, pal_cnt, pal_off = pal_info

    raw_row_bytes = (w * bpp + 7) // 8
    pitch_bytes = ((raw_row_bytes + p_align - 1) // p_align) * p_align
    aligned_h = ((h + h_align - 1) // h_align) * h_align

    raw_img = blob[img_off : img_off + pitch_bytes * aligned_h]
    linear = _unswizzle_psp(raw_img, pitch_bytes, aligned_h) if swizzled else bytearray(raw_img)

    indices = bytearray(w * h)
    if fmt == 5:  # INDEX8
        for y in range(h):
            indices[y * w : (y + 1) * w] = linear[y * pitch_bytes : y * pitch_bytes + w]
    elif fmt == 4:  # INDEX4
        for y in range(h):
            row_base = y * pitch_bytes
            dst_base = y * w
            for x in range(w):
                b = linear[row_base + (x >> 1)]
                indices[dst_base + x] = (b >> 4) if (x & 1) else (b & 0x0F)
    else:
        raise ValueError(f"Unsupported GIM image format: {fmt}")

    pal_stride = 4 if pal_fmt == 3 else 2
    palette = _decode_palette(blob[pal_off : pal_off + pal_cnt * pal_stride], pal_fmt, pal_cnt)

    return GimParsed(
        width=w,
        height=h,
        pitch_bytes=pitch_bytes,
        aligned_height=aligned_h,
        img_fmt=fmt,
        swizzled=swizzled,
        bpp=bpp,
        img_data_off=img_off,
        img_data_len=pitch_bytes * aligned_h,
        pal_fmt=pal_fmt,
        pal_count=pal_cnt,
        pal_data_off=pal_off,
        palette_rgba=palette,
        indices=indices,
    )


def gim_to_rgba(parsed: GimParsed) -> bytes:
    out = bytearray(parsed.width * parsed.height * 4)
    pal = parsed.palette_rgba
    idx = parsed.indices
    for i, cidx in enumerate(idx):
        r, g, b, a = pal[cidx]
        o = i * 4
        out[o] = r
        out[o + 1] = g
        out[o + 2] = b
        out[o + 3] = a
    return bytes(out)


def encode_gim_indices(orig_blob: bytes, parsed: GimParsed, new_indices: bytes | bytearray, new_palette_rgba: list[tuple[int, int, int, int]] | None = None) -> bytes:
    """Re-encode indices (and optional RGBA8888 palette) back into an exact-size GIM container."""
    w, h = parsed.width, parsed.height
    pitch_bytes, aligned_h = parsed.pitch_bytes, parsed.aligned_height
    # Start from original linear buffer so any padding pixels outside (w, h) remain byte-identical!
    raw_orig_img = orig_blob[parsed.img_data_off : parsed.img_data_off + parsed.img_data_len]
    linear = _unswizzle_psp(raw_orig_img, pitch_bytes, aligned_h) if parsed.swizzled else bytearray(raw_orig_img)

    if parsed.img_fmt == 5:  # INDEX8
        for y in range(h):
            linear[y * pitch_bytes : y * pitch_bytes + w] = new_indices[y * w : (y + 1) * w]
    elif parsed.img_fmt == 4:  # INDEX4
        for y in range(h):
            row_base = y * pitch_bytes
            src_base = y * w
            for x in range(0, w, 2):
                lo = new_indices[src_base + x] & 0x0F
                hi = (new_indices[src_base + x + 1] & 0x0F) if (x + 1 < w) else (linear[row_base + (x >> 1)] >> 4)
                linear[row_base + (x >> 1)] = (hi << 4) | lo
    else:
        raise ValueError(f"Unsupported GIM image format: {parsed.img_fmt}")

    encoded_img = _swizzle_psp(linear, pitch_bytes, aligned_h) if parsed.swizzled else bytes(linear)
    out = bytearray(orig_blob)
    out[parsed.img_data_off : parsed.img_data_off + parsed.img_data_len] = encoded_img

    if new_palette_rgba is not None:
        if parsed.pal_fmt != 3:
            raise ValueError("Palette update currently supports RGBA8888 palettes only")
        if len(new_palette_rgba) != parsed.pal_count:
            raise ValueError(f"Palette length mismatch: {len(new_palette_rgba)} != {parsed.pal_count}")
        pal_buf = bytearray(parsed.pal_count * 4)
        for i, (r, g, b, a) in enumerate(new_palette_rgba):
            pal_buf[i * 4 : i * 4 + 4] = bytes((r, g, b, a))
        out[parsed.pal_data_off : parsed.pal_data_off + len(pal_buf)] = pal_buf

    return bytes(out)


def write_png_rgba(path: Path, width: int, height: int, rgba: bytes) -> None:
    """Write an uncompressed/zlib RGBA PNG using Python stdlib only."""
    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    raw_rows = bytearray()
    stride = width * 4
    for y in range(height):
        raw_rows.append(0)  # filter type 0
        raw_rows.extend(rgba[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw_rows), 6)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def read_png_rgba(path: Path) -> tuple[int, int, bytes]:
    """Read an 8-bit RGBA (or RGB) non-interlaced PNG using Python stdlib only."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG file: {path}")
    pos = 8
    width = height = bit_depth = color_type = 0
    idat = bytearray()
    while pos + 8 <= len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        ctype = data[pos + 4 : pos + 8]
        cdata = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", cdata)
            if bit_depth != 8 or color_type not in (2, 6) or interlace != 0:
                raise ValueError(f"Unsupported PNG format ({bit_depth}bpp, type={color_type}, interlace={interlace})")
        elif ctype == b"IDAT":
            idat.extend(cdata)
        elif ctype == b"IEND":
            break

    raw = zlib.decompress(bytes(idat))
    bpp = 4 if color_type == 6 else 3
    stride = width * bpp
    recon = bytearray(height * stride)

    def paeth(a: int, b: int, c: int) -> int:
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        return a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)

    src_pos = 0
    for y in range(height):
        ftype = raw[src_pos]
        src_pos += 1
        row_out = y * stride
        prev_out = (y - 1) * stride
        for x in range(stride):
            val = raw[src_pos]
            src_pos += 1
            a = recon[row_out + x - bpp] if x >= bpp else 0
            b = recon[prev_out + x] if y > 0 else 0
            c = recon[prev_out + x - bpp] if (x >= bpp and y > 0) else 0
            if ftype == 0:
                recon[row_out + x] = val
            elif ftype == 1:
                recon[row_out + x] = (val + a) & 0xFF
            elif ftype == 2:
                recon[row_out + x] = (val + b) & 0xFF
            elif ftype == 3:
                recon[row_out + x] = (val + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                recon[row_out + x] = (val + paeth(a, b, c)) & 0xFF
            else:
                raise ValueError(f"Unsupported PNG filter: {ftype}")

    if color_type == 6:
        return width, height, bytes(recon)
    rgba = bytearray(width * height * 4)
    for i in range(width * height):
        rgba[i * 4 : i * 4 + 3] = recon[i * 3 : i * 3 + 3]
        rgba[i * 4 + 3] = 255
    return width, height, bytes(rgba)


def quantize_rgba_to_indexed(
    rgba: bytes, width: int, height: int, max_colors: int = 256
) -> tuple[bytearray, list[tuple[int, int, int, int]]]:
    """Median-cut RGBA quantizer reserving index 0 for full transparency (0,0,0,0)."""
    pixels = [
        (rgba[i], rgba[i + 1], rgba[i + 2], rgba[i + 3])
        for i in range(0, width * height * 4, 4)
    ]
    opaque_counts: dict[tuple[int, int, int, int], int] = {}
    for p in pixels:
        if p[3] < 8:
            continue
        opaque_counts[p] = opaque_counts.get(p, 0) + 1

    palette: list[tuple[int, int, int, int]] = [(0, 0, 0, 0)]
    if len(opaque_counts) <= max_colors - 1:
        palette.extend(opaque_counts.keys())
    else:
        # Median cut on weighted unique RGBA colors
        boxes: list[list[tuple[tuple[int, int, int, int], int]]] = [list(opaque_counts.items())]
        while len(boxes) < max_colors - 1:
            # Split box with largest channel range (weighted by count > 1)
            best_i = -1
            best_range = -1
            best_ch = 0
            for idx, box in enumerate(boxes):
                if len(box) <= 1:
                    continue
                for ch in range(4):
                    vals = [c[0][ch] for c in box]
                    rng = max(vals) - min(vals)
                    if rng > best_range:
                        best_range = rng
                        best_i = idx
                        best_ch = ch
            if best_i == -1 or best_range == 0:
                break
            box = boxes.pop(best_i)
            box.sort(key=lambda item: item[0][best_ch])
            mid = len(box) // 2
            boxes.append(box[:mid])
            boxes.append(box[mid:])
        for box in boxes:
            tot = sum(w for _, w in box)
            r = sum(c[0] * w for c, w in box) // tot
            g = sum(c[1] * w for c, w in box) // tot
            b = sum(c[2] * w for c, w in box) // tot
            a = sum(c[3] * w for c, w in box) // tot
            palette.append((r, g, b, a))

    while len(palette) < max_colors:
        palette.append((0, 0, 0, 0))

    # Map every pixel to nearest palette entry (cached per unique RGBA)
    cache: dict[tuple[int, int, int, int], int] = {}
    pal_active = palette[1 : 1 + min(len(palette) - 1, max_colors - 1)]
    indices = bytearray(width * height)
    for i, p in enumerate(pixels):
        if p[3] < 8:
            indices[i] = 0
            continue
        ci = cache.get(p)
        if ci is None:
            pr, pg, pb, pa = p
            best_d = 1 << 30
            best_idx = 1
            for j, (r, g, b, a) in enumerate(pal_active, start=1):
                dr, dg, db, da = pr - r, pg - g, pb - b, pa - a
                d = dr * dr + dg * dg + db * db + da * da * 2
                if d < best_d:
                    best_d = d
                    best_idx = j
                    if d == 0:
                        break
            cache[p] = best_idx
            ci = best_idx
        indices[i] = ci
    return indices, palette


def replace_gim_from_png(orig_blob: bytes, png_path: Path) -> bytes:
    """Replace an INDEX4/INDEX8 GIM's pixels and RGBA8888 palette from a matching-size PNG."""
    parsed = parse_gim(orig_blob)
    w, h, rgba = read_png_rgba(png_path)
    if (w, h) != (parsed.width, parsed.height):
        raise ValueError(f"PNG size mismatch for {png_path.name}: got {w}x{h}, expected {parsed.width}x{parsed.height}")
    indices, palette = quantize_rgba_to_indexed(rgba, w, h, max_colors=parsed.pal_count)
    return encode_gim_indices(orig_blob, parsed, indices, new_palette_rgba=palette)


def verify_all_cmn_gims() -> None:
    root = Path(__file__).resolve().parents[2]
    cmn = json.loads((root / "workspace/analysis/cmn_inventory.json").read_text(encoding="utf-8"))
    dat = root / "extracted/PSP_GAME/USRDIR/CMN.DAT"
    ok = 0
    with dat.open("rb") as f:
        for e in cmn["cmn_entries"]:
            if not e["name"].startswith("GIM/"):
                continue
            f.seek(e["offset"])
            blob = f.read(e["size"])
            parsed = parse_gim(blob)
            rebuilt = encode_gim_indices(blob, parsed, parsed.indices)
            assert rebuilt == blob, f"Round-trip byte mismatch on {e['name']}"
            ok += 1
    print(f"GIM ROUND-TRIP PASS: {ok}/{ok} CMN.DAT GIM files 100% byte-identical!")


if __name__ == "__main__":
    verify_all_cmn_gims()
