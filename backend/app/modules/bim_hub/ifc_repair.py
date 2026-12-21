# DDC-CWICR-OE: DataDrivenConstruction - OpenConstructionERP
# Copyright (c) 2026 Artem Boiko / DataDrivenConstruction
"""Repair an IFC file the DDC converter gives up on, so it can be converted.

The IFC converter (ifc2excel 2.0.1) cuts door and window openings out of their
host walls itself. On some real Revit exports, cladding panel walls among them,
that cut leaves it an empty shape, and it then fails the whole file in its
geometry phase (``ValueError: min() iterable argument is empty``). The upload
ends as "Nothing to import" although the model is full of elements.

:func:`bake_openings` writes a copy in which every element that has openings
carries its already-cut body, tessellated by IfcOpenShell (LGPL-3.0), and the
opening links are removed, so the converter has nothing left to cut. Ids,
names, properties, quantity sets, materials, types and placements are left as
they are. IfcOpenShell is optional: without it :func:`repair_available` is
False and the caller reports the converter's failure as before.

The repair runs in its own process (``python -I ifc_repair.py SRC DST``): reading an 80 MB model takes a few GB, which is given back the
moment the process ends instead of staying with the API worker.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import subprocess
import sys
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: The converter's own words for the failure this repair addresses.
GEOMETRY_PHASE = "geometry"


def repair_available() -> bool:
    """True when IfcOpenShell is installed in this environment."""
    return importlib.util.find_spec("ifcopenshell") is not None


def failed_in_geometry(report_path: Path | None) -> bool:
    """True when the converter's ``result.json`` says it failed while building geometry."""
    if report_path is None:
        return False
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return (
        isinstance(report, dict) and report.get("status") == "FAILED" and report.get("failure_phase") == GEOMETRY_PHASE
    )


def bake_openings(src: Path, dst: Path) -> dict[str, int]:
    """Write ``dst``: ``src`` with every opening already cut into its host's body.

    Returns counts: ``hosts`` with openings, ``baked`` hosts rewritten,
    ``failed`` hosts IfcOpenShell could not shape (left as they were, openings
    kept), ``links_removed`` opening links dropped.
    """
    import ifcopenshell
    import ifcopenshell.geom
    import ifcopenshell.util.unit

    model = ifcopenshell.open(str(src))
    to_file_units = 1.0 / ifcopenshell.util.unit.calculate_unit_scale(model)
    settings = ifcopenshell.geom.settings()  # object-local coordinates, openings applied

    rels = model.by_type("IfcRelVoidsElement")
    hosts = {rel.RelatingBuildingElement for rel in rels}
    baked: set[Any] = set()
    failed = 0
    for host in hosts:
        bodies = [
            rep
            for rep in (host.Representation.Representations if host.Representation else ())
            if rep.RepresentationIdentifier == "Body"
        ]
        if not bodies:
            continue
        try:
            shape = ifcopenshell.geom.create_shape(settings, host)
        except Exception:  # noqa: BLE001 - one bad element must not stop the repair
            failed += 1
            continue
        verts, faces = shape.geometry.verts, shape.geometry.faces
        if not faces:
            failed += 1
            continue
        points = [
            model.createIfcCartesianPoint(
                (verts[i] * to_file_units, verts[i + 1] * to_file_units, verts[i + 2] * to_file_units)
            )
            for i in range(0, len(verts), 3)
        ]
        brep = model.createIfcFacetedBrep(
            model.createIfcClosedShell(
                [
                    model.createIfcFace(
                        [
                            model.createIfcFaceOuterBound(
                                model.createIfcPolyLoop([points[faces[i]], points[faces[i + 1]], points[faces[i + 2]]]),
                                True,
                            )
                        ]
                    )
                    for i in range(0, len(faces), 3)
                ]
            )
        )
        # Keep the element's colour: move the first style found onto the new body.
        styled = next(
            (inv for item in bodies[0].Items for inv in model.get_inverse(item) if inv.is_a("IfcStyledItem")),
            None,
        )
        if styled is not None:
            styled.Item = brep
        for body in bodies:
            body.Items = [brep]
            body.RepresentationType = "Brep"
        baked.add(host)

    removed = 0
    for rel in rels:
        if rel.RelatingBuildingElement in baked:
            model.remove(rel)
            removed += 1
    model.write(str(dst))
    return {"hosts": len(hosts), "baked": len(baked), "failed": failed, "links_removed": removed}


def repair_in_subprocess(src: Path, dst: Path, *, timeout: float) -> dict[str, int] | None:
    """Run :func:`bake_openings` in a child process; the counts, or None when it failed."""
    try:
        proc = subprocess.run(  # noqa: S603 - argv list, no shell
            # -I: isolated, and the script's own folder is not put on sys.path,
            # so nothing in this package can shadow a library module.
            [sys.executable, "-I", str(Path(__file__).resolve()), str(src), str(dst)],
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        logger.warning("IFC repair timed out for %s", src.name)
        return None
    if proc.returncode != 0 or not dst.is_file():
        logger.warning(
            "IFC repair failed for %s (exit %d): %s",
            src.name,
            proc.returncode,
            proc.stderr.decode("utf-8", errors="replace")[-300:],
        )
        return None
    try:
        lines = proc.stdout.decode("utf-8", errors="replace").strip().splitlines()
        return json.loads(lines[-1]) if lines else {}
    except ValueError:
        return {}


if __name__ == "__main__":  # pragma: no cover - exercised through repair_in_subprocess
    print(json.dumps(bake_openings(Path(sys.argv[1]), Path(sys.argv[2]))))
