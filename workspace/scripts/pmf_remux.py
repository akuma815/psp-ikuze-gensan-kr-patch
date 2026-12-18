"""Burn Korean ASS subtitles into a PSP PSMF0015 (.pmf) video while preserving original 0xBD audio.

Uses Sony UMD Stream Composer-conformant continuous GOP packing:
  - Fixed GOP size (59 frames, matching Sony V4_OP.pmf)
  - Each GOP starts with a pack containing 0xBB (system header) + 0xBF (AU size table) +
    0xE0 (PES with PTS, DTS=PTS-3003, and P-STD 1E 60 BE)
  - Remaining GOP bytes are packed continuously into full 2028-byte 0xE0 (f2=0x00, hlen=0) packs
  - 0xBE padding is used ONLY on the final partial pack of each GOP, keeping output smaller than
    the original PMF so it fits in-place at the original ISO LBA.

Usage:
    py -B workspace/scripts/pmf_remux.py --pmf PATH --ass PATH --out PATH [--bitrate 650k]
"""

from __future__ import annotations

import argparse
import shutil
import struct
import subprocess
from pathlib import Path

PACK_SIZE = 2048
GOP_SIZE = 59


def encode_scr(scr_90k: int) -> bytes:
    """Encode 33-bit 90kHz SCR (ext=0) into 6-byte MPEG-2 PS pack SCR field."""
    s = scr_90k & 0x1FFFFFFFF
    b0 = 0x44 | (((s >> 30) & 0x07) << 3) | ((s >> 28) & 0x03)
    b1 = (s >> 20) & 0xFF
    b2 = (((s >> 15) & 0x1F) << 3) | 0x04 | ((s >> 13) & 0x03)
    b3 = (s >> 5) & 0xFF
    b4 = ((s & 0x1F) << 3) | 0x04
    b5 = 0x01
    return bytes((b0, b1, b2, b3, b4, b5))


def decode_pts(buf: bytes, off: int) -> int:
    b0, b1, b2, b3, b4 = buf[off : off + 5]
    return (
        (((b0 >> 1) & 0x07) << 30)
        | (b1 << 22)
        | ((b2 >> 1) << 15)
        | (b3 << 7)
        | (b4 >> 1)
    )


def encode_pts(pts_90k: int, prefix_bits: int = 0x20) -> bytes:
    p = pts_90k & 0x1FFFFFFFF
    b0 = prefix_bits | (((p >> 30) & 0x07) << 1) | 0x01
    b1 = (p >> 22) & 0xFF
    b2 = (((p >> 15) & 0x7F) << 1) | 0x01
    b3 = (p >> 7) & 0xFF
    b4 = ((p & 0x7F) << 1) | 0x01
    return bytes((b0, b1, b2, b3, b4))


def split_h264_by_aud(h264_bytes: bytes) -> list[bytes]:
    """Split Annex-B H.264 stream on Access Unit Delimiters (00 00 00 01 09)."""
    marker = b"\x00\x00\x00\x01\x09"
    starts = []
    pos = 0
    while True:
        idx = h264_bytes.find(marker, pos)
        if idx == -1:
            break
        starts.append(idx)
        pos = idx + len(marker)
    if not starts:
        raise ValueError("No H.264 Access Unit Delimiters (00 00 00 01 09) found")
    aus = []
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else len(h264_bytes)
        aus.append(h264_bytes[s:e])
    return aus


