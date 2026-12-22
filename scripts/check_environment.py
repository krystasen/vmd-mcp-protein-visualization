"""Read-only smoke check for a local VMD MCP installation."""
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from pathlib import Path


def main() -> int:
    print(f"python={sys.executable}")
    module = importlib.util.find_spec("vmd_mcp")
    mcp = importlib.util.find_spec("mcp")
    print(f"vmd_mcp={module}")
    print(f"mcp={mcp}")
    configured = os.environ.get("VMD_MCP_VMD_PATH")
    if configured:
        print(f"vmd_exists={Path(configured).is_file()}")
    else:
        print(f"vmd_on_path={shutil.which('vmd') or shutil.which('vmd.exe')}")
    if module is None:
        print("ERROR: set PYTHONPATH to this repository root")
        return 2
    if mcp is None:
        print("ERROR: install requirements-vmd.txt")
        return 3
    print("environment=ready")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
