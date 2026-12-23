"""Загрузка карт регистров Modbus из JSON (app/devices/registry/*.json)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

REGISTRY_DIR: Path = Path(__file__).resolve().parents[1] / "devices" / "registry"


@lru_cache(maxsize=None)
def load_registry(name: str) -> dict[str, Any]:
    """Читает карту регистров прибора по имени файла без расширения (mv110, pvt110, pchv)."""
    path = REGISTRY_DIR / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def get_register(name: str, register_id: str) -> dict[str, Any]:
    """Возвращает описание регистра по его id. Бросает KeyError, если регистра нет."""
    for reg in load_registry(name)["registers"]:
        if reg["id"] == register_id:
            return reg
    raise KeyError(f"В карте {name} нет регистра «{register_id}»")
