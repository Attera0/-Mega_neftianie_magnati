"""БКК1: блок контроля качества (учебный прибор, RS-485/Modbus RTU в задании).

Реальной карты регистров БКК1 в доступной документации ОВЕН нет — прибор
работает на внутренней модели состояния приложения (уровень, наличие
продукта, состояние насоса). Это решение зафиксировано на этапе 3 и в ТЗ.
"""
from __future__ import annotations

from typing import Any

from app.config import STATES
from app.services.device_base import (
    DeviceBase,
    DeviceValidationError,
    require_bool,
    require_number,
)

LEVEL_RANGE = (0.0, 100.0)  # %, учебная модель
LOW_LEVEL = 5.0  # ниже этого значения — предупреждение


class BKK1(DeviceBase):
    device_id = "bkk1"
    title = "БКК1"
    kind = "Блок контроля качества"
    doc_url = "https://owen.ru/product/bkk1/documentation"
    register_file = None  # карты регистров нет: внутренняя модель
    actions = ("set_product", "set_pump", "set_level")

    def __init__(self) -> None:
        super().__init__()
        self.product_ok: bool | None = None  # качество продукта в норме
        self.pump_on: bool | None = None
        self.level: float | None = None

    def has_data(self) -> bool:
        return self.product_ok is not None and self.pump_on is not None

    def evaluate(self) -> tuple[str, str]:
        if not self.has_data():
            return STATES["UNKNOWN"], "Нет данных от блока"
        if self.level is not None and self.level <= LOW_LEVEL:
            return STATES["WARN"], "Низкий уровень продукта"
        if self.product_ok is False:
            return STATES["ERROR"], "Качество продукта вне нормы"
        if self.pump_on is False:
            return STATES["UNKNOWN"], "Насос остановлен"
        return STATES["OK"], "Качество в норме, насос работает"

    def values(self) -> dict[str, Any]:
        return {
            "product_ok": self.product_ok,
            "pump_on": self.pump_on,
            "level": self.level,
            "level_unit": "%",
            "note": "БКК1 работает на внутренней модели: реальной карты регистров нет",
        }

    # ---------- действия ----------

    def _act_set_product(self, params: dict[str, Any]) -> None:
        """Отметка «качество продукта в норме / не в норме»."""
        self.product_ok = require_bool(params, "product_ok")

    def _act_set_pump(self, params: dict[str, Any]) -> None:
        """Включение/выключение насоса."""
        self.pump_on = require_bool(params, "pump_on")

    def _act_set_level(self, params: dict[str, Any]) -> None:
        """Текущий уровень продукта (от эмулятора/модели)."""
        self.level = require_number(params, "level", *LEVEL_RANGE)
