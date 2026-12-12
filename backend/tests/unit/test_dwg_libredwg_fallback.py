"""LibreDWG ``dwg2dxf`` reads a DWG the DDC converter refused or could not run on.

The DDC converter rejects some genuine AutoCAD drawings as ``DWG_DAMAGED``.
When it fails, or is not installed, the drawing goes to LibreDWG and its DXF
takes the ordinary DXF path. When LibreDWG is absent or fails too, the
drawing fails exactly as it did before.
"""

from __future__ import annotations

import json
import os
import stat
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.modules.boq.ddc_runner import ConverterRun
from app.modules.dwg_takeoff import libredwg_fallback as lf
from app.modules.dwg_takeoff.libredwg_fallback import LibreDwgResult
from app.modules.dwg_takeoff.service import DwgTakeoffService


class _FakeDrawingRepo:
    def __init__(self) -> None:
        self.row = SimpleNamespace(metadata_={}, status="uploaded", error_message=None)

    async def get_by_id(self, _drawing_id: uuid.UUID) -> Any:
        return self.row

    async def update_fields(self, _drawing_id: uuid.UUID, **fields: Any) -> None:
        for key, value in fields.items():
            setattr(self.row, key, value)


def _service(processed: list[str]) -> tuple[DwgTakeoffService, _FakeDrawingRepo]:
    svc = DwgTakeoffService(AsyncMock())
    repo = _FakeDrawingRepo()
    svc.drawing_repo = repo  # type: ignore[assignment]
    svc._drawing_exists = AsyncMock(return_value=True)  # type: ignore[method-assign]

    async def process(_drawing_id: uuid.UUID, dxf_path: str) -> None:
        processed.append(Path(dxf_path).read_text())
        repo.row.status = "ready"

    svc._process_drawing = process  # type: ignore[method-assign]
    return svc, repo


def _dwg(tmp_path: Path) -> Path:
    path = tmp_path / "admin-building.dwg"
    path.write_bytes(b"AC1032" + b"\x00" * 200)
    return path


def _ddc_refuses(fmt: str, _converter: Path, _src: Path, _work: Path, timeout: int) -> ConverterRun:
    report = json.dumps({"status": "FAILED", "error": {"code": "DWG_DAMAGED", "message_en": "damaged"}})
    return ConverterRun(fmt=fmt, command=["dwg2excel"], returncode=3, stdout=report, status="FAILED")


def _libredwg_writes_dxf(src: Path, work_dir: Path, *, timeout: int, exe: Path | None = None) -> LibreDwgResult:
    work_dir.mkdir(parents=True, exist_ok=True)
    out = work_dir / "out.dxf"
    out.write_text("0\nEOF\n")
    return LibreDwgResult(dxf=out, returncode=0)


def _libredwg_fails(src: Path, work_dir: Path, *, timeout: int, exe: Path | None = None) -> LibreDwgResult:
    return LibreDwgResult(dxf=None, returncode=1, output="ERROR 0x...")


@pytest.fixture
def ddc_refuses(monkeypatch) -> None:
    monkeypatch.setattr("app.modules.boq.cad_import.find_converter", lambda _fmt: Path("dwg2excel.exe"))
    monkeypatch.setattr("app.modules.boq.ddc_runner.run_converter", _ddc_refuses)


@pytest.mark.asyncio
async def test_drawing_the_ddc_converter_refuses_goes_through_libredwg(tmp_path, monkeypatch, ddc_refuses) -> None:
    monkeypatch.setattr(lf, "find_dwg2dxf", lambda: Path("/usr/local/bin/dwg2dxf"))
    monkeypatch.setattr(lf, "convert_dwg_to_dxf", _libredwg_writes_dxf)
    processed: list[str] = []
    svc, repo = _service(processed)

    await svc._handle_dwg(uuid.uuid4(), str(_dwg(tmp_path)))

    assert processed == ["0\nEOF\n"]
    assert repo.row.status == "ready"
    assert "error_code" not in repo.row.metadata_
    assert "converter_error" not in repo.row.metadata_


