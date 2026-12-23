"""Базовые схемы запросов общего API."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ActionRequest(BaseModel):
    """Тело POST-запроса действия: произвольные параметры, валидацию делает прибор.

    Так один контракт покрывает и «маска входов», и «частота», и «уставки»,
    а прибор возвращает понятную ошибку 422 с именем параметра.
    """

    params: dict[str, Any] | None = Field(
        default=None,
        description="Параметры действия, например {\"frequency\": 30} или {\"mask\": 5}",
    )
