"""HTTP-клиент к Flask-сервису ПЧВ: единый контракт JSON, тайм-ауты, offline."""
from __future__ import annotations

from typing import Any

import httpx

from app.config import VFD_BASE_URL, VFD_TIMEOUT


class VFDError(Exception):
    """Flask-сервис вернул ошибку (4xx/5xx) или некорректный JSON."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class VFDOffline(Exception):
    """Flask-сервис недоступен (тайм-аут / соединение разорвано)."""


async def vfd_request(
    method: str,
    path: str,
    json_body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Единая точка обращения к Flask-сервису ПЧВ.

    Возвращает распарсенный JSON. При недоступности сервиса бросает
    VFDOffline, при ошибочном статусе — VFDError.
    """
    url = f"{VFD_BASE_URL}{path}"
    try:
        async with httpx.AsyncClient(timeout=VFD_TIMEOUT) as client:
            resp = await client.request(method, url, json=json_body)
    except (httpx.TimeoutException, httpx.TransportError) as exc:
        raise VFDOffline(f"Сервис ПЧВ недоступен: {exc}") from exc

    if resp.status_code >= 400:
        try:
            detail = resp.json().get("error", resp.text)
        except ValueError:
            detail = resp.text
        raise VFDError(f"Ошибка сервиса ПЧВ: {detail}", status_code=resp.status_code)

    try:
        return resp.json()
    except ValueError as exc:
        raise VFDError("Сервис ПЧВ вернул некорректный JSON") from exc
