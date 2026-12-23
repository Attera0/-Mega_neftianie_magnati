"""МВ110-24/220.32ДН: модуль 32 дискретных входов (Modbus RTU, registry/mv110.json).

У модуля только входы, дискретных выходов у этой модификации нет (см. unset
в карте). Счётчики имитируют регистры 101..132: растут по переднему фронту
входа, переполняются на 65535 как UC16.
"""
from __future__ import annotations

from typing import Any

from app.config import STATES
from app.services.device_base import DeviceBase, DeviceValidationError, require_int

INPUTS_COUNT = 32
COUNTER_MAX = 65535
MASK_MAX = 2**INPUTS_COUNT - 1  # в модели только 32 реальных входа


class MV110(DeviceBase):
    device_id = "mv110"
    title = "МВ110-24/220.32ДН"
    kind = "Модуль дискретных входов"
    doc_url = "https://docs.owen.ru/product/moduli_diskretnogo_vvoda_s_interfejsom_rs_485/documentation"
    register_file = "mv110"
    actions = ("set_inputs", "reset_counter")

    def __init__(self) -> None:
        super().__init__()
        self.mask: int | None = None  # бит i = состояние входа i+1
        self.counters: list[int] = [0] * INPUTS_COUNT

    def has_data(self) -> bool:
        return self.mask is not None

    def evaluate(self) -> tuple[str, str]:
        if self.mask is None:
            return STATES["UNKNOWN"], "Нет данных от модуля"
        closed = self.mask.bit_count()
        if self.mask == 0:
            return STATES["OK"], "Все входы разомкнуты"
        return STATES["INFO"], f"Замкнуто входов: {closed} из {INPUTS_COUNT}"

    def values(self) -> dict[str, Any]:
        bits = [bool((self.mask or 0) >> i & 1) for i in range(INPUTS_COUNT)]
        return {
            "inputs": bits,
            "counters": list(self.counters),
            "note": "Дискретных выходов у МВ110-24/220.32ДН нет (UNSET в карте регистров)",
        }

    # ---------- действия ----------

    def _act_set_inputs(self, params: dict[str, Any]) -> None:
        """Новая маска входов (модель приложения): счётчики растут по переднему фронту."""
        new_mask = require_int(params, "mask", 0, MASK_MAX)
        old_mask = self.mask or 0
        rising = new_mask & ~old_mask
        for i in range(INPUTS_COUNT):
            if rising >> i & 1:
                self.counters[i] = (self.counters[i] + 1) % (COUNTER_MAX + 1)
        self.mask = new_mask

    def _act_reset_counter(self, params: dict[str, Any]) -> None:
        """Сброс счётчика входа (в терминах карты — запись 0 в регистр счётчика)."""
        number = require_int(params, "input", 1, INPUTS_COUNT)
        self.counters[number - 1] = 0
