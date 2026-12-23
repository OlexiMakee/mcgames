"""Makes the whole project searchable for memory_os: writes map/, then indexes code, window, native parts and notes."""

import subprocess
import sys
from pathlib import Path

import map as project_map

TOOL = Path(sys.executable).with_name("memory-os")


def run(*args):
    subprocess.run([str(TOOL), "--root", str(project_map.ROOT), *args], check=True)


if __name__ == "__main__":
    project_map.main()
    if not TOOL.exists():
        sys.exit("memory_os is not installed here: see AGENTS.md")
    run("codebase", "index", "--format", "text")
    run("sync")
