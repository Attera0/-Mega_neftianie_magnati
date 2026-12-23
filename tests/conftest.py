"""Конфигурация pytest: приложение и общие фикстуры."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Корень проекта в sys.path (pytest запускается из корня, но подстрахуемся).
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.main import app as fastapi_app  # noqa: E402
from app.services import event_log  # noqa: E402


@pytest.fixture()
def client():
    """TestClient FastAPI: с lifespan (запускает и гасит фоновый поллер)."""
    with TestClient(fastapi_app) as c:
        yield c


@pytest.fixture(autouse=True)
def reset_devices():
    """Полный сброс всех приборов вокруг каждого теста (синглтоны в реестре)."""
    from app.devices import all_devices

    for device in all_devices():
        device.__init__()  # заново инициализирует поля модели и журнал
    event_log.clear()
    yield
    event_log.clear()
    for device in all_devices():
        device.__init__()


@pytest.fixture()
def clean_journal():
    """Совместимость: очистка журналов без сброса модели."""
    yield
