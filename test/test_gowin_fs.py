# Tests for Gowin .fs bitstream support (host tests, no board needed).

import io
import os
import subprocess
import sys
import tempfile

import pytest

from conftest import need_to_install_package_err

try:
    from pesptool.gowin_fs import gowin_fs_to_bin, is_gowin_fs_text, parse_gowin_fs
except ImportError:
    need_to_install_package_err()


def gowin_bin_sample(length=1024):
    """Bytes shaped like a Gowin bitstream: 0xFF preamble, then the sync word."""
    body = bytes((i * 7) & 0xFF for i in range(length - 24))
    return b"\xff" * 22 + b"\xa5\xc3" + body


def to_fs(data, bytes_per_line=4, line_end="\n"):
    """Write data the way Gowin writes a .fs: comment header, then bit lines."""
    lines = [
        "//Copyright (C)2014-2025 Gowin Semiconductor Corporation.",
        "//Part Number: GW2A-LV18PG256C8/I7",
        "//Device: GW2A-18C",
    ]
    for i in range(0, len(data), bytes_per_line):
        lines.append("".join(f"{b:08b}" for b in data[i : i + bytes_per_line]))
    return (line_end.join(lines) + line_end).encode()


@pytest.mark.host_test
class TestGowinFs:
    def test_fs_packs_to_bin_bytes(self):
        data = gowin_bin_sample()
        assert parse_gowin_fs(to_fs(data, bytes_per_line=232)) == data

    def test_crlf_bom_and_blank_lines(self):
        data = gowin_bin_sample(64)
        fs = b"\xef\xbb\xbf" + to_fs(data, line_end="\r\n") + b"\r\n\r\n"
        assert is_gowin_fs_text(fs)
        assert parse_gowin_fs(fs) == data

    def test_bin_is_not_fs(self):
        assert not is_gowin_fs_text(gowin_bin_sample())
        assert not is_gowin_fs_text(b"\xe9\x03\x02")

    @pytest.mark.parametrize(
        "bad, words",
        [
            (b"//c\n0101\n01x1\n", "Line 3"),
            (b"0101\n", "4 bits"),
            (b"//only a header\n", "no bitstream"),
        ],
    )
    def test_rejects_bad_fs(self, bad, words):
        with pytest.raises(ValueError, match=words):
            parse_gowin_fs(bad)

    def test_file_conversion_keeps_the_name(self):
        data = gowin_bin_sample()
        fs_file = io.BytesIO(to_fs(data))
        fs_file.name = "design.fs"
        packed = gowin_fs_to_bin(fs_file)
        assert packed.read() == data
        assert packed.name == "design.fs"

        bin_file = io.BytesIO(data)
        assert gowin_fs_to_bin(bin_file) is bin_file

    def test_malformed_fs_name_is_rejected(self):
        bad = io.BytesIO(b"x1111111\n" * 8)
        bad.name = "design.fs"
        with pytest.raises(ValueError, match="Line 1"):
            gowin_fs_to_bin(bad)

    @pytest.mark.parametrize("raw", [b"0\xff\x00\x01", b"01010101", b"//\x00\xff binary"])
    def test_raw_binary_is_left_unchanged(self, raw):
        f = io.BytesIO(raw)
        f.name = "data.bin"
        out = gowin_fs_to_bin(f)
        assert out is f
        assert out.read() == raw

    def test_merge_bin_writes_the_same_bytes_for_fs_and_bin(self):
        data = gowin_bin_sample(4096)
        with tempfile.TemporaryDirectory() as tmp:
            fs_path = os.path.join(tmp, "design.fs")
            bin_path = os.path.join(tmp, "design.bin")
            with open(fs_path, "wb") as f:
                f.write(to_fs(data, bytes_per_line=232))
            with open(bin_path, "wb") as f:
                f.write(data)
            outputs = []
            for name in (fs_path, bin_path):
                out = os.path.join(tmp, os.path.basename(name) + ".merged")
                subprocess.check_output(
                    [sys.executable, "-m", "pesptool", "--chip", "esp32s3",
                     "merge-bin", "-o", out, "0x100000", name],
                    stderr=subprocess.STDOUT,
                )
                with open(out, "rb") as f:
                    outputs.append(f.read())
            assert outputs[0] == outputs[1]
            assert outputs[0].endswith(data)
