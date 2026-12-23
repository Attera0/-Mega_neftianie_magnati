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
from app.config import DEMO_MODE
from app.devices import get_device
from app.emulators.bkk1_emulator import BKK1Emulator
from app.emulators.mv110_emulator import MV110Emulator
from app.emulators.pvt110_emulator import PVT110Emulator

log = logging.getLogger("hmi.poller")

POLL_INTERVAL: float = 1.0  # сек, интервал опроса

# Правило запуска эмуляторов: раз в DEMO_EVERY циклов генерируем «реальные» данные.
DEMO_EVERY: int = 5  # цикл 1 с → шаг демо раз в 5 с: не спамить журнал
_demo_counter: int = 0

# Синглтоны эмуляторов создаются лениво (устройства — тоже синглтоны реестра).
_emulators: dict[str, object] = {}


def _run_demo_step() -> None:
    """Один шаг эмуляторов трёх приборов (ПЧВ живёт в своём Flask-сервисе)."""
    try:
        if "bkk1" not in _emulators:
            _emulators["bkk1"] = BKK1Emulator(get_device("bkk1"))
            _emulators["pvt110"] = PVT110Emulator(get_device("pvt110"))
            _emulators["mv110"] = MV110Emulator(get_device("mv110"))
        _emulators["bkk1"].step()
        _emulators["pvt110"].step()
        _emulators["mv110"].step()
    except Exception:  # noqa: BLE001 — демо не должно рушить поллер
        log.exception("Шаг эмуляторов завершился ошибкой")


async def poll_once() -> dict[str, Any]:
    """Один цикл опроса всех приборов; ошибки отдельных приборов не валят цикл."""
    global _demo_counter
    _demo_counter += 1
    if DEMO_MODE and _demo_counter % DEMO_EVERY == 0:
        _run_demo_step()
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
