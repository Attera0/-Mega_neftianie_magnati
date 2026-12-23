"""Эмулятор МВ110-24/220.32ДН (учебный): случайные переключения входов.

Счётчики растут по переднему фронту автоматически (логика в модели).
"""
from __future__ import annotations

import random

from app.devices.mv110 import INPUTS_COUNT, MASK_MAX
from app.services.device_base import DeviceBase


class MV110Emulator:
    """Иногда переключает один-два входа, создавая фронты и счёт."""

    def __init__(self, device: DeviceBase) -> None:
        self.device = device
        self._mask = 0

    def step(self) -> dict[str, int]:
        """Один «цикл опроса»: инвертирует 0–2 случайных входа."""
        if random.random() < 0.6:
            flips = random.sample(range(INPUTS_COUNT), random.choice((1, 2)))
            for i in flips:
                self._mask ^= 1 << i
        self._mask &= MASK_MAX
        self.device.dispatch("set_inputs", {"mask": self._mask})
        return {"mask": self._mask}
