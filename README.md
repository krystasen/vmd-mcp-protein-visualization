# VMD MCP for Protein Visualization

A small, local MCP server that controls a VMD installation for protein-structure visualization. It supports loading structures/trajectories, sending Tcl, applying drawing presets, and rendering scenes. It does not run molecular dynamics, ESP analysis, Marcus calculations, or KMC.

## Requirements

- Python 3.10 or newer
- VMD 1.9.x or a compatible VMD executable
- `mcp>=1.4.1`

## Install on Windows

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-vmd.txt
$env:PYTHONPATH = (Get-Location).Path
$env:VMD_MCP_VMD_PATH = "C:\path\to\vmd.exe"
python -B -c "import vmd_mcp; print(vmd_mcp.__file__)"
python -B -m vmd_mcp.server
```

The server is a stdio MCP server. The `PYTHONPATH` value must point to the repository root, the directory containing `vmd_mcp`. A JSON configuration can be placed at the working directory as `config.json`; see `examples/config.json.example`.

## MCP client configuration

```json
{
  "mcpServers": {
    "vmd": {
      "command": "python",
      "args": ["-m", "vmd_mcp.server"],
      "env": {
        "PYTHONPATH": "C:\\path\\to\\vmd-mcp-protein-visualization",
        "VMD_MCP_VMD_PATH": "C:\\path\\to\\vmd.exe"
      }
    }
  }
}
```

## Available tools

- `vmd_status`: inspect configuration and the active GUI session.
- `launch_vmd`: launch a visible VMD GUI and Tcl bridge.
- `load_molecule`: load a structure and optional trajectory.
- `execute_tcl`: send Tcl to the visible VMD GUI.
- `run_tcl_batch`: run a headless VMD Tcl script and exit.
- `apply_style`, `apply_style_preset`: apply representations.
- `apply_scene_preset`, `list_scenes`, `list_styles`: inspect or apply presets.
- `render_image`: render the visible scene.
- `close_vmd`: close the GUI session started by the server.

## Protein figure workflow

The reusable workflow for publication-style protein figures is in [`docs/protein-figure-workflow.md`](docs/protein-figure-workflow.md). It covers chain/altloc audits, common Cα fitting, helix selection, element-aware thick sticks, aromatic-ring inner circles, nested local zooms, Tachyon export, and QA.

## Safety

The Tcl bridge executes Tcl inside VMD and must remain bound to `127.0.0.1`. Do not expose it on a public interface. Do not put structure data, trajectories, credentials, or local absolute paths into this repository.

## License

See [`LICENSE`](LICENSE).


## Clean overview rendering

For an unannotated protein overview, the documented workflow now supports a clean style containing only the protein, ligand, and spherical residue markers. It uses VMD/Tachyon ambient occlusion with softened direct lighting, NewCartoon 0.34 96 4.05 0, and a verified 64-bit Tachyon runtime for high-resolution scenes.

The SVG export is Illustrator-compatible SVG 1.1 with an embedded PNG (xlink:href). The molecular render remains an embedded raster image; any optional linework is kept as a separate editable SVG object. If no connection line is requested, the final SVG contains only the embedded image.
