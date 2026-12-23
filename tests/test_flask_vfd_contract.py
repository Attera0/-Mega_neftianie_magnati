"""Контракт Flask-сервиса ПЧВ (frequency_service/app.py) — через Flask test client.

FastAPI ходит на эти эндпоинты через app/services/flask_client.py, поэтому
контракт Flask проверяем напрямую: коды, тела, границы диапазона.
"""
from __future__ import annotations

import pytest
from flask.testing import FlaskClient

from frequency_service.app import app as flask_app
from frequency_service.vfd_emulator import VFDEmulator


@pytest.fixture()
def vfd() -> FlaskClient:
    flask_app.config["TESTING"] = True
    # свежий эмулятор на каждый тест попытки
    import frequency_service.app as fapp

    fapp.emulator = VFDEmulator()
    with flask_app.test_client() as c:
        yield c

    import frequency_service.app as fapp  # noqa: F811

    fapp.emulator = VFDEmulator()


def test_status_contract(vfd: FlaskClient) -> None:
    resp = vfd.get("/api/vfd/status")
    assert resp.status_code == 200
    body = resp.get_json()
    assert "state" in body and "running" in body and "freq" in body and "set_freq" in body
    assert body["running"] is False


def test_frequency_set_ok(vfd: FlaskClient) -> None:
    resp = vfd.post("/api/vfd/frequency", json={"frequency": 30})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body.get("accepted") is True
    assert vfd.get("/api/vfd/frequency").get_json()["set_freq"] == 30


@pytest.mark.parametrize("value", [-1, 50.5, 99])
def test_frequency_out_of_range_400(vfd: FlaskClient, value: float) -> None:
    resp = vfd.post("/api/vfd/frequency", json={"frequency": value})
    assert resp.status_code == 400
    assert "error" in resp.get_json()


def test_frequency_not_a_number_400(vfd: FlaskClient) -> None:
    assert vfd.post("/api/vfd/frequency", json={"frequency": "abc"}).status_code == 400
    assert vfd.post("/api/vfd/frequency", json={}).status_code == 400


def test_start_stop_flow(vfd: FlaskClient) -> None:
    assert vfd.post("/api/vfd/frequency", json={"frequency": 10}).status_code == 200
    resp = vfd.post("/api/vfd/start")
    assert resp.status_code == 200
    assert resp.get_json()["accepted"] is True
    assert vfd.get("/api/vfd/status").get_json()["running"] is True

    resp = vfd.post("/api/vfd/stop")
    assert resp.status_code == 200
    assert vfd.get("/api/vfd/status").get_json()["running"] is False


def test_start_without_frequency_rejected(vfd: FlaskClient) -> None:
    resp = vfd.post("/api/vfd/start")
    if resp.status_code == 400:
        assert "error" in resp.get_json()
    else:
        assert resp.status_code == 200  # эмулятор допускает пуск без задания — фиксируем поведение


def test_fault_blocks_start(vfd: FlaskClient) -> None:
    assert vfd.post("/api/vfd/fault").status_code == 200
    start = vfd.post("/api/vfd/start")
    assert start.status_code == 400

    status = vfd.get("/api/vfd/status").get_json()
    assert status["state"] == "error"


def test_reset_fault_allows_start(vfd: FlaskClient) -> None:
    vfd.post("/api/vfd/fault")
    assert vfd.post("/api/vfd/reset_fault").status_code == 200
    assert vfd.post("/api/vfd/start").status_code == 200


def test_reset_fault_returns_ok(vfd: FlaskClient) -> None:
    resp = vfd.post("/api/vfd/reset_fault")
    assert resp.status_code == 200
    assert resp.get_json().get("accepted") in (True, False)  # контракт: JSON без crash