@pytest.mark.asyncio
async def test_without_ddc_converter_libredwg_reads_the_drawing(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("app.modules.boq.cad_import.find_converter", lambda _fmt: None)
    monkeypatch.setattr(lf, "find_dwg2dxf", lambda: Path("/usr/local/bin/dwg2dxf"))
    monkeypatch.setattr(lf, "convert_dwg_to_dxf", _libredwg_writes_dxf)
    processed: list[str] = []
    svc, repo = _service(processed)

    await svc._handle_dwg(uuid.uuid4(), str(_dwg(tmp_path)))

    assert processed and repo.row.status == "ready"


@pytest.mark.asyncio
async def test_when_libredwg_fails_too_the_ddc_failure_stands(tmp_path, monkeypatch, ddc_refuses) -> None:
    monkeypatch.setattr(lf, "find_dwg2dxf", lambda: Path("/usr/local/bin/dwg2dxf"))
    monkeypatch.setattr(lf, "convert_dwg_to_dxf", _libredwg_fails)
    processed: list[str] = []
    svc, repo = _service(processed)

    await svc._handle_dwg(uuid.uuid4(), str(_dwg(tmp_path)))

    assert processed == []
    assert repo.row.status == "error"
    assert repo.row.metadata_["error_code"] == "convert_failed"
    assert repo.row.metadata_["converter_error"]["code"] == "DWG_DAMAGED"


@pytest.mark.asyncio
async def test_without_libredwg_nothing_changes(tmp_path, monkeypatch, ddc_refuses) -> None:
    monkeypatch.setattr(lf, "find_dwg2dxf", lambda: None)
    processed: list[str] = []
    svc, repo = _service(processed)

    await svc._handle_dwg(uuid.uuid4(), str(_dwg(tmp_path)))

    assert processed == []
    assert repo.row.metadata_["error_code"] == "convert_failed"


def test_switched_off_by_environment(monkeypatch) -> None:
    monkeypatch.setenv("OE_LIBREDWG_FALLBACK", "off")
    assert lf.find_dwg2dxf() is None


def _fake_dwg2dxf(tmp_path: Path, body: str) -> Path:
    script = tmp_path / "dwg2dxf"
    script.write_text(f"#!{sys.executable}\nimport sys\nargs = sys.argv[1:]\n{body}\n")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return script


@pytest.mark.skipif(os.name != "posix", reason="runs a script as the converter")
def test_convert_runs_dwg2dxf_and_returns_the_dxf(tmp_path, monkeypatch) -> None:
    exe = _fake_dwg2dxf(tmp_path, "out = args[args.index('-o') + 1]\nopen(out, 'w').write('0\\nEOF\\n')")
    monkeypatch.setenv("OE_LIBREDWG_DWG2DXF", str(exe))
    assert lf.find_dwg2dxf() == exe

    result = lf.convert_dwg_to_dxf(_dwg(tmp_path), tmp_path / "work", timeout=30)

    assert result.ok and result.dxf is not None
    assert result.dxf.read_text() == "0\nEOF\n"


@pytest.mark.skipif(os.name != "posix", reason="runs a script as the converter")
def test_convert_reports_failure_and_leaves_no_partial_file(tmp_path) -> None:
    exe = _fake_dwg2dxf(
        tmp_path,
        "out = args[args.index('-o') + 1]\nopen(out, 'w').write('partial')\nsys.stderr.write('ERROR')\nsys.exit(1)",
    )

    result = lf.convert_dwg_to_dxf(_dwg(tmp_path), tmp_path / "work", timeout=30, exe=exe)

    assert not result.ok and result.returncode == 1
    assert "ERROR" in result.output
    assert not list((tmp_path / "work").glob("*.dxf"))
