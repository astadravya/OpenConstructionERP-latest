"""Second DWG reader: GNU LibreDWG's ``dwg2dxf``, used when the DDC converter fails.

The DDC DWG converter refuses some genuine AutoCAD drawings outright (it
answers ``DWG_DAMAGED`` rather than risk a wrong export), and on a server
without the DDC converter every DWG upload failed. Asking people to re-save
each drawing as DXF does not scale, so when the DDC path fails, or is not
installed, the drawing is handed to ``dwg2dxf``. Its DXF then takes exactly
the path an uploaded DXF takes.

LibreDWG is GPL-3.0 and runs here as a separate program, never linked into the
app. The server image builds it from the pinned upstream release (see
``deploy/docker/Dockerfile.unified``). Where ``dwg2dxf`` is not on the path,
:func:`find_dwg2dxf` answers ``None`` and nothing changes.

Settings (environment):

* ``OE_LIBREDWG_FALLBACK`` - ``0``/``false``/``off`` switches the fallback off.
* ``OE_LIBREDWG_DWG2DXF`` - explicit path to the ``dwg2dxf`` executable.
* ``OE_LIBREDWG_MAX_MEMORY_MB`` - address-space cap for the child process
  (default 2048), so one broken drawing cannot take the small server down.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

_OFF_VALUES = {"0", "false", "no", "off"}
DEFAULT_MAX_MEMORY_MB = 2048


def fallback_enabled() -> bool:
    """Whether the LibreDWG fallback may run at all."""
    return os.getenv("OE_LIBREDWG_FALLBACK", "1").strip().lower() not in _OFF_VALUES


def find_dwg2dxf() -> Path | None:
    """The ``dwg2dxf`` executable to use, or ``None`` when disabled or absent."""
    if not fallback_enabled():
        return None
    explicit = os.getenv("OE_LIBREDWG_DWG2DXF", "").strip()
    if explicit:
        path = Path(explicit)
        return path if path.is_file() and os.access(path, os.X_OK) else None
    found = shutil.which("dwg2dxf")
    return Path(found) if found else None


def _max_memory_bytes() -> int:
    try:
        mb = int(os.getenv("OE_LIBREDWG_MAX_MEMORY_MB") or DEFAULT_MAX_MEMORY_MB)
    except ValueError:
        mb = DEFAULT_MAX_MEMORY_MB
    return max(256, mb) * 1024 * 1024


def _limit_memory() -> None:  # pragma: no cover - runs in the child process
    try:
        import resource

        cap = _max_memory_bytes()
        resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    except Exception:
        pass


@dataclass
class LibreDwgResult:
    """Outcome of one ``dwg2dxf`` run."""

    dxf: Path | None
    returncode: int | None
    timed_out: bool = False
    output: str = ""

    @property
    def ok(self) -> bool:
        return self.dxf is not None


def convert_dwg_to_dxf(src: Path, work_dir: Path, *, timeout: int, exe: Path | None = None) -> LibreDwgResult:
    """Write ``src`` as a DXF in ``work_dir`` with ``dwg2dxf``.

    Holds one of the shared conversion slots, so it never runs beside another
    heavy conversion on the small server. Never raises for a failed
    conversion: the caller reads :attr:`LibreDwgResult.ok`.
    """
    exe = exe or find_dwg2dxf()
    if exe is None:
        return LibreDwgResult(dxf=None, returncode=None, output="dwg2dxf not available")

    from app.modules.boq.ddc_runner import converter_slot

    work_dir.mkdir(parents=True, exist_ok=True)
    out = work_dir / f"{src.stem}.libredwg.dxf"
    out.unlink(missing_ok=True)
    cmd = [str(exe), "-y", "-o", str(out), str(src)]
    preexec = _limit_memory if os.name == "posix" else None
    with converter_slot():
        try:
            proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
                cmd,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
                preexec_fn=preexec,  # noqa: PLW1509 - only sets an rlimit
                check=False,
            )
        except subprocess.TimeoutExpired:
            out.unlink(missing_ok=True)
            return LibreDwgResult(dxf=None, returncode=None, timed_out=True)
        except OSError as exc:
            return LibreDwgResult(dxf=None, returncode=None, output=str(exc))

    output = ((proc.stderr or "") + (proc.stdout or "")).strip()[-2000:]
    if proc.returncode == 0 and out.is_file() and out.stat().st_size > 0:
        return LibreDwgResult(dxf=out, returncode=0, output=output)
    out.unlink(missing_ok=True)
    return LibreDwgResult(dxf=None, returncode=proc.returncode, output=output)
