"""Общий журнал событий HMI: все записи всех приборов в одном месте.

Каждое изменение состояния любого прибора попадает сюда ( DeviceBase.add_event
вызывает add_global ). Журнал живёт в памяти: после перезапуска он пуст — это
соответствует учебному заданию, БД не требуется.
"""
from __future__ import annotations

from collections import deque
from typing import Any

GLOBAL_SIZE: int = 200  # хватит с запасом для демонстрации на защите

_events: deque[dict[str, Any]] = deque(maxlen=GLOBAL_SIZE)


def add_global(device_id: str, title: str, event: dict[str, Any]) -> None:
    """Копирует запись журнала прибора в общий журнал.

    event — запись из DeviceBase.add_event: time, state, message, values?.
    """
    record = {
        "device_id": device_id,
        "device": title,
        **event,
    }
    # Свежие события должны оказаться в начале списка при выдаче,
    # поэтому храним в прямом порядке, а сортируем/разворачиваем при отдаче.
    _events.append(record)


def all_events(device_id: str | None = None) -> list[dict[str, Any]]:
    """Все события, свежие сверху; опционально по одному прибору."""
    events = list(_events)
    if device_id:
        events = [e for e in events if e["device_id"] == device_id]
    # время в ISO-формате «YYYY-MM-DD HH:MM:SS.mmm» — сортируется лексикографически
    events.sort(key=lambda e: e["time"], reverse=True)
    return events


def clear() -> None:
    """Очистка журнала (кнопка на странице /events)."""
    _events.clear()
