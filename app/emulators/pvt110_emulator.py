"""Эмулятор ПВТ110 (учебный): плавный дрейф влажности и температуры,
редкая имитация обрыва зонда."""
from __future__ import annotations

import random
from typing import Any

from app.devices.pvt110 import HUMIDITY_RANGE, TEMPERATURE_RANGE
from app.services.device_base import DeviceBase


class PVT110Emulator:
    """Подставляет измерения в модель ПВТ110 через её же действия."""

    def __init__(self, device: DeviceBase) -> None:
        self.device = device
        self._tick = 0
        self._humidity = random.uniform(35.0, 65.0)
        self._temperature = random.uniform(15.0, 30.0)

    def step(self) -> dict[str, Any]:
        """Один «цикл опроса»: дрейф значений, иногда «обрыв» зонда."""
        self._tick += 1
        self._humidity = max(HUMIDITY_RANGE[0], min(
            HUMIDITY_RANGE[1], self._humidity + random.uniform(-1.5, 1.5)))
        self._temperature = max(TEMPERATURE_RANGE[0], min(
            TEMPERATURE_RANGE[1], self._temperature + random.uniform(-0.5, 0.5)))

        params: dict[str, Any] = {
            "humidity": round(self._humidity, 1),
            "temperature": round(self._temperature, 1),
        }
        # каждые 11-й цикл короткий «обрыв» зонда: только флаг, без измерений
        if self._tick % 11 == 0:
            self.device.dispatch("set_measurement", {"sensor_ok": False})
            return {"sensor_ok": False}

        params["sensor_ok"] = True
        self.device.dispatch("set_measurement", params)
        return params
