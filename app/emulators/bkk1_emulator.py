"""Эмулятор БКК1 (учебный): дрейф уровня, случайные отметки качества продукта."""
from __future__ import annotations

import random
from typing import Any

from app.devices.bkk1 import LOW_LEVEL
from app.services.device_base import DeviceBase


class BKK1Emulator:
    """Генерирует события для БКК1: уровень продукта, качество, насос."""

    def __init__(self, device: DeviceBase) -> None:
        self.device = device
        self._tick = 0

    def step(self) -> dict[str, Any]:
        """Один «цикл опроса»: возвращает применённые параметры."""
        self._tick += 1
        params: dict[str, Any] = {}
        level = getattr(self.device, "level", None)
        if level is None:
            level = random.uniform(20.0, 90.0)
        else:
            level = max(0.0, min(100.0, level + random.uniform(-2.0, 2.0)))
        params["level"] = round(level, 1)

        # качество продукта: в основном норма, иногда — нарушение
        if self._tick % 7 == 0:
            params["product_ok"] = False
        elif self._tick % 7 == 1:
            params["product_ok"] = True

        # насос: останавливается при низком уровне, иначе работает
        params["pump_on"] = level > LOW_LEVEL
        self.device.dispatch("set_product", {"product_ok": params.get("product_ok", True)})
        self.device.dispatch("set_pump", {"pump_on": params["pump_on"]})
        self.device.dispatch("set_level", {"level": params["level"]})
        return params
