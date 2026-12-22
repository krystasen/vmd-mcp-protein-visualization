from pathlib import Path


STYLE_PRESETS: dict[str, dict[str, str]] = {
    "protein_cartoon": {
        "selection": "protein",
        "representation": "NewCartoon",
        "color": "Structure",
    },
    "protein_surface": {
        "selection": "protein",
        "representation": "QuickSurf",
        "color": "ResType",
    },
    "ligand_licorice": {
        "selection": "not protein and not water",
        "representation": "Licorice 0.25 12.0 12.0",
        "color": "Name",
    },
    "water_points": {
        "selection": "water",
        "representation": "Points 1.0",
        "color": "Name",
    },
}

SCENE_PRESETS: dict[str, dict[str, str]] = {
    "publication_protein": {
        "description": "Muted chain-colored cartoon with ligand/heme focus, tight framing, and soft studio lighting.",
    },
    "surface_interface": {
        "description": "Soft transparent protein surface with highlighted non-protein interface atoms.",
    },
    "dark_ligand_focus": {
        "description": "Dark-background ligand binding view with a muted cartoon context.",
    },
    "binding_site_closeup": {
        "description": "Close-up ligand pocket view with nearby residues, heme, and ligand emphasized.",
    },
}


def tcl_path(path: str | Path) -> str:
    value = Path(path).resolve().as_posix()
    return "{" + value.replace("}", r"\}") + "}"


def load_molecule_script(
    structure_file: str | None = None,
    trajectory_file: str | None = None,
    structure_type: str | None = None,
    trajectory_type: str | None = None,
) -> str:
    lines: list[str] = []
    if structure_file:
        file_type = f" type {structure_type}" if structure_type else ""
        lines.append(f"mol new {tcl_path(structure_file)}{file_type} waitfor all")
    if trajectory_file:
        file_type = f" type {trajectory_type}" if trajectory_type else ""
        lines.append(f"mol addfile {tcl_path(trajectory_file)}{file_type} waitfor all")
    if lines:
        lines.extend(["mol top [expr [molinfo num]-1]", "display resetview", "display update"])
    return "\n".join(lines)


def style_script(
    selection: str = "protein",
    representation: str = "NewCartoon",
    color: str = "Structure",
    material: str = "Opaque",
    molecule: str = "top",
    clear_existing: bool = True,
) -> str:
    lines: list[str] = []
    if clear_existing:
        lines.append(f"mol delrep 0 {molecule}")
    lines.extend(
        [
            f"mol selection {{{selection}}}",
            f"mol representation {representation}",
            f"mol color {color}",
            f"mol material {material}",
            f"mol addrep {molecule}",
            "display resetview",
            "display update",
        ]
    )
    return "\n".join(lines)


def preset_script(template_name: str) -> str:
    preset = STYLE_PRESETS[template_name]
    return style_script(
        selection=preset["selection"],
        representation=preset["representation"],
        color=preset["color"],
    )


def scene_preset_script(preset_name: str) -> str:
    if preset_name == "publication_protein":
        return _publication_protein_scene()
    if preset_name == "surface_interface":
        return _surface_interface_scene()
    if preset_name == "dark_ligand_focus":
        return _dark_ligand_focus_scene()
    if preset_name == "binding_site_closeup":
        return _binding_site_closeup_scene()
    raise KeyError(preset_name)


def render_script(
    output_file: str,
    width: int = 1600,
    height: int = 1200,
    background: str = "white",
) -> str:
    return "\n".join(
        [
            f"display resize {int(width)} {int(height)}",
            publication_display_script(background),
            "display update",
            f"render TachyonInternal {tcl_path(output_file)}",
            f"puts \"IMAGE_SAVED:{Path(output_file).resolve().as_posix()}\"",
        ]
    )


def publication_display_script(background: str = "white") -> str:
    return "\n".join(
        [
            "display projection Orthographic",
            "display antialias on",
            "display depthcue off",
            "display shadows on",
            "display ambientocclusion on",
            "display aoambient 0.800000",
            "display aodirect 0.300000",
            _background_command(background),
            "axes location Off",
        ]
    )


def material_setup_script() -> str:
    return r"""
proc vmd_mcp_material {name ambient diffuse specular shininess opacity outline} {
    catch {material add $name}
    catch {material change ambient $name $ambient}
    catch {material change diffuse $name $diffuse}
    catch {material change specular $name $specular}
    catch {material change shininess $name $shininess}
    catch {material change opacity $name $opacity}
    catch {material change outline $name $outline}
}

vmd_mcp_material mcp_soft 0.28 0.78 0.08 0.20 1.00 0.55
vmd_mcp_material mcp_gloss 0.16 0.55 0.62 0.75 1.00 0.18
vmd_mcp_material mcp_surface 0.34 0.72 0.04 0.10 0.36 0.70
vmd_mcp_material mcp_focus 0.18 0.62 0.48 0.55 1.00 0.24
vmd_mcp_material mcp_matte 0.38 0.74 0.02 0.05 1.00 0.72
vmd_mcp_material mcp_faint 0.42 0.62 0.02 0.05 0.22 0.80
"""


