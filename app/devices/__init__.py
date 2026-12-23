"""Единый реестр приборов HMI: один экземпляр каждого прибора на процесс."""
from __future__ import annotations

from typing import Any

from app.devices.bkk1 import BKK1
from app.devices.mv110 import MV110
from app.devices.pchv import PCHV
from app.devices.pvt110 import PVT110
from app.services.device_base import DeviceBase

_DEVICES: dict[str, DeviceBase] = {
    BKK1.device_id: BKK1(),
    PVT110.device_id: PVT110(),
    PCHV.device_id: PCHV(),
    MV110.device_id: MV110(),
}

ORDER: tuple[str, ...] = ("bkk1", "pvt110", "pchv", "mv110")


def get_device(device_id: str) -> DeviceBase:
    """Возвращает экземпляр прибора. Бросает KeyError для неизвестного id."""
    return _DEVICES[device_id]


def all_devices() -> list[DeviceBase]:
    """Приборы в порядке главного меню."""
    return [_DEVICES[device_id] for device_id in ORDER]


def status_summary() -> list[dict[str, Any]]:
    """Сводка по всем приборам для главной страницы и /api/devices/status."""
    return [device.summary() for device in all_devices()]
