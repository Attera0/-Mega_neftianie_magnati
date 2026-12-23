"""ПВТ110-RS: датчик влажности и температуры (Modbus RTU, карта registry/pvt110.json).

Пределы измерения в приборе доступны только для чтения, записываемых
уставок нет (см. unset в карте регистров), поэтому уставки тревоги
по влажности хранит приложение — это явно отражено в values().
"""
from __future__ import annotations

from typing import Any

from app.config import STATES
from app.services.device_base import (
    DeviceBase,
    DeviceValidationError,
    require_number,
)

HUMIDITY_RANGE = (0.0, 100.0)  # регистр 2200, %ОВ
TEMPERATURE_RANGE = (-40.0, 80.0)  # регистр 2250, °C


class PVT110(DeviceBase):
    device_id = "pvt110"
    title = "ПВТ110-RS"
    kind = "Датчик влажности и температуры"
    doc_url = "https://docs.owen.ru/product/pvt110/doc/rukovodstvo-po-ekspluatacii-pvt110-_1"
    register_file = "pvt110"
    actions = ("set_limits", "set_measurement", "reboot")

    def __init__(self) -> None:
        super().__init__()
        self.humidity: float | None = None
        self.temperature: float | None = None
        self.temp_over_limit: bool = False  # бит 1 регистра 1300
        self.sensor_ok: bool | None = None  # бит 0 регистра 1300 (False = нет связи)
        self.humidity_low: float | None = None  # уставка приложения, не прибора
        self.humidity_high: float | None = None

    def has_data(self) -> bool:
        return self.sensor_ok is not None

    def evaluate(self) -> tuple[str, str]:
        if not self.has_data():
            return STATES["UNKNOWN"], "Нет данных от датчика"
        if self.sensor_ok is False:
            return STATES["ERROR"], "Нет связи с зондом"
        if self.temp_over_limit:
            return STATES["ERROR"], "Температура выше верхнего предела (+80 °C)"
        if self.humidity is not None and self.humidity_low is not None and self.humidity_high is not None:
            if not self.humidity_low <= self.humidity <= self.humidity_high:
                return STATES["WARN"], "Влажность вне заданных пределов"
        return STATES["OK"], "В норме"

    def values(self) -> dict[str, Any]:
        return {
            "humidity": self.humidity,
            "humidity_unit": "%ОВ",
            "temperature": self.temperature,
            "temperature_unit": "°C",
            "sensor_ok": self.sensor_ok,
            "temp_over_limit": self.temp_over_limit,
            "limits": {"low": self.humidity_low, "high": self.humidity_high},
            "limits_note": "Уставки хранит приложение: в приборе пределы только для чтения",
            "sensor_type": "UNSET: регистра типа сенсора в карте ПВТ110-RS нет",
        }

    # ---------- действия ----------

    def _act_set_limits(self, params: dict[str, Any]) -> None:
        """Уставки тревоги по влажности (модель приложения)."""
        low = require_number(params, "low", *HUMIDITY_RANGE)
        high = require_number(params, "high", *HUMIDITY_RANGE)
        if low >= high:
            raise DeviceValidationError("Нижний предел должен быть меньше верхнего")
        self.humidity_low = low
        self.humidity_high = high

    def _act_set_measurement(self, params: dict[str, Any]) -> None:
        """Имитация значений регистров 2200/2250/1300 (от эмулятора или опроса).

        Сначала все параметры проверяются, и только потом меняется состояние,
        чтобы при ошибке прибор не оказался в полузаписанном виде.
        """
        new: dict[str, Any] = {}
        if "sensor_ok" in params:
            if not isinstance(params["sensor_ok"], bool):
                raise DeviceValidationError("«sensor_ok» должен быть true или false")
            new["sensor_ok"] = params["sensor_ok"]
        if "temp_over_limit" in params:
            if not isinstance(params["temp_over_limit"], bool):
                raise DeviceValidationError("«temp_over_limit» должен быть true или false")
            new["temp_over_limit"] = params["temp_over_limit"]
        if "humidity" in params:
            new["humidity"] = require_number(params, "humidity", *HUMIDITY_RANGE)
        if "temperature" in params:
            new["temperature"] = require_number(params, "temperature", -100.0, 100.0)

        sensor_ok = new.get("sensor_ok", self.sensor_ok)
        if sensor_ok is False and "humidity" in new:
            raise DeviceValidationError("При отсутствии связи с зондом влажность не передаётся")

        self.sensor_ok = sensor_ok
        if "temperature" in new:
            self.temperature = new["temperature"]
            self.temp_over_limit = self.temperature > TEMPERATURE_RANGE[1]
        if "temp_over_limit" in new:
            self.temp_over_limit = new["temp_over_limit"]
        if "humidity" in new:
            self.humidity = new["humidity"]

    def _act_reboot(self, params: dict[str, Any]) -> None:
        """Регистр 1400, bit0: программная перезагрузка. В модели — сброс измерений.

        Уставки приложения при этом сохраняются: в приборе их нет, и их не стирает перезагрузка.
        """
        self.humidity = None
        self.temperature = None
        self.sensor_ok = None
        self.temp_over_limit = False
