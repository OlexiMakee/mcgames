"""The little of Apple's program format that a correction needs: where a function is, which library calls it makes."""

import struct

HEADER, SEGMENT, SYMTAB, DYSYMTAB = "<IiiIIIII", 0x19, 0x2, 0xB
X86_64 = 0x01000007


class MachO:
    """One 64-bit Intel program. Offsets are places in the file; all code here has the same distance in memory."""

    def __init__(self, data):
        magic, cpu, _, _, count, *_ = struct.unpack_from(HEADER, data)
        if magic != 0xFEEDFACF or cpu != X86_64:
            raise ValueError("not an Intel program")
        self.data, self.sections, at, sym, indirect = data, {}, 32, None, None
        for _ in range(count):
            kind, size = struct.unpack_from("<II", data, at)
            if kind == SEGMENT:
                for i in range(struct.unpack_from("<I", data, at + 64)[0]):
                    name, _, addr, length, offset, *_, first, each, _ = struct.unpack_from(
                        "<16s16sQQIIIIIIII", data, at + 72 + 80 * i
                    )
                    self.sections[name.rstrip(b"\0").decode()] = (addr, length, offset, first, each)
            elif kind == SYMTAB:
                sym = struct.unpack_from("<IIII", data, at + 8)
            elif kind == DYSYMTAB:
                indirect = struct.unpack_from("<II", data, at + 56)
            at += size
        if not sym or not indirect or not {"__text", "__stubs"} <= set(self.sections):
            raise ValueError("no symbols")
        table, count, strings, _ = sym
        self.names = []
        for i in range(count):
            name, kind, _, _, value = struct.unpack_from("<IBBHQ", data, table + 16 * i)
            end = data.index(b"\0", strings + name)
            self.names.append((data[strings + name : end].decode("utf-8", "replace"), kind, value))
        self.indirect = indirect

    def function(self, name):
        """(offset, end) of a function; it ends where the next one begins. A stripped program does not tell:
        all of its code."""
        addr, length, offset, *_ = self.sections["__text"]
        starts = sorted(
            {v for _, kind, v in self.names if kind & 0x0E == 0x0E and addr <= v < addr + length} | {addr + length}
        )
        start = next((v for n, kind, v in self.names if n == "_" + name and kind & 0x0E == 0x0E), None)
        if start is None:
            return offset, offset + length
        return start - addr + offset, starts[starts.index(start) + 1] - addr + offset

    def called(self, at):
        """The library function behind the call whose four address bytes are at this offset, or None."""
        text, stubs = self.sections["__text"], self.sections["__stubs"]
        target = at + 4 + struct.unpack_from("<i", self.data, at)[0] - text[2] + text[0]
        i, rest = divmod(target - stubs[0], stubs[4] or 1)
        if rest or not 0 <= target - stubs[0] < stubs[1]:
            return None
        symbol = struct.unpack_from("<I", self.data, self.indirect[0] + 4 * (stubs[3] + i))[0]
        return self.names[symbol][0][1:] if symbol < len(self.names) else None
