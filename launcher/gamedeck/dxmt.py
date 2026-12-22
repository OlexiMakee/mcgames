"""A newer DXMT inside Whisky's engine. The replaced files are kept, so `restore` brings them back."""
import hashlib
import os
import shutil

from .paths import DATA, WHISKY_LIBS

BACKUP = DATA / "backup/dxmt-original"
WINE = "Wine/lib/wine"
MARKER, STUB = b"Wine builtin DLL", slice(64, 96)
# winemetal.so of DXMT 0.80, the one that came with engine 4.8.11. Any other version is left alone: it may be newer than ours.
SHIPPED = "117a9e5f959a7c13e156947b07f18f055804ee8f2023f0ae461f3f23184d6e18"


def targets(release):
    """(source, path inside LIBS). winemetal is Wine's half and must match the DLLs."""
    for arch, short in (("x86_64-windows", "x64"), ("i386-windows", "x32")):
        for f in sorted((release / arch).glob("*.dll")):
            yield f, "DXMT/%s/%s" % (short, f.name)
        yield release / arch / "winemetal.dll", "%s/%s/winemetal.dll" % (WINE, arch)
    yield release / "x86_64-unix/winemetal.so", WINE + "/x86_64-unix/winemetal.so"


def like_original(new, old):
    """Whisky refuses D3D DLLs that carry Wine's builtin marker, and upstream releases do. The marker sits in the
    unused DOS stub, so taking those 32 bytes from the shipped DLL changes no code."""
    if new[STUB].startswith(MARKER) and not old[STUB].startswith(MARKER):
        return new[:STUB.start] + old[STUB] + new[STUB.stop:]
    return new


def put(src, dst, old=None):
    # New file, then rename: a process that still has the old one open is not disturbed.
    tmp = dst.with_name(dst.name + ".new")
    if old and dst.suffix == ".dll":
        tmp.write_bytes(like_original(src.read_bytes(), old.read_bytes()))
    else:
        shutil.copy2(src, tmp)
    os.replace(tmp, dst)


def current(libs=WHISKY_LIBS):
    path = libs / WINE / "x86_64-unix/winemetal.so"
    return path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() != SHIPPED


def install(release, libs=WHISKY_LIBS, backup=BACKUP):
    pairs = list(targets(release))
    missing = [r for s, r in pairs if not s.is_file() or not (libs / r).is_file()]
    if missing:
        raise RuntimeError("unexpected DXMT layout: %s" % missing[:3])
    for _, rel in pairs:
        (backup / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(libs / rel, backup / rel)
    for src, rel in pairs:
        put(src, libs / rel, backup / rel)


def restore(libs=WHISKY_LIBS, backup=BACKUP):
    for p in backup.rglob("*"):
        if p.is_file():
            put(p, libs / p.relative_to(backup))
