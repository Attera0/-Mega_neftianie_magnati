"""API общего журнала событий: выдача для страницы /events."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services import event_log

router = APIRouter(prefix="/api/events", tags=["events"])


class ClearResponse(BaseModel):
    cleared: bool


@router.get("")
async def list_events(device: str | None = None, limit: int = 0) -> dict[str, Any]:
    """События общего журнала, свежие сверху.

    Параметры: device — фильтр по id прибора, limit — не отдаёт больше N (0 = без лимита).
    """
    if limit < 0:
        raise HTTPException(status_code=422, detail="limit не может быть отрицательным")
    events = event_log.all_events(device)
    return {"events": events[:limit] if limit else events}


@router.post("/clear")
async def clear_events() -> ClearResponse:
    """Очистка журнала (кнопка «Очистить» на странице /events)."""
    event_log.clear()
    return ClearResponse(cleared=True)
