"""Shared authoritative Hangul Shift-JIS / JIS2UCS encoder and token validator.

Maps all 2,350 KS X 1001 Hangul syllables to JIS X 0208 rows 0x30..0x48 (94 cols/row),
leaving ASCII, fullwidth punctuation/symbols (0x21..0x28), and $XX control tokens intact.
"""

from __future__ import annotations

import re

TOKEN_RE = re.compile(r"\$(?:[0-9a-zA-Z]{2}|j(?![0-9a-zA-Z]))")
PROTECTED_SPAN_RE = re.compile(r"\$(?:[0-9a-zA-Z]{2}|j(?![0-9a-zA-Z]))|%[0-9]*[a-zA-Z]")


_FW_PUNCT = {
    "!": "！",
    "?": "？",
    ":": "：",
    "(": "（",
    ")": "）",
    "~": "～",
    "-": "－",
}


def _to_fullwidth_ascii_alnum(ch: str) -> str:
    """Convert half-width ASCII A-Z, a-z, 0-9 and wide punctuation to full-width CP932."""
    o = ord(ch)
    if (0x30 <= o <= 0x39) or (0x41 <= o <= 0x5A) or (0x61 <= o <= 0x7A):
        return chr(o + 0xFEE0)
    return _FW_PUNCT.get(ch, ch)


def jis_to_sjis(j1: int, j2: int) -> tuple[int, int]:
    """Convert JIS X 0208 (0x21..0x7E, 0x21..0x7E) to Shift-JIS."""
    if not (0x21 <= j1 <= 0x7E and 0x21 <= j2 <= 0x7E):
        raise ValueError(f"Out-of-range JIS X 0208 code: 0x{j1:02X}{j2:02X}")
    if j1 & 1:
        s1 = ((j1 + 1) >> 1) + 0x70
        s2 = j2 + 0x1F
        if s2 >= 0x7F:
            s2 += 1
    else:
        s1 = (j1 >> 1) + 0x70
        s2 = j2 + 0x7E
    if s1 >= 0xA0:
        s1 += 0x40
    return s1, s2


class HangulSjisCodec:
    """Deterministic KS X 1001 Hangul -> Shift-JIS / JIS2UCS codec."""

    def __init__(self, start_row: int = 0x30) -> None:
        self.start_row = start_row
        self.char_to_sjis: dict[str, bytes] = {}
        self.sjis_to_char: dict[bytes, str] = {}
        self.jis_to_ucs: dict[int, int] = {}

        syllables: list[str] = []
        for b1 in range(0xB0, 0xC9):
            for b2 in range(0xA1, 0xFF):
                syllables.append(bytes([b1, b2]).decode("euc-kr"))
        if len(syllables) != 2350:
            raise RuntimeError(f"Expected 2350 KS X 1001 syllables, got {len(syllables)}")

        for idx, ch in enumerate(syllables):
            j1 = start_row + (idx // 94)
            j2 = 0x21 + (idx % 94)
            s1, s2 = jis_to_sjis(j1, j2)
            pair = bytes([s1, s2])
            self.char_to_sjis[ch] = pair
            self.sjis_to_char[pair] = ch
            self.jis_to_ucs[(j1 << 8) | j2] = ord(ch)

    def encode_sjis(self, text: str) -> bytes:
        """Encode translated Korean text to game Shift-JIS bytes. Fails on any unmapped char.

        Converts half-width ASCII alphanumerics (A-Z, a-z, 0-9) outside $XX control tokens and
        printf format specifiers (%s, %08X, etc.) to full-width CP932 so the game's fixed-step
        renderer does not overlap consecutive Latin/digit glyphs.
        """
        out = bytearray()
        unmapped: list[str] = []

        # Identify protected spans ($XX tokens and %... printf specifiers) that must stay raw ASCII
        protected = [False] * len(text)
        for m in PROTECTED_SPAN_RE.finditer(text):
            for idx in range(m.start(), m.end()):
                protected[idx] = True

        for i, ch in enumerate(text):
            if protected[i]:
                out.append(ord(ch))
                continue
            if ch in self.char_to_sjis:
                out.extend(self.char_to_sjis[ch])
                continue
            fw = _to_fullwidth_ascii_alnum(ch)
            if fw != ch:
                out.extend(fw.encode("cp932"))
                continue
            if ch in ("\n", "\r", "\t") or (0x20 <= ord(ch) <= 0x7E):
                out.append(ord(ch))
            else:
                # Allow non-Kanji CP932 symbols/punctuation (rows 0x21..0x28, e.g., 「」『』…！？・★♪)
                try:
                    raw = ch.encode("cp932")
                except UnicodeEncodeError:
                    unmapped.append(ch)
                    continue
                # Reject if raw collides with our remapped Hangul Shift-JIS slots!
                if len(raw) == 2 and raw in self.sjis_to_char:
                    unmapped.append(ch)
                    continue
                out.extend(raw)
        if unmapped:
            uniq = "".join(dict.fromkeys(unmapped))
            raise ValueError(f"Unmapped or colliding characters in SJIS encoding: {uniq!r}")
        return bytes(out)

    def encode_utf8(self, text: str) -> bytes:
        return text.encode("utf-8")


def validate_tokens(source_text: str, translated_text: str) -> None:
    """Verify every required $XX control token in source_text is preserved in translated_text."""
    src_tokens = TOKEN_RE.findall(source_text)
    dst_tokens = TOKEN_RE.findall(translated_text)
    if sorted(src_tokens) != sorted(dst_tokens):
        raise ValueError(
            f"Control token mismatch: source={src_tokens}, translated={dst_tokens}"
        )
