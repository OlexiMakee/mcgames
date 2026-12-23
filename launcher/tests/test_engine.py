import plistlib
import struct

from gamedeck import engine, engine_dxmt, engine_fix, engine_sound, macho


def test_builtin_marker_goes_only_where_whisky_ships_without_it():
    head, stub, marker = b"M" * 64, b"S" * 32, b"Wine builtin DLL".ljust(32, b"\0")
    assert engine_dxmt.like_original(head + marker + b"new", head + stub + b"old") == head + stub + b"new"
    assert engine_dxmt.like_original(head + marker + b"new", head + marker + b"old") == head + marker + b"new"


def program(code, name=b"_macdrv_DestroyWindow", calls=("CFRelease", "free", "CFDictionaryRemoveValue", "unlock")):
    """The smallest Intel library with this code and one 6-byte stub for each called function."""
    text, stubs = 1024, 1024 + len(code)
    names = [name, *(b"_" + c.replace("unlock", "pthread_mutex_unlock").encode() for c in calls)]
    table, strings = [], b"\0"
    for i, n in enumerate(names):
        table.append(struct.pack("<IBBHQ", len(strings), 0x0F if i == 0 else 0x01, 1, 0, text if i == 0 else 0))
        strings += n + b"\0"

    def section(n, at, size, first=0, each=0):
        return struct.pack("<16s16sQQIIIIIIII", n, b"__TEXT", at, size, at, 0, 0, 0, 0, first, each, 0)

    symbols = stubs + 6 * len(calls)
    indirect = symbols + 16 * len(table)
    segment = section(b"__text", text, len(code)) + section(b"__stubs", stubs, 6 * len(calls), 0, 6)
    commands = struct.pack("<II16sQQQQiiII", 0x19, 72 + 160, b"__TEXT", 0, 0, 0, 0, 7, 5, 2, 0) + segment
    commands += struct.pack("<IIIIII", 0x2, 24, symbols, len(table), indirect + 4 * len(calls), len(strings))
    commands += struct.pack("<II18I", 0xB, 80, *[0] * 12, indirect, len(calls), 0, 0, 0, 0)
    head = struct.pack("<IiiIIIII", 0xFEEDFACF, 0x01000007, 3, 6, 3, len(commands), 0, 0)
    order = b"".join(struct.pack("<I", i + 1) for i in range(len(calls)))
    return (head + commands).ljust(text, b"\0") + code + b"\xcc" * 6 * len(calls) + b"".join(table) + order + strings


def destroy_window(corrected=False, register=b"\x4c\x89\xf7"):
    """The end of the function as the compiler writes it, with calls that lead to the stubs."""
    release = [b"\x49\x8b\x7e\x68\x48\x85\xff\x74\x05", 0, b"\x49\x8b\x7e\x18", 1]
    unlock = [b"\x48\x8b\x3d\x30\0\0\0\x48\x89\xde", 2, b"\x48\x8d\x3d\x50\0\0\0", 3]
    parts = [b"\x90\x90", *(unlock + release if corrected else release + unlock), register + b"\x5b\x5d\xe9\0\0\0\0"]
    size = sum(5 if isinstance(p, int) else len(p) for p in parts)
    code = b""
    for p in parts:
        code += b"\xe8" + struct.pack("<i", size + 6 * p - len(code) - 5) if isinstance(p, int) else p
    return code


def called(data):
    """Names of the library functions, in the order in which the code calls them."""
    m, code = macho.MachO(data), len(destroy_window())
    return [n for at in range(1025, 1024 + code - 4) if data[at - 1] == 0xE8 and (n := m.called(at))]


def test_engine_correction_moves_the_unlock_before_the_release():
    data = program(destroy_window())
    new = engine_fix.unlock_first(data)
    assert called(data) == ["CFRelease", "free", "CFDictionaryRemoveValue", "pthread_mutex_unlock"]
    assert called(new) == ["CFDictionaryRemoveValue", "pthread_mutex_unlock", "CFRelease", "free"]
    assert len(new) == len(data) and engine_fix.unlock_first(new) == new


def test_engine_correction_does_not_depend_on_registers_and_names():
    assert engine_fix.unlock_first(program(destroy_window(register=b"\x48\x89\xdf")))
    stripped = program(destroy_window(), name=b"_something_else")
    assert called(engine_fix.unlock_first(stripped))[0] == "CFDictionaryRemoveValue"


def test_unknown_engine_is_left_alone():
    assert engine_fix.unlock_first(b"another version") is None
    assert engine_fix.unlock_first(program(b"\x90" * 80)) is None
    # The same instructions, but other functions behind the calls.
    assert engine_fix.unlock_first(program(destroy_window(), calls=("CFRetain", "free", "x", "unlock"))) is None


def library(folder, code, version):
    (folder / engine_fix.WINEMAC).parent.mkdir(parents=True, exist_ok=True)
    (folder / engine_fix.WINEMAC).write_bytes(program(code))
    (folder / engine_fix.VERSION).write_bytes(plistlib.dumps({"version": version}))
    return folder


def test_the_last_good_engine_comes_back_after_an_unknown_one(tmp_path):
    libs, kept = tmp_path / "Libraries", tmp_path / "kept/Libraries"
    library(libs, destroy_window(True), 1)
    assert engine_fix.keep(libs, kept) and not engine_fix.keep(libs, kept)
    library(libs, b"\x90" * 80, 2)
    assert not engine_fix.keep(libs, kept)  # An engine without the correction never replaces the good copy.
    assert not engine_fix.ensure(lambda: False, libs, kept) and not engine_fix.corrected(libs)
    assert engine_fix.ensure(lambda: True, libs, kept) and engine_fix.corrected(libs)
    assert plistlib.loads((tmp_path / "Libraries.replaced" / engine_fix.VERSION).read_bytes()) == {"version": 2}
    library(libs, destroy_window(True), 3)
    assert engine_fix.keep(libs, kept) and engine_fix.stamp(kept) == engine_fix.stamp(libs)


def test_a_program_and_its_arguments_reach_the_engine_apart(monkeypatch):
    monkeypatch.setattr(engine, "config", lambda: {"bottle": "Steam"})
    whisky = str(engine.WHISKY_CMD)
    assert engine.command("g.exe") == [whisky, "run", "Steam", "g.exe"]
    assert engine.command("g.exe", "-w", 1) == [whisky, "run", "Steam", "g.exe", "--", "-w", "1"]
    assert engine.command("g.exe", "/S", wait=True) == [whisky, "run", "Steam", "g.exe", "--follow", "--", "/S"]


def test_the_start_program_loads_the_sound_guard_once_and_keeps_its_place(tmp_path):
    data, guard = program(b"\x90" * 80), tmp_path / "guard"
    new = engine_sound.with_guard(data)
    assert len(new) == len(data) and new[1024:] == data[1024:] and engine_sound.NAME in new[:1024]
    assert macho.MachO(new).names == macho.MachO(data).names and engine_sound.with_guard(new) == new
    assert engine_sound.with_guard(b"another program") is None
    assert engine_sound.with_guard(data[:400] + b"x" + data[401:]) is None  # Something else is in the free place.
    loader = tmp_path / engine_sound.LOADER
    loader.parent.mkdir(parents=True)
    loader.write_bytes(data)
    loader.chmod(0o755)
    assert not engine_sound.protect(tmp_path, guard) and loader.read_bytes() == data
    guard.write_bytes(b"library")
    assert engine_sound.protect(tmp_path, guard) and loader.read_bytes() == new and loader.stat().st_mode & 0o111
    assert loader.with_name("mcgames-sound-guard.dylib").read_bytes() == b"library"
