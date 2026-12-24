"""Apple's Game Porting Toolkit in the engine: D3DMetal, for games that need DirectX 12.

Only Apple gives it out, after a sign-in, so the person downloads it. From the file on, everything is done here: its
library goes into the place where Whisky keeps it, and Whisky itself, opened for a moment without a window, checks
Apple's signatures and puts it into its Wine."""

import plistlib
import re
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from . import engine
from .paths import HOME, WHISKY_LIBS
from .proc import run, wait_until

DOWNLOADS = HOME / "Downloads"
STORE = WHISKY_LIBS.parent / "D3DMetal"
NAMES = re.compile(r"(game.?porting.?toolkit|evaluation.?environment).*\.dmg", re.I)
SETTLED = 3  # A browser may still be writing a file that is younger, in seconds
# Every one of these Unix halves is Apple's one library under another name.
BRIDGES = ("d3d10.so", "d3d11.so", "d3d12.so", "dxgi.so")
# Whisky looks for a newer Whisky when it opens and would replace the tested one.
NO_UPDATES = ("-SUEnableAutomaticChecks", "NO", "-SUAutomaticallyUpdate", "NO")


def ready(libs=WHISKY_LIBS):
    lib = libs / "Wine/lib"
    return (lib / "external/libd3dshared.dylib").exists() and (lib / "wine/x86_64-unix/dxgi.so").exists()


def is_kept(store=STORE):
    """It was here before, and only a new engine came without it."""
    return (store / "D3DMetalVersion.plist").exists() and is_library(store / "lib")


def is_library(folder):
    return (folder / "external/libd3dshared.dylib").exists() and (folder / "wine/x86_64-windows/dxgi.dll").exists()


def image(folder=DOWNLOADS, now=None):
    """The newest downloaded toolkit, or None. macOS asks the person once before McGames may look into Downloads."""
    found = []
    try:
        for p in folder.iterdir():
            if NAMES.fullmatch(p.name) and (s := p.stat()).st_size and (now or time.time()) - s.st_mtime > SETTLED:
                found.append((s.st_mtime, p))
    except PermissionError:
        raise RuntimeError("downloads_denied") from None
    except FileNotFoundError:
        return None
    return max(found)[1] if found else None


@contextmanager
def opened(dmg):
    """The image as a folder, read-only and not shown in Finder."""
    with tempfile.TemporaryDirectory() as mount:
        run("/usr/bin/hdiutil", "attach", dmg, "-nobrowse", "-readonly", "-mountpoint", mount)
        try:
            yield Path(mount)
        finally:
            subprocess.run(["/usr/bin/hdiutil", "detach", mount, "-force"], capture_output=True, timeout=60)


@contextmanager
def library(dmg, depth=2):
    """Apple's library inside the image. The toolkit holds it in a second image."""
    with opened(dmg) as root:
        here = next((p for p in (root / "redist/lib", root / "lib") if is_library(p)), None)
        if here:
            yield here
            return
        inner = next((p for p in sorted(root.glob("*.dmg")) if NAMES.fullmatch(p.name)), None)
        if not inner or depth < 2:
            raise RuntimeError("toolkit_unknown")
        with library(inner, depth - 1) as found:
            yield found


def of_apple(lib):
    for name, identifier in (
        ("libd3dshared.dylib", "com.apple.libd3dshared"),
        ("D3DMetal.framework", "com.apple.D3DMetal"),
    ):
        rule = '=identifier "%s" and anchor apple' % identifier
        cmd = ["/usr/bin/codesign", "--verify", "--all-architectures", "-R", rule, str(lib / "external" / name)]
        if subprocess.run(cmd, capture_output=True, timeout=120).returncode:
            return False
    return True


def keep(lib, store=STORE, check=of_apple):
    """Copies the library where Whisky looks for it. The previous one stays until the new one is whole."""
    new, old = store / "lib.new", store / "lib"
    store.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(new, ignore_errors=True)
    try:
        shutil.copytree(lib, new, symlinks=True)
        unix = new / "wine/x86_64-unix"
        unix.mkdir(parents=True, exist_ok=True)
        for name in BRIDGES:
            (unix / name).unlink(missing_ok=True)
            (unix / name).symlink_to("../../external/libd3dshared.dylib")
        if not check(new):
            raise RuntimeError("toolkit_unknown")
        with (new / "external/D3DMetal.framework/Resources/Info.plist").open("rb") as f:
            version = plistlib.load(f)["CFBundleShortVersionString"]
        if old.exists():
            shutil.rmtree(old)
        new.rename(old)
    except shutil.Error, KeyError, plistlib.InvalidFileException, FileNotFoundError:
        raise RuntimeError("toolkit_unknown") from None
    finally:
        shutil.rmtree(new, ignore_errors=True)
    record = {"gptkVersion": version, "importedAt": datetime.now(UTC).replace(tzinfo=None, microsecond=0)}
    (store / "D3DMetalVersion.plist").write_bytes(plistlib.dumps(record))
    return version


def whisky_app():
    r = subprocess.run(["/usr/bin/pgrep", "-x", engine.APP.stem], capture_output=True, text=True, timeout=20)
    return [int(x) for x in r.stdout.split()]


def deploy():
    """Whisky does it at its start. One that the person has open has started already, so it has to be closed first."""
    if whisky_app():
        raise RuntimeError("whisky_open")
    run("/usr/bin/open", "-g", "-j", engine.APP, "--args", *NO_UPDATES)
    try:
        wait_until(ready, 60, "toolkit_unknown")
        time.sleep(5)  # It adds its own small parts right after Apple's.
    finally:
        for pid in whisky_app():
            subprocess.run(["/bin/kill", str(pid)], capture_output=True, timeout=20)


def install(dmg):
    with library(dmg) as lib:
        return keep(lib)
