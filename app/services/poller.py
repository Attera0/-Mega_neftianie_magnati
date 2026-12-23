"""Фоновый опрос приборов: раз в POLL_INTERVAL секунд обновляет состояние.

Поллер нужен, чтобы журнал и время обновления шли даже без запросов из UI,
а страница ПЧВ получала данные Flask-сервиса по расписанию. Задачу запускает
lifespan в app/main.py.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.devices import all_devices
from app.devices.pchv import PCHV

log = logging.getLogger("hmi.poller")

POLL_INTERVAL: float = 1.0  # сек, интервал опроса


async def poll_once() -> dict[str, Any]:
    """Один цикл опроса всех приборов; ошибки отдельных приборов не валят цикл."""
    results = {}
    for device in all_devices():
        try:
            if isinstance(device, PCHV):
                results[device.device_id] = await device.sync()
            else:
                results[device.device_id] = device.refresh()
        except Exception:  # noqa: BLE001 — журнал переживёт любую ошибку прибора
            log.exception("Опрос %s завершился ошибкой", device.device_id)
    return results


async def poll_loop(stop: asyncio.Event) -> None:
    """Бесконечный цикл опроса до сброса stop."""
    while not stop.is_set():
        await poll_once()
        try:
            await asyncio.wait_for(stop.wait(), timeout=POLL_INTERVAL)
        except asyncio.TimeoutError:
            pass
