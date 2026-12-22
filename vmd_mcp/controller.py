import asyncio
import socket
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .config import VMDConfig
from .templates import load_molecule_script, render_script, scene_preset_script, style_script


STRUCTURE_SUFFIXES = {
    ".pdb",
    ".gro",
    ".psf",
    ".mol2",
    ".sdf",
    ".mae",
    ".cif",
    ".mmcif",
}
TRAJECTORY_SUFFIXES = {".xtc", ".trr", ".dcd", ".nc", ".netcdf", ".lammpstrj"}


@dataclass
class VMDSession:
    pid: int
    host: str
    port: int
    bridge_script: Path


class VMDController:
    def __init__(self, config: VMDConfig):
        self.config = config
        self.process: asyncio.subprocess.Process | None = None
        self.session: VMDSession | None = None

    def info(self) -> dict:
        return {
            "vmd_path": self.config.vmd_path,
            "work_dir": str(self.config.work_dir),
            "picture_dir": str(self.config.picture_dir),
            "search_paths": [str(path) for path in self.config.search_paths],
            "session": None
            if not self.session
            else {
                "pid": self.session.pid,
                "host": self.session.host,
                "port": self.session.port,
                "bridge_script": str(self.session.bridge_script),
            },
        }

    async def launch_gui(
        self,
        structure_file: str | None = None,
        trajectory_file: str | None = None,
        script: str | None = None,
    ) -> dict:
        if self.session and self.process and self.process.returncode is None:
            if structure_file or trajectory_file or script:
                await self.send_script(
                    "\n".join(
                        item
                        for item in [
                            load_molecule_script(structure_file, trajectory_file),
                            script or "",
                        ]
                        if item.strip()
                    )
                )
            return {"success": True, "message": "VMD is already running", **self.info()}

        port = _free_port(self.config.host)
        bridge_script = self._write_bridge_script(port, structure_file, trajectory_file, script)
        self.process = await asyncio.create_subprocess_exec(
            self.config.vmd_path,
            "-e",
            str(bridge_script),
            cwd=str(self.config.work_dir),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        self.session = VMDSession(
            pid=self.process.pid or -1,
            host=self.config.host,
            port=port,
            bridge_script=bridge_script,
        )
        await self._wait_for_bridge()
        return {"success": True, "message": "VMD GUI launched", **self.info()}

    async def send_script(self, script: str) -> dict:
        if not self.session or not self.process or self.process.returncode is not None:
            await self.launch_gui()
        assert self.session is not None

        script_path = _write_temp_script(self.config.work_dir, script, suffix=".tcl")
        reader, writer = await asyncio.open_connection(self.session.host, self.session.port)
        writer.write(f"SOURCE {script_path.resolve().as_posix()}\n".encode("utf-8"))
        await writer.drain()
        response = (await reader.readline()).decode("utf-8", errors="replace").strip()
        writer.close()
        await writer.wait_closed()
        success = response == "OK"
        return {
            "success": success,
            "response": response,
            "script_path": str(script_path),
            **self.info(),
        }

    async def run_batch_script(
        self,
        script: str,
        structure_file: str | None = None,
        trajectory_file: str | None = None,
        timeout_seconds: int = 120,
    ) -> dict:
        batch_script = "\n".join(
            item
            for item in [
                load_molecule_script(structure_file, trajectory_file),
                script,
                "exit",
            ]
            if item.strip()
        )
        script_path = _write_temp_script(self.config.work_dir, batch_script, suffix=".tcl")
        process = await asyncio.create_subprocess_exec(
            self.config.vmd_path,
            "-dispdev",
            "text",
            "-e",
            str(script_path),
            cwd=str(self.config.work_dir),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout_seconds,
            )
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            return {
                "success": False,
                "return_code": -1,
                "stdout": "",
                "stderr": f"Timed out after {timeout_seconds} seconds",
                "script_path": str(script_path),
            }

        return {
            "success": process.returncode == 0,
            "return_code": process.returncode,
            "stdout": stdout.decode("utf-8", errors="replace"),
            "stderr": stderr.decode("utf-8", errors="replace"),
            "script_path": str(script_path),
        }

    async def load_molecule(
        self,
        structure_file: str | None = None,
        trajectory_file: str | None = None,
    ) -> dict:
        _validate_optional_file(structure_file, STRUCTURE_SUFFIXES)
        _validate_optional_file(trajectory_file, TRAJECTORY_SUFFIXES | STRUCTURE_SUFFIXES)
        script = load_molecule_script(structure_file, trajectory_file)
        return await self.send_script(script)

    async def apply_style(
        self,
        selection: str = "protein",
        representation: str = "NewCartoon",
        color: str = "Structure",
        material: str = "Opaque",
        clear_existing: bool = True,
    ) -> dict:
        return await self.send_script(
            style_script(
                selection=selection,
                representation=representation,
                color=color,
                material=material,
                clear_existing=clear_existing,
            )
        )

    async def apply_scene_preset(self, preset_name: str) -> dict:
        return await self.send_script(scene_preset_script(preset_name))

    async def render_image(
        self,
        output_file: str | None = None,
        width: int = 1600,
        height: int = 1200,
        background: str = "white",
    ) -> dict:
        if output_file:
            output_path = Path(output_file).resolve()
        else:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.config.picture_dir / f"vmd_render_{stamp}.png"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        result = await self.send_script(render_script(str(output_path), width, height, background))
        result["image_path"] = str(output_path)
        return result

    async def close(self) -> dict:
        if self.session:
            try:
                await self.send_script("exit")
            except Exception:
                pass
        if self.process and self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=5)
            except asyncio.TimeoutError:
                self.process.kill()
                await self.process.wait()
        self.process = None
        self.session = None
        return {"success": True, "message": "VMD session closed"}

    def _write_bridge_script(
        self,
        port: int,
        structure_file: str | None,
        trajectory_file: str | None,
        script: str | None,
    ) -> Path:
        startup_script = "\n".join(
            item
            for item in [
                load_molecule_script(structure_file, trajectory_file),
                script or "",
            ]
            if item.strip()
        )
        body = f"""
proc vmd_mcp_accept {{sock addr port}} {{
    fconfigure $sock -buffering line -encoding utf-8
    fileevent $sock readable [list vmd_mcp_handle $sock]
}}

proc vmd_mcp_handle {{sock}} {{
    if {{[eof $sock]}} {{
        close $sock
        return
    }}
    set line [gets $sock]
    if {{$line eq ""}} {{
        return
    }}
    if {{[string first "SOURCE " $line] == 0}} {{
        set script_path [string range $line 7 end]
        set status [catch {{source $script_path}} message]
        if {{$status == 0}} {{
            puts $sock "OK"
        }} else {{
            puts $sock "ERROR $message"
        }}
        flush $sock
    }} else {{
        puts $sock "ERROR unsupported command"
        flush $sock
    }}
}}

socket -server vmd_mcp_accept -myaddr {self.config.host} {port}
puts "VMD_MCP_BRIDGE_READY:{self.config.host}:{port}"
flush stdout
{startup_script}
display update
"""
        bridge_path = self.config.work_dir / f"vmd_mcp_bridge_{port}.tcl"
        bridge_path.write_text(body, encoding="utf-8")
        return bridge_path

    async def _wait_for_bridge(self) -> None:
        assert self.session is not None
        deadline = asyncio.get_running_loop().time() + self.config.launch_timeout_seconds
        while asyncio.get_running_loop().time() < deadline:
            if self.process and self.process.returncode is not None:
                stderr = ""
                if self.process.stderr:
                    stderr = (await self.process.stderr.read()).decode("utf-8", errors="replace")
                raise RuntimeError(f"VMD exited before bridge became ready: {stderr}")
            try:
                reader, writer = await asyncio.open_connection(self.session.host, self.session.port)
                writer.close()
                await writer.wait_closed()
                return
            except OSError:
                await asyncio.sleep(0.25)
        raise TimeoutError("Timed out waiting for VMD Tcl bridge")


def _free_port(host: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def _write_temp_script(work_dir: Path, script: str, suffix: str) -> Path:
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=suffix,
        prefix="vmd_mcp_",
        dir=work_dir,
        delete=False,
        encoding="utf-8",
    ) as handle:
        handle.write(script)
        handle.write("\n")
        return Path(handle.name)


def _validate_optional_file(path: str | None, suffixes: set[str]) -> None:
    if not path:
        return
    resolved = Path(path).resolve()
    if not resolved.exists():
        raise FileNotFoundError(str(resolved))
    if resolved.suffix.lower() not in suffixes:
        raise ValueError(f"Unsupported file suffix for VMD automation: {resolved.suffix}")
