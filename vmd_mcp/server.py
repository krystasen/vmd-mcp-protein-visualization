from mcp.server.fastmcp import FastMCP

from .config import load_config
from .controller import VMDController
from .templates import SCENE_PRESETS, STYLE_PRESETS, preset_script


mcp = FastMCP("VMD Drawing Service")
controller = VMDController(load_config())


@mcp.tool()
async def vmd_status() -> dict:
    """Return the current VMD MCP configuration and active GUI session."""
    return controller.info()


@mcp.tool()
async def launch_vmd(
    structure_file: str | None = None,
    trajectory_file: str | None = None,
    script: str | None = None,
) -> dict:
    """Launch a visible local VMD GUI and start the local Tcl bridge."""
    return await controller.launch_gui(structure_file, trajectory_file, script)


@mcp.tool()
async def load_molecule(
    structure_file: str | None = None,
    trajectory_file: str | None = None,
) -> dict:
    """Load a structure and optional trajectory into the visible VMD GUI."""
    return await controller.load_molecule(structure_file, trajectory_file)


@mcp.tool()
async def execute_tcl(script: str) -> dict:
    """Execute Tcl in the visible VMD GUI through the local bridge."""
    return await controller.send_script(script)


@mcp.tool()
async def run_tcl_batch(
    script: str,
    structure_file: str | None = None,
    trajectory_file: str | None = None,
    timeout_seconds: int = 120,
) -> dict:
    """Run Tcl in headless VMD text mode and exit after completion."""
    return await controller.run_batch_script(
        script,
        structure_file=structure_file,
        trajectory_file=trajectory_file,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
async def list_styles() -> dict:
    """List built-in VMD style presets."""
    return {"styles": STYLE_PRESETS}


@mcp.tool()
async def list_scenes() -> dict:
    """List complete VMD scene presets for publication-style rendering."""
    return {"scenes": SCENE_PRESETS}


@mcp.tool()
async def apply_style_preset(template_name: str) -> dict:
    """Apply a built-in style preset to the visible VMD GUI."""
    if template_name not in STYLE_PRESETS:
        return {
            "success": False,
            "error": f"Unknown template: {template_name}",
            "available": list(STYLE_PRESETS),
        }
    return await controller.send_script(preset_script(template_name))


@mcp.tool()
async def apply_scene_preset(preset_name: str = "publication_protein") -> dict:
    """Apply a complete scene preset with materials, lighting, colors, and camera."""
    if preset_name not in SCENE_PRESETS:
        return {
            "success": False,
            "error": f"Unknown scene preset: {preset_name}",
            "available": list(SCENE_PRESETS),
        }
    return await controller.apply_scene_preset(preset_name)


@mcp.tool()
async def apply_style(
    selection: str = "protein",
    representation: str = "NewCartoon",
    color: str = "Structure",
    material: str = "Opaque",
    clear_existing: bool = True,
) -> dict:
    """Apply a custom VMD representation to the visible GUI."""
    return await controller.apply_style(
        selection=selection,
        representation=representation,
        color=color,
        material=material,
        clear_existing=clear_existing,
    )


@mcp.tool()
async def render_image(
    output_file: str | None = None,
    width: int = 1600,
    height: int = 1200,
    background: str = "white",
) -> dict:
    """Render the current visible VMD scene to an image file.

    If output_file is omitted, the image is saved in the configured picture_dir.
    """
    return await controller.render_image(output_file, width, height, background)


@mcp.tool()
async def close_vmd() -> dict:
    """Close the VMD GUI session launched by this MCP server."""
    return await controller.close()


if __name__ == "__main__":
    mcp.run()
