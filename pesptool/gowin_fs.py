# SPDX-FileCopyrightText: 2026 Papilio Labs
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Read Gowin ".fs" bitstreams.

A Gowin .fs file is ASCII text: "//" comment lines, then lines of '0' and '1'
characters, one character per bit. The flash needs the packed bytes (the same
bytes as Gowin's "Binary File" .bin export), so a .fs is packed 8 characters
per byte, most significant bit first, before it is written.
"""

import io
from typing import IO

# Largest .fs we accept: a 2 MiB bitstream is 16 Mi characters plus line ends.
MAX_FS_TEXT_LENGTH = 0x200000 * 8 * 2


def is_gowin_fs_text(data: bytes) -> bool:
    """True when data looks like a .fs file rather than packed bytes."""
    text = data[3:] if data.startswith(b"\xef\xbb\xbf") else data
    text = text.lstrip(b" \t\r\n")
    if not text:
        return False
    if text.startswith(b"//"):
        return True
    return text[:1] in (b"0", b"1")


def parse_gowin_fs(data: bytes) -> bytes:
    """Pack a .fs file's bit characters into bytes, MSB first."""
    if len(data) > MAX_FS_TEXT_LENGTH:
        raise ValueError(f"The .fs file is too large ({len(data)} characters).")
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    bits = []
    for number, line in enumerate(data.split(b"\n"), start=1):
        line = line.strip(b" \t\r")
        if not line or line.startswith(b"//"):
            continue
        if line.strip(b"01 \t"):
            raise ValueError(
                f"Line {number} of the .fs file has a character other than 0 or 1, "
                "so it isn't a Gowin bitstream."
            )
        bits.append(line.replace(b" ", b"").replace(b"\t", b""))
    bit_text = b"".join(bits)
    if len(bit_text) % 8:
        raise ValueError(
            f"The .fs file has {len(bit_text)} bits, "
            "which isn't a whole number of bytes."
        )
    if not bit_text:
        raise ValueError("The .fs file has no bitstream data.")
    return int(bit_text, 2).to_bytes(len(bit_text) // 8, "big")


def gowin_fs_to_bin(file: IO[bytes]) -> IO[bytes]:
    """Return a file of packed bytes for a .fs file, or the file unchanged.

    A file named .fs is always parsed, so malformed text is rejected rather
    than written to flash as ASCII. Any other file is converted only when it
    starts with a "//" comment header and parses cleanly as .fs text;
    otherwise it is treated as raw binary and left untouched.

    The packed bytes are kept in memory under the original file name, so the
    rest of pesptool sees an ordinary binary file and messages still name it.
    """
    named_fs = str(getattr(file, "name", "")).lower().endswith(".fs")
    if named_fs:
        packed_bytes = parse_gowin_fs(file.read())
    else:
        head = file.read(256)
        file.seek(0)
        if not _has_fs_header(head):
            return file
        try:
            packed_bytes = parse_gowin_fs(file.read())
        except ValueError:
            file.seek(0)
            return file
    packed = io.BytesIO(packed_bytes)
    packed.name = file.name
    file.close()
    return packed


def _has_fs_header(data: bytes) -> bool:
    """True when data starts with a "//" comment line, as Gowin .fs files do."""
    text = data[3:] if data.startswith(b"\xef\xbb\xbf") else data
    return text.lstrip(b" \t\r\n").startswith(b"//")