def _clear_representations() -> str:
    return r"""
set topmol [molinfo top]
set reps [molinfo $topmol get numreps]
for {set i [expr {$reps - 1}]} {$i >= 0} {incr i -1} {
    mol delrep $i $topmol
}
"""


def _rep(selection: str, representation: str, color: str, material: str) -> str:
    return "\n".join(
        [
            f"mol selection {{{selection}}}",
            f"mol representation {representation}",
            f"mol color {color}",
            f"mol material {material}",
            "mol addrep top",
        ]
    )


def _scene_frame(background: str, extra: str) -> str:
    return "\n".join(
        [
            material_setup_script(),
            color_setup_script(),
            publication_display_script(background),
            _clear_representations(),
            extra,
            "display resetview",
            "rotate x by -64",
            "rotate y by 11",
            "rotate z by 18",
            "scale by 1.72",
            "display update",
        ]
    )


def _publication_protein_scene() -> str:
    return _scene_frame(
        "white",
        "\n".join(
            [
                _rep("protein and chain A", "NewCartoon 0.360000 14.000000 4.600000 0", "ColorID 10", "mcp_matte"),
                _rep("protein and chain B", "NewCartoon 0.360000 14.000000 4.600000 0", "ColorID 11", "mcp_matte"),
                _rep("protein and chain C", "NewCartoon 0.360000 14.000000 4.600000 0", "ColorID 12", "mcp_matte"),
                _rep("protein and chain D", "NewCartoon 0.360000 14.000000 4.600000 0", "ColorID 13", "mcp_matte"),
                _rep("resname HEM", "Licorice 0.340000 18.000000 18.000000", "Name", "mcp_gloss"),
                _rep("resname BHF", "Licorice 0.420000 22.000000 22.000000", "Name", "mcp_focus"),
                _rep("resname NO3", "VDW 0.360000 16.000000", "Name", "mcp_gloss"),
            ]
        ),
    )


def _surface_interface_scene() -> str:
    return _scene_frame(
        "white",
        "\n".join(
            [
                _rep("protein", "QuickSurf", "Chain", "mcp_surface"),
                _rep("protein and backbone", "NewCartoon 0.220000 8.000000 3.500000 0", "Structure", "mcp_soft"),
                _rep("not protein and not water", "Licorice 0.300000 14.000000 14.000000", "Name", "mcp_focus"),
            ]
        ),
    )


def _dark_ligand_focus_scene() -> str:
    return _scene_frame(
        "black",
        "\n".join(
            [
                _rep("protein", "NewCartoon 0.240000 8.000000 3.800000 0", "ColorID 8", "mcp_soft"),
                _rep("not protein and not water", "Licorice 0.320000 16.000000 16.000000", "Name", "mcp_gloss"),
                _rep("same residue as within 4 of (not protein and not water)", "Licorice 0.160000 10.000000 10.000000", "ResType", "mcp_focus"),
            ]
        ),
    )


def _binding_site_closeup_scene() -> str:
    return "\n".join(
        [
            material_setup_script(),
            color_setup_script(),
            publication_display_script("white"),
            _clear_representations(),
            "set focus_chain A",
            "set ligand_sel \"chain $focus_chain and resname BHF\"",
            "set ligand [atomselect top $ligand_sel]",
            "if {[$ligand num] == 0} {set ligand_sel \"chain $focus_chain and not protein and not water and not ions and not resname HEM\"}",
            _rep("protein and chain A", "NewCartoon 0.100000 5.000000 2.400000 0", "ColorID 6", "mcp_faint"),
            _rep("chain A and resname HEM", "Licorice 0.340000 18.000000 18.000000", "Name", "mcp_gloss"),
            _rep("$ligand_sel", "Licorice 0.540000 30.000000 30.000000", "Name", "mcp_focus"),
            _rep("protein and chain A and same residue as within 4.5 of ($ligand_sel)", "Licorice 0.260000 18.000000 18.000000", "ColorID 4", "mcp_matte"),
            "set sel [atomselect top $ligand_sel]",
            "if {[$sel num] > 0} {molinfo top set center [measure center $sel weight mass]}",
            "display resetview",
            "rotate x by -48",
            "rotate y by -32",
            "rotate z by 16",
            "scale by 5.20",
            "display update",
        ]
    )


def color_setup_script() -> str:
    return r"""
color change rgb 4 0.920 0.520 0.120
color change rgb 6 0.620 0.670 0.720
color change rgb 7 0.880 0.880 0.840
color change rgb 9 0.100 0.580 0.620
color change rgb 10 0.070 0.420 0.500
color change rgb 11 0.700 0.320 0.260
color change rgb 12 0.420 0.510 0.330
color change rgb 13 0.490 0.400 0.620
"""


def _background_command(background: str) -> str:
    if background == "mcp_warm_white":
        return "color Display Background white"
    return f"color Display Background {background}"
