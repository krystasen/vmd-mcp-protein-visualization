import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_WINDOWS_VMD = Path(os.environ.get("VMD_MCP_DEFAULT_VMD", "vmd.exe"))
DEFAULT_WINDOWS_PICTURE_DIR = Path.home() / "Pictures" / "vmd-mcp"


@dataclass
class VMDConfig:
    vmd_path: str
    work_dir: Path
    picture_dir: Path
    search_paths: list[Path] = field(default_factory=list)
    host: str = "127.0.0.1"
    launch_timeout_seconds: float = 20.0


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_config(config_path: str | None = None) -> VMDConfig:
    root = Path.cwd()
    path = Path(config_path) if config_path else root / "config.json"
    data = _read_json(path)
    vmd_data = data.get("vmd", data)

    configured_path = (
        os.environ.get("VMD_MCP_VMD_PATH")
        or vmd_data.get("path")
        or vmd_data.get("vmd_path")
    )
    if configured_path:
        vmd_path = configured_path
    elif DEFAULT_WINDOWS_VMD.exists():
        vmd_path = str(DEFAULT_WINDOWS_VMD)
    else:
        vmd_path = "vmd"

    work_dir = Path(
        os.environ.get("VMD_MCP_WORK_DIR")
        or vmd_data.get("work_dir")
        or root / ".vmd_mcp"
    ).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)

    picture_dir = Path(
        os.environ.get("VMD_MCP_PICTURE_DIR")
        or vmd_data.get("picture_dir")
        or DEFAULT_WINDOWS_PICTURE_DIR
    ).resolve()
    picture_dir.mkdir(parents=True, exist_ok=True)

    raw_search_paths = vmd_data.get("search_paths") or vmd_data.get("structure_search_paths") or []
    search_paths = [Path(item).resolve() for item in raw_search_paths]

    return VMDConfig(
        vmd_path=vmd_path,
        work_dir=work_dir,
        picture_dir=picture_dir,
        search_paths=search_paths,
        host=vmd_data.get("host", "127.0.0.1"),
        launch_timeout_seconds=float(vmd_data.get("launch_timeout_seconds", 20.0)),
    )
