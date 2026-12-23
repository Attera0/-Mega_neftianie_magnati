"""ПЧВ1-1К5-А: преобразователь частоты (данные идут через Flask-сервис).

FastAPI не держит модель ПЧВ сам: состояние и команды идут через
app/services/flask_client.py на Flask (порт 5001). При недоступности
Flask прибор переходит в состояние unknown/error с пояснением.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.config import STATES
from app.services.device_base import (
    DeviceBase,
    UnknownActionError,
    require_number,
)
from app.services.flask_client import VFDError, VFDOffline, vfd_request

FREQUENCY_RANGE = (0.0, 50.0)  # Гц, учебный диапазон задания частоты


class PCHV(DeviceBase):
    device_id = "pchv"
    title = "ПЧВ1-1К5-А"
    kind = "Преобразователь частоты"
    doc_url = (
        "https://docs.owen.ru/product/pcv1-m01-preobrazovateli-castoty/"
        "doc/rukovodstvo-po-ekspluatacii-pcv1"
    )
    register_file = "pchv"
    actions = ("set_frequency", "start", "stop")

    def __init__(self) -> None:
        super().__init__()
        self._last: dict[str, Any] = {
            "state": STATES["UNKNOWN"],
            "message": "Нет данных: сервис ПЧВ не опрашивался",
            "raw": {},
        }

    # ---------- синхронизация с Flask ----------

    async def sync(self) -> dict[str, Any]:
        """Забирает статус у Flask, кэширует и пишет смену состояния в журнал."""
        try:
            data = await vfd_request("GET", "/api/vfd/status")
        except VFDOffline:
            self._last = {
                "state": STATES["UNKNOWN"],
                "message": "Сервис ПЧВ недоступен",
                "raw": {},
            }
        except VFDError as exc:
            self._last = {
                "state": STATES["ERROR"],
                "message": f"Сервис ПЧВ ответил ошибкой: {exc.status_code}",
                "raw": {},
            }
        else:
            freq = data.get("freq")
            self._last = {
                "state": data.get("state", STATES["UNKNOWN"]),
                "message": f"Частота: {freq} Гц" if freq is not None else "Частота не задана",
                "raw": data,
            }
        self.updated_at = datetime.now()
        state, message = self._last["state"], self._last["message"]
        last = self.journal[-1] if self.journal else None
        if last is None or last["state"] != state or last["message"] != message:
            self.add_event(state, message, self.values())
        return self.summary()

    # ---------- контракт базового класса ----------

    def has_data(self) -> bool:
        return bool(self._last["raw"])

    def evaluate(self) -> tuple[str, str]:
        return self._last["state"], self._last["message"]

    def values(self) -> dict[str, Any]:
        raw = self._last["raw"]
        return {
            "freq": raw.get("freq"),
            "freq_unit": "Гц",
            "ai1": raw.get("ai1"),
            "ttl": raw.get("ttl"),
            "flask_state": raw.get("state"),
            "note": "Текущая выходная частота, AI1/AI2, ток и мощность в карте ПЧВ1 отсутствуют (UNSET)",
        }

    # ---------- действия: переадресация Flask ----------

    async def dispatch_async(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        """Асинхронные действия ПЧВ: команда уходит в Flask, затем sync() обновляет журнал."""
        if action not in self.actions:
            raise UnknownActionError(f"Прибор {self.device_id} не поддерживает действие «{action}»")
        if action == "set_frequency":
            frequency = require_number(params, "frequency", *FREQUENCY_RANGE)
            await vfd_request("POST", "/api/vfd/frequency", {"frequency": frequency})
        elif action == "start":
            await vfd_request("POST", "/api/vfd/start")
        else:  # stop
            await vfd_request("POST", "/api/vfd/stop")
        return await self.sync()
