"""Единый API-роутер приборов: GET статусы и POST действия с валидацией.

Ошибки:
- 404 — неизвестный прибор;
- 400 — неизвестное действие;
- 422 — некорректное значение (DeviceValidationError);
- 503 — Flask-сервис ПЧВ недоступен.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.devices import all_devices, get_device
from app.devices.pchv import PCHV
from app.routers.api.schemas import ActionRequest
from app.services.device_base import DeviceValidationError, UnknownActionError
from app.services.flask_client import VFDError, VFDOffline

router = APIRouter(prefix="/api/devices", tags=["devices"])


@router.get("/status")
async def devices_status() -> dict[str, Any]:
    """Сводка по всем приборам: состояние, сообщение, значения, время обновления."""
    devices = []
    for device in all_devices():
        if isinstance(device, PCHV):
            devices.append(await device.sync())  # ПЧВ: опрос Flask
        else:
            devices.append(device.refresh())  # остальные: пересчёт локальной модели
    return {"devices": devices}


@router.get("/{device_id}")
async def device_status(device_id: str) -> dict[str, Any]:
    """Статус одного прибора."""
    try:
        device = get_device(device_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Неизвестный прибор «{device_id}»")
    return device.summary()


@router.get("/{device_id}/journal")
async def device_journal(device_id: str) -> dict[str, Any]:
    """Журнал последних 10 состояний прибора (требование задания)."""
    try:
        device = get_device(device_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Неизвестный прибор «{device_id}»")
    if isinstance(device, PCHV):
        await device.sync()  # свежая запись состояния до ответа
    return {"device_id": device_id, "journal": list(device.journal)}


@router.post("/{device_id}/actions/{action}")
async def device_action(device_id: str, action: str, body: ActionRequest) -> dict[str, Any]:
    """Выполняет действие над прибором: контроль значений, запись в журнал."""
    try:
        device = get_device(device_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Неизвестный прибор «{device_id}»")

    params = body.params or {}
    try:
        # ПЧВ — единственный прибор с асинхронными действиями (идут на Flask).
        if isinstance(device, PCHV):
            return await device.dispatch_async(action, params)
        return device.dispatch(action, params)
    except DeviceValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except UnknownActionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except VFDOffline:
        raise HTTPException(status_code=503, detail="Сервис ПЧВ недоступен")
    except VFDError as exc:
        raise HTTPException(status_code=502, detail=f"Сервис ПЧВ ответил ошибкой: {exc.status_code}")
