"""``OE_DWG_MAX_UPLOAD_MB`` refuses a drawing too large for the server before it is read.

A 136 MB site plan exhausted a 4 GB server and froze it. With the cap set,
the upload answers 413 with a next step instead. Unset means no cap.
"""

from __future__ import annotations

import io
import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from starlette.datastructures import UploadFile

from app.modules.dwg_takeoff import service as service_mod
from app.modules.dwg_takeoff.service import DwgTakeoffService


def test_no_cap_by_default(monkeypatch) -> None:
    monkeypatch.delenv("OE_DWG_MAX_UPLOAD_MB", raising=False)
    assert service_mod._max_drawing_bytes() is None
    service_mod._reject_oversized_drawing(10**12)


@pytest.mark.parametrize("raw", ["0", "", "abc"])
def test_zero_empty_or_garbage_means_no_cap(monkeypatch, raw) -> None:
    monkeypatch.setenv("OE_DWG_MAX_UPLOAD_MB", raw)
    assert service_mod._max_drawing_bytes() is None


def test_oversized_drawing_gets_413_with_next_step(monkeypatch) -> None:
    monkeypatch.setenv("OE_DWG_MAX_UPLOAD_MB", "60")
    service_mod._reject_oversized_drawing(60 * 1024 * 1024)
    with pytest.raises(HTTPException) as err:
        service_mod._reject_oversized_drawing(136 * 1024 * 1024)
    assert err.value.status_code == 413
    assert "136 MB" in err.value.detail and "60 MB" in err.value.detail
    assert "Documents" in err.value.detail


@pytest.mark.asyncio
async def test_upload_is_refused_before_any_row_is_written(monkeypatch) -> None:
    monkeypatch.setenv("OE_DWG_MAX_UPLOAD_MB", "1")
    svc = DwgTakeoffService(AsyncMock())
    svc.drawing_repo = AsyncMock()  # type: ignore[assignment]
    body = b"AC1032" + b"\x00" * (2 * 1024 * 1024)
    upload = UploadFile(io.BytesIO(body), filename="site-plan.dwg", size=len(body))

    with pytest.raises(HTTPException) as err:
        await svc.upload_drawing(uuid.uuid4(), upload, "user")

    assert err.value.status_code == 413
    svc.drawing_repo.create.assert_not_called()
