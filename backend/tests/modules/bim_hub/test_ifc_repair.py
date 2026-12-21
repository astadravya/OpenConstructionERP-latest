# DDC-CWICR-OE: DataDrivenConstruction · OpenConstructionERP
# Copyright (c) 2026 Artem Boiko / DataDrivenConstruction
"""Tests for the IFC repair that lets the converter read files it fails on.

``bake_openings`` runs on a small model built here with IfcOpenShell: a wall
with a door-sized opening. The repaired copy must keep the wall's identity and
data, carry the opening already cut into its body, and have no opening link
left for the converter to cut. ``_retry_after_repair`` is tested with a stub
converter so no converter binary is needed.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.modules.bim_hub import ifc_repair

ifcopenshell = pytest.importorskip("ifcopenshell")
import ifcopenshell.api  # noqa: E402
import ifcopenshell.geom  # noqa: E402


def _wall_with_opening(path: Path) -> str:
    """Write a model with one 4 m x 3 m x 0.2 m wall and a 1 m x 2 m opening; return the wall's GlobalId."""
    run = ifcopenshell.api.run
    # IFC4: building an IFC2X3 file through the API needs owner-history setup the
    # repair does not care about; it reads both schemas the same way.
    model = ifcopenshell.file(schema="IFC4")
    project = run("root.create_entity", model, ifc_class="IfcProject", name="P")
    run("unit.assign_unit", model)
    ctx = run("context.add_context", model, context_type="Model")
    body = run(
        "context.add_context",
        model,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=ctx,
    )
    site = run("root.create_entity", model, ifc_class="IfcSite", name="S")
    run("aggregate.assign_object", model, relating_object=project, products=[site])

    wall = run("root.create_entity", model, ifc_class="IfcWall", name="Basic Wall:AR_200MM:1")
    run("geometry.edit_object_placement", model, product=wall)
    wall_rep = run("geometry.add_wall_representation", model, context=body, length=4.0, height=3.0, thickness=0.2)
    run("geometry.assign_representation", model, product=wall, representation=wall_rep)
    run("spatial.assign_container", model, relating_structure=site, products=[wall])

    opening = run("root.create_entity", model, ifc_class="IfcOpeningElement")
    run("geometry.edit_object_placement", model, product=opening)
    op_rep = run("geometry.add_wall_representation", model, context=body, length=1.0, height=2.0, thickness=0.6)
    run("geometry.assign_representation", model, product=opening, representation=op_rep)
    opening.ObjectPlacement.RelativePlacement.Location.Coordinates = (1500.0, -200.0, 0.0)
    run("feature.add_feature", model, feature=opening, element=wall)
    model.write(str(path))
    return wall.GlobalId


def _volume(model, element) -> float:
    shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), element)
    import numpy as np

    v = np.array(shape.geometry.verts).reshape(-1, 3)
    f = np.array(shape.geometry.faces).reshape(-1, 3)
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    return float(abs(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0)


def test_bake_openings_cuts_the_opening_into_the_body(tmp_path: Path) -> None:
    src, dst = tmp_path / "in.ifc", tmp_path / "out.ifc"
    gid = _wall_with_opening(src)

    counts = ifc_repair.bake_openings(src, dst)

    assert counts == {"hosts": 1, "baked": 1, "failed": 0, "links_removed": 1}
    before, after = ifcopenshell.open(str(src)), ifcopenshell.open(str(dst))
    assert len(after.by_type("IfcRelVoidsElement")) == 0
    wall = after.by_guid(gid)
    assert wall.Name == "Basic Wall:AR_200MM:1"
    items = [i for r in wall.Representation.Representations if r.RepresentationIdentifier == "Body" for i in r.Items]
    assert [i.is_a() for i in items] == ["IfcFacetedBrep"]
    # Same solid as IfcOpenShell builds from the original: 4*3*0.2 - 1*2*0.2 = 2.0 m3.
    assert _volume(before, before.by_guid(gid)) == pytest.approx(2.0, abs=1e-3)
    assert _volume(after, wall) == pytest.approx(2.0, abs=1e-3)


def test_repair_in_subprocess_reports_counts(tmp_path: Path) -> None:
    src, dst = tmp_path / "in.ifc", tmp_path / "out.ifc"
    _wall_with_opening(src)
    assert ifc_repair.repair_in_subprocess(src, dst, timeout=120) == {
        "hosts": 1,
        "baked": 1,
        "failed": 0,
        "links_removed": 1,
    }
    assert dst.is_file()


def test_failed_in_geometry_reads_the_converter_report(tmp_path: Path) -> None:
    report = tmp_path / "result.json"
    report.write_text(json.dumps({"status": "FAILED", "failure_phase": "geometry"}), encoding="utf-8")
    assert ifc_repair.failed_in_geometry(report)
    report.write_text(json.dumps({"status": "FAILED", "failure_phase": "parse"}), encoding="utf-8")
    assert not ifc_repair.failed_in_geometry(report)
    report.write_text(json.dumps({"status": "CONVERTED"}), encoding="utf-8")
    assert not ifc_repair.failed_in_geometry(report)
    assert not ifc_repair.failed_in_geometry(None)
    assert not ifc_repair.failed_in_geometry(tmp_path / "missing.json")


def _run(ok: bool, report: Path | None = None) -> SimpleNamespace:
    return SimpleNamespace(ok=ok, status="CONVERTED" if ok else "FAILED", outputs={"report": report} if report else {})


def test_retry_after_repair_converts_the_repaired_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.bim_hub import ifc_processor
    from app.modules.boq import ddc_runner

    src = tmp_path / "model.ifc"
    _wall_with_opening(src)
    report = tmp_path / "result.json"
    report.write_text(json.dumps({"status": "FAILED", "failure_phase": "geometry"}), encoding="utf-8")
    seen: list[Path] = []

    def fake_run_converter(fmt, exe, input_path, work_dir, **_):  # noqa: ANN001, ANN202
        seen.append(input_path)
        return _run(True)

    monkeypatch.setattr(ddc_runner, "run_converter", fake_run_converter)
    out = ifc_processor._retry_after_repair(_run(False, report), Path("conv"), src, tmp_path / "work")

    assert out.ok
    assert seen == [tmp_path / "work" / "repaired" / "model.ifc"]
    assert len(ifcopenshell.open(str(seen[0])).by_type("IfcRelVoidsElement")) == 0


def test_retry_after_repair_leaves_other_failures_alone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.bim_hub import ifc_processor
    from app.modules.boq import ddc_runner

    report = tmp_path / "result.json"
    report.write_text(json.dumps({"status": "FAILED", "failure_phase": "parse"}), encoding="utf-8")
    monkeypatch.setattr(ddc_runner, "run_converter", lambda *a, **k: pytest.fail("must not reconvert"))
    failed = _run(False, report)
    assert ifc_processor._retry_after_repair(failed, Path("conv"), tmp_path / "m.ifc", tmp_path) is failed