def build_bf_packet(gop_aus: list[bytes], first_pack_vcap: int) -> bytes:
    """Build Sony PSMF 0xBF private_stream_2 AU-size table packet for one GOP."""
    cnt = len(gop_aus)
    # Estimate pack offset of the first 4 AUs inside this GOP for trick-play header fields
    cum = 0
    au_packs = []
    for au in gop_aus[:4]:
        cum += len(au)
        if cum <= first_pack_vcap:
            au_packs.append(0)
        else:
            au_packs.append(1 + (cum - first_pack_vcap - 1) // 2025)
    while len(au_packs) < 4:
        au_packs.append(au_packs[-1] if au_packs else 0)

    sz_field = 2 + 4 * cnt
    body = bytearray()
    body.extend(b"\x01\xe0")
    for p_off in au_packs:
        body.extend(struct.pack(">H", p_off))
    body.extend(b"\x00\x00\x00\x00")
    body.extend(struct.pack(">H", sz_field))
    body.extend(struct.pack(">H", cnt))
    for au in gop_aus:
        body.extend(struct.pack(">HH", 0x0080, len(au)))
    return b"\x00\x00\x01\xbf" + struct.pack(">H", len(body)) + bytes(body)


def build_gop_packs(
    gop_aus: list[bytes],
    gop_pts: int,
    sys_hdr_18: bytes,
    scr_start: int,
) -> list[tuple[int, bytes]]:
    """Pack an entire GOP continuously into 2048-byte MPEG-2 PS packs like Sony UMD Stream Composer."""
    gop_bytes = b"".join(gop_aus)
    mux_rate = b"\x01\x86\xa3\xf8"
    dts = max(0, gop_pts - 3003)

    # First pack: 14B pack hdr + 18B 0xBB + 0xBF + 0xE0(f2=0xC1, hl=13, PTS+DTS+P-STD 1E 60 BE)
    pes_hdr_first = (
        b"\x81\xc1\x0d"
        + encode_pts(gop_pts, 0x30)
        + encode_pts(dts, 0x10)
        + b"\x1e\x60\xbe"
    )
    # Compute 0xBF size first (depends only on len(gop_aus))
    bf_len_total = 6 + 16 + 2 + 4 * len(gop_aus)
    first_vcap = PACK_SIZE - 14 - len(sys_hdr_18) - bf_len_total - 6 - len(pes_hdr_first)
    bf_pkt = build_bf_packet(gop_aus, first_vcap)
    assert len(bf_pkt) == bf_len_total

    packs: list[tuple[int, bytes]] = []
    pos = 0
    p_idx = 0
    total_gop_dur = round(len(gop_aus) * 90000 * 1001 / 30000)

    while pos < len(gop_bytes):
        # Distribute pack PTS linearly across the GOP for smooth audio interleaving
        frac = pos / max(1, len(gop_bytes))
        pack_sort_pts = gop_pts + int(frac * total_gop_dur)
        scr = max(0, scr_start + p_idx * 150)
        pack = bytearray(b"\x00\x00\x01\xba" + encode_scr(scr) + mux_rate)

        if p_idx == 0:
            pack.extend(sys_hdr_18)
            pack.extend(bf_pkt)
            pes_hdr = pes_hdr_first
        else:
            pes_hdr = b"\x81\x00\x00"

        max_payload = PACK_SIZE - len(pack) - 6 - len(pes_hdr)
        chunk = gop_bytes[pos : pos + max_payload]
        pos += len(chunk)

        rem_after = PACK_SIZE - len(pack) - 6 - len(pes_hdr) - len(chunk)
        if rem_after == 0:
            pes_len = len(pes_hdr) + len(chunk)
            pack.extend(b"\x00\x00\x01\xe0" + struct.pack(">H", pes_len) + pes_hdr + chunk)
        elif rem_after < 6:
            pes_hdr_stuffed = (
                pes_hdr[:2] + bytes([pes_hdr[2] + rem_after]) + pes_hdr[3:] + (b"\xff" * rem_after)
            )
            pes_len = len(pes_hdr_stuffed) + len(chunk)
            pack.extend(b"\x00\x00\x01\xe0" + struct.pack(">H", pes_len) + pes_hdr_stuffed + chunk)
        else:
            pes_len = len(pes_hdr) + len(chunk)
            pack.extend(b"\x00\x00\x01\xe0" + struct.pack(">H", pes_len) + pes_hdr + chunk)
            pad_body = rem_after - 6
            pack.extend(b"\x00\x00\x01\xbe" + struct.pack(">H", pad_body) + (b"\xff" * pad_body))

        assert len(pack) == PACK_SIZE
        packs.append((pack_sort_pts, bytes(pack)))
        p_idx += 1

    return packs


def main() -> None:
    parser = argparse.ArgumentParser(description="Hardsub and remux PSP PSMF0015 (.pmf)")
    parser.add_argument("--pmf", type=Path, required=True, help="Original immutable .pmf path")
    parser.add_argument("--ass", type=Path, required=True, help="Korean .ass subtitle path")
    parser.add_argument("--out", type=Path, required=True, help="Output .pmf path")
    parser.add_argument("--bitrate", default="650k", help="Target H.264 bitrate")
    parser.add_argument(
        "--ffmpeg",
        type=Path,
        default=Path(r"H:\SuperModel 3 UI\ffmpeg.exe"),
        help="Path to ffmpeg.exe",
    )
    parser.add_argument(
        "--fontsdir",
        type=Path,
        default=Path(r"G:\Downloads\Korean Traslate Project\Font"),
        help="Directory containing Korean TTF fonts for libass",
    )
    args = parser.parse_args()

    orig = args.pmf.read_bytes()
    assert orig[:8] == b"PSMF0015", "Not a PSMF0015 file"
    stream_off = struct.unpack_from(">I", orig, 8)[0]
    assert stream_off == 0x800
    pts_start = struct.unpack_from(">I", orig, 0x56)[0]  # 0x015F90 = 90000

    # Extract 18-byte 0xBB system header from original Pack 0 (offset +14..+32)
    sys_hdr_18 = orig[stream_off + 14 : stream_off + 32]
    assert sys_hdr_18[:4] == b"\x00\x00\x01\xbb"

    # Extract all original 0xBD ATRAC3plus audio packs with their PTS
    audio_packs: list[tuple[int, bytes]] = []
    last_audio_pts = pts_start
    for off in range(stream_off, len(orig), PACK_SIZE):
        pk = orig[off : off + PACK_SIZE]
        if len(pk) == PACK_SIZE and pk[:4] == b"\x00\x00\x01\xba" and pk[17] == 0xBD:
            flags = pk[21]
            if flags & 0x80:
                last_audio_pts = decode_pts(pk, 23)
            audio_packs.append((last_audio_pts, pk))

    # Encode subtitled H.264 Annex-B video via ffmpeg with fixed GOP_SIZE=59
    work_dir = args.out.parent / f"_work_{args.pmf.stem}"
    work_dir.mkdir(parents=True, exist_ok=True)
    tmp_ass = work_dir / "sub.ass"
    shutil.copy2(args.ass, tmp_ass)
    out_h264 = work_dir / "video.h264"

    ass_esc = str(tmp_ass).replace("\\", "/").replace(":", "\\:")
    fdir_esc = str(args.fontsdir).replace("\\", "/").replace(":", "\\:")
    vf = f"ass='{ass_esc}':fontsdir='{fdir_esc}'"

    cmd = [
        str(args.ffmpeg),
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(args.pmf),
        "-an",
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-profile:v",
        "main",
        "-level",
        "2.1",
        "-pix_fmt",
        "yuv420p",
        "-bf",
        "0",
        "-g",
        str(GOP_SIZE),
        "-keyint_min",
        str(GOP_SIZE),
        "-r",
        "30000/1001",
        "-b:v",
        args.bitrate,
        "-maxrate",
        "750k",
        "-bufsize",
        "400k",
        "-x264-params",
        "aud=1:ref=2:weightp=0:b-pyramid=none:scenecut=0:repeat-headers=1",
        "-bsf:v",
        "filter_units=remove_types=6",
        "-f",
        "h264",
        str(out_h264),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{res.stderr}")

    aus = split_h264_by_aud(out_h264.read_bytes())
    print(f"Encoded {len(aus)} H.264 frames ({out_h264.stat().st_size:,} bytes), audio packs={len(audio_packs)}")

    # Group AUs into fixed GOPs of GOP_SIZE frames and pack continuously
    video_packs: list[tuple[int, bytes]] = []
    for g_start in range(0, len(aus), GOP_SIZE):
        gop_aus = aus[g_start : g_start + GOP_SIZE]
        gop_pts = pts_start + round(g_start * 90000 * 1001 / 30000)
        scr_start = max(0, gop_pts - 60000)
        video_packs.extend(build_gop_packs(gop_aus, gop_pts, sys_hdr_18, scr_start))

    # Ensure Pack 0 is ALWAYS the first video GOP pack (contains 0xBB + 0xBF + 0xE0 0xC1)
    merged: list[bytes] = [video_packs[0][1]]
    vi = 1
    ai = 0
    while ai < len(audio_packs) or vi < len(video_packs):
        if vi >= len(video_packs) or (ai < len(audio_packs) and audio_packs[ai][0] <= video_packs[vi][0]):
            merged.append(audio_packs[ai][1])
            ai += 1
        else:
            merged.append(video_packs[vi][1])
            vi += 1

    stream_bytes = b"".join(merged)
    hdr = bytearray(orig[:stream_off])
    struct.pack_into(">I", hdr, 12, len(stream_bytes))
    end_pts = pts_start + round(len(aus) * 90000 * 1001 / 30000)
    struct.pack_into(">I", hdr, 0x5C, end_pts)
    struct.pack_into(">I", hdr, 0x76, end_pts)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(bytes(hdr) + stream_bytes)
    print(
        f"Remuxed PSMF0015: {args.out} ({len(hdr) + len(stream_bytes):,} bytes; "
        f"orig={len(orig):,} bytes; fits_in_place={len(hdr) + len(stream_bytes) <= len(orig)})"
    )


if __name__ == "__main__":
    main()
