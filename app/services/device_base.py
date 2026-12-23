"""Базовый класс прибора: журнал последних состояний, действия, проверка значений.

Каждый прибор хранит модель состояния в памяти. Изменения значений проходят
через действия (actions), где проверяются диапазоны, а результат записывается
в журнал последних 10 состояний (требование задания).
"""
from __future__ import annotations

import math
from collections import deque
from datetime import datetime
from typing import Any

from app.config import STATES
from app.services import event_log


class DeviceValidationError(ValueError):
    """Значение параметра некорректно или вне диапазона. В API → 422."""


class UnknownActionError(LookupError):
    """Прибор не поддерживает такое действие. В API → 400."""


def require_number(params: dict[str, Any], key: str, lo: float, hi: float) -> float:
    """Проверяет числовой параметр и возвращает его как float."""
    if key not in params:
        raise DeviceValidationError(f"Не передан параметр «{key}»")
    value = params[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DeviceValidationError(f"«{key}» должен быть числом")
    if not math.isfinite(value):
        raise DeviceValidationError(f"«{key}» должен быть конечным числом")
    if not lo <= value <= hi:
        raise DeviceValidationError(f"«{key}» вне диапазона {lo}…{hi}")
    return float(value)


def require_int(params: dict[str, Any], key: str, lo: int, hi: int) -> int:
    """Проверяет целочисленный параметр и возвращает его как int."""
    if key not in params:
        raise DeviceValidationError(f"Не передан параметр «{key}»")
    value = params[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise DeviceValidationError(f"«{key}» должен быть целым числом")
    if not lo <= value <= hi:
        raise DeviceValidationError(f"«{key}» вне диапазона {lo}…{hi}")
    return value


def require_bool(params: dict[str, Any], key: str) -> bool:
    """Проверяет булев параметр."""
    if key not in params:
        raise DeviceValidationError(f"Не передан параметр «{key}»")
    value = params[key]
    if not isinstance(value, bool):
        raise DeviceValidationError(f"«{key}» должен быть true или false")
    return value


class DeviceBase:
    """Общее поведение прибора: журнал, действия, вычисление состояния.

    Наследники задают device_id, title, doc_url, register_file, actions
    и реализуют has_data, evaluate, values и методы _act_* — по одному
    на каждое действие из actions.
    """

    journal_size: int = 10

    device_id: str = "UNSET"
    title: str = "UNSET"
    kind: str = "UNSET"
    doc_url: str = "UNSET"
    register_file: str | None = None  # имя JSON-карты, None для БКК1
    actions: tuple[str, ...] = ()

    def __init__(self) -> None:
        self.journal: deque[dict[str, Any]] = deque(maxlen=self.journal_size)
        self.updated_at: datetime | None = None

    # ---------- журнал ----------

    def add_event(self, state: str, message: str, values: dict[str, Any] | None = None) -> None:
        """Добавляет запись в журнал прибора и в общий журнал событий."""
        record = {
            "time": datetime.now().isoformat(sep=" ", timespec="milliseconds"),
            "state": state,
            "message": message,
            **({"values": values} if values else {}),
        }
        self.journal.append(record)
        event_log.add_global(self.device_id, self.title, record)

    # ---------- данные и состояние ----------

    def has_data(self) -> bool:
        """True, если прибор уже отдал хотя бы одно значение."""
        raise NotImplementedError

    def evaluate(self) -> tuple[str, str]:
        """Возвращает (state, message) — цветовое состояние и пояснение."""
        raise NotImplementedError

    def values(self) -> dict[str, Any]:
        """Текущие значения прибора для UI и API."""
        raise NotImplementedError

    def refresh(self) -> dict[str, Any]:
        """Пересчитывает состояние; в журнал пишет только при смене состояния или пояснения."""
        state, message = self.evaluate()
        self.updated_at = datetime.now()
        last = self.journal[-1] if self.journal else None
        if last is None or last["state"] != state or last["message"] != message:
            self.add_event(state, message, self.values())
        return {
            "device_id": self.device_id,
            "title": self.title,
            "state": state,
            "message": message,
            "updated_at": self.updated_at.isoformat(sep=" ", timespec="milliseconds"),
            "values": self.values(),
        }

    # ---------- действия ----------

    def dispatch(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        """Выполняет действие прибора и возвращает свежую сводку.

        Логика: `params` доходят до _act_<action>, там валидируются.
        """
        handler = getattr(self, f"_act_{action}", None)
        if handler is None or action not in self.actions:
            raise UnknownActionError(f"Прибор {self.device_id} не поддерживает действие «{action}»")
        handler(params)
        return self.refresh()

    def summary(self) -> dict[str, Any]:
        """Текущее состояние без обновления журнала."""
        state, message = self.evaluate()
        return {
            "device_id": self.device_id,
            "title": self.title,
            "kind": self.kind,
            "doc_url": self.doc_url,
            "has_data": self.has_data(),
            "state": state,
            "message": message,
            "updated_at": self.updated_at.isoformat(sep=" ", timespec="milliseconds") if self.updated_at else None,
            "actions": list(self.actions),
            "values": self.values(),
        }
