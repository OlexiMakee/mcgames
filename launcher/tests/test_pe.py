import struct

from gamedeck import pe


def program(names, wide=True):
    """The smallest file with a header and a list of libraries."""
    optional = 240 if wide else 224
    head = bytearray(0x400)
    head[:2], head[0x3C:0x40] = b"MZ", struct.pack("<I", 0x80)
    head[0x80:0x98] = struct.pack("<4sHHIIIHH", b"PE\0\0", 0x8664 if wide else 0x14C, 1, 0, 0, 0, optional, 0)
    head[0x98:0x9A] = struct.pack("<H", 0x20B if wide else 0x10B)
    at = 0x98 + (112 if wide else 96) + 8
    head[at : at + 8] = struct.pack("<II", 0x1000, 0x100)
    at = 0x98 + optional
    head[at : at + 40] = struct.pack("<8sIIII16x", b".idata", 0x400, 0x1000, 0x400, 0x400)
    table, texts = b"", b""
    for n in names:
        table += struct.pack("<IIIII", 0, 0, 0, 0x1200 + len(texts), 0)
        texts += n.encode() + b"\0"
    return bytes(head) + (table + bytes(20)).ljust(0x200, b"\0") + texts.ljust(0x200, b"\0")


def test_the_program_names_its_directx(tmp_path):
    exe = tmp_path / "game.exe"
    for wide in (True, False):
        exe.write_bytes(program(["KERNEL32.dll", "d3d11.dll", "D3D9.dll", "d3dx9_43.dll"], wide))
        assert pe.imports(exe)[:2] == ["kernel32.dll", "d3d11.dll"]
        assert pe.bits(exe) == (64 if wide else 32)
        assert pe._direct3d(str(exe), wide) == [9, 11]


def test_a_file_that_says_nothing(tmp_path):
    other = tmp_path / "readme.exe"
    for data in (b"", b"MZ", b"MZ" + bytes(200), program([])[:0x300], b"text " * 100):
        other.write_bytes(data)
        assert pe.imports(other) == []
    assert pe.imports(tmp_path / "none.exe") == [] and pe.direct3d(tmp_path / "none.exe") == []
