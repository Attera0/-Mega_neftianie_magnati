"""Тесты API приборов: статусы, действия, валидация, журналы."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.devices import get_device


def test_status_returns_all_four_devices(client: TestClient) -> None:
    resp = client.get("/api/devices/status")
    assert resp.status_code == 200
    devices = resp.json()["devices"]
    ids = [d["device_id"] for d in devices]
    assert ids == ["bkk1", "pvt110", "pchv", "mv110"]
    for d in devices:
        assert {"device_id", "title", "state", "message", "values"} <= set(d)


def test_single_device_summary(client: TestClient) -> None:
    resp = client.get("/api/devices/bkk1")
    assert resp.status_code == 200
    body = resp.json()
    assert body["device_id"] == "bkk1"
    assert body["doc_url"].startswith("https://")
    assert body["actions"] == ["set_product", "set_pump", "set_level"]


def test_unknown_device_404(client: TestClient) -> None:
    assert client.get("/api/devices/nope").status_code == 404
    assert client.get("/api/devices/nope/journal").status_code == 404


def test_unknown_action_400(client: TestClient) -> None:
    resp = client.post("/api/devices/bkk1/actions/do_nothing", json={})
    assert resp.status_code == 400
    assert "не поддерживает" in resp.json()["detail"]


def test_set_product_ok_and_warning_flow(client: TestClient) -> None:
    # Нет данных -> unknown
    assert client.get("/api/devices/bkk1").json()["state"] == "unknown"

    # Качество в норме + насос работает -> normal
    assert client.post("/api/devices/bkk1/actions/set_product", json={"params": {"product_ok": True}}).status_code == 200
    resp = client.post("/api/devices/bkk1/actions/set_pump", json={"params": {"pump_on": True}})
    assert resp.status_code == 200
    assert resp.json()["state"] == "normal"
    assert resp.json()["message"] == "Качество в норме, насос работает"


def test_set_product_validation_422(client: TestClient) -> None:
    resp = client.post("/api/devices/bkk1/actions/set_product", json={"params": {"product_ok": "да"}})
    assert resp.status_code == 422
    assert "product_ok" in resp.json()["detail"]


def test_missing_param_422(client: TestClient) -> None:
    resp = client.post("/api/devices/bkk1/actions/set_product", json={"params": {}})
    assert resp.status_code == 422


def test_level_out_of_range_422(client: TestClient) -> None:
    resp = client.post("/api/devices/bkk1/actions/set_level", json={"params": {"level": 150}})
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert "0" in detail and "100" in detail


def test_low_level_warning(client: TestClient) -> None:
    client.post("/api/devices/bkk1/actions/set_product", json={"params": {"product_ok": True}})
    client.post("/api/devices/bkk1/actions/set_pump", json={"params": {"pump_on": True}})
    resp = client.post("/api/devices/bkk1/actions/set_level", json={"params": {"level": 3}})
    assert resp.json()["state"] == "warning"
    assert "Низкий уровень" in resp.json()["message"]


# ---------- журнал прибора ----------


def test_journal_records_state_changes(client: TestClient) -> None:
    device = get_device("bkk1")
    device.journal.clear()

    client.post("/api/devices/bkk1/actions/set_product", json={"params": {"product_ok": True}})
    client.post("/api/devices/bkk1/actions/set_pump", json={"params": {"pump_on": True}})
    client.post("/api/devices/bkk1/actions/set_pump", json={"params": {"pump_on": True}})  # без смены

    resp = client.get("/api/devices/bkk1/journal")
    assert resp.status_code == 200
    journal = resp.json()["journal"]
    states = [e["state"] for e in journal]
    # запись добавляется только при смене состояния/сообщения
    assert states.count("normal") == 1
    assert journal[-1]["state"] == "normal"


def test_journal_max_10(client: TestClient) -> None:
    device = get_device("bkk1")
    device.journal.clear()

    # 12 чередующихся состояний -> должно остаться максимум 10
    for i in range(12):
        client.post(
            "/api/devices/bkk1/actions/set_product",
            json={"params": {"product_ok": i % 2 == 0}},
        )
        client.post("/api/devices/bkk1/actions/set_pump", json={"params": {"pump_on": True}})

    assert len(get_device("bkk1").journal) == 10


# ---------- ПВТ110 ----------


def test_pvt110_set_limits_ok(client: TestClient) -> None:
    resp = client.post("/api/devices/pvt110/actions/set_limits", json={"params": {"low": 30, "high": 60}})
    assert resp.status_code == 200
    values = client.get("/api/devices/pvt110").json()["values"]
    assert values["limits"] == {"low": 30.0, "high": 60.0}


def test_pvt110_set_limits_low_ge_high_422(client: TestClient) -> None:
    resp = client.post("/api/devices/pvt110/actions/set_limits", json={"params": {"low": 60, "high": 30}})
    assert resp.status_code == 422


def test_pvt110_limits_out_of_range_422(client: TestClient) -> None:
    resp = client.post("/api/devices/pvt110/actions/set_limits", json={"params": {"low": 30, "high": 120}})
    assert resp.status_code == 422


def test_pvt110_measurement_no_sensor_humidity_rejected(client: TestClient) -> None:
    resp = client.post(
        "/api/devices/pvt110/actions/set_measurement",
        json={"params": {"sensor_ok": False, "humidity": 50}},
    )
    assert resp.status_code == 422


def test_pvt110_humidity_out_of_limits_warning(client: TestClient) -> None:
    client.post("/api/devices/pvt110/actions/set_limits", json={"params": {"low": 40, "high": 60}})
    client.post("/api/devices/pvt110/actions/set_measurement", json={"params": {"sensor_ok": True, "humidity": 80}})
    body = client.get("/api/devices/pvt110").json()
    assert body["state"] == "warning"


def test_pvt110_reboot_clears_measurements_keeps_limits(client: TestClient) -> None:
    client.post("/api/devices/pvt110/actions/set_limits", json={"params": {"low": 40, "high": 60}})
    client.post("/api/devices/pvt110/actions/set_measurement", json={"params": {"sensor_ok": True, "humidity": 50}})
    client.post("/api/devices/pvt110/actions/reboot", json={})
    body = client.get("/api/devices/pvt110").json()
    assert body["values"]["humidity"] is None
    assert body["values"]["limits"]["low"] == 40.0
    assert body["state"] == "unknown"


# ---------- МВ110 ----------


def test_mv110_set_inputs_counters(client: TestClient) -> None:
    client.post("/api/devices/mv110/actions/set_inputs", json={"params": {"mask": 5}})  # входы 1 и 3
    body = client.get("/api/devices/mv110").json()
    assert body["values"]["counters"][:3] == [1, 0, 1]

    # повтор той же маски — фронта нет, счётчики не растут
    client.post("/api/devices/mv110/actions/set_inputs", json={"params": {"mask": 5}})
    body = client.get("/api/devices/mv110").json()
    assert body["values"]["counters"][:3] == [1, 0, 1]


def test_mv110_mask_out_of_range_422(client: TestClient) -> None:
    resp = client.post("/api/devices/mv110/actions/set_inputs", json={"params": {"mask": 2**32}})
    assert resp.status_code == 422


def test_mv110_reset_counter(client: TestClient) -> None:
    client.post("/api/devices/mv110/actions/set_inputs", json={"params": {"mask": 1}})
    resp = client.post("/api/devices/mv110/actions/reset_counter", json={"params": {"input": 1}})
    assert resp.status_code == 200
    assert client.get("/api/devices/mv110").json()["values"]["counters"][0] == 0


def test_mv110_reset_counter_bad_input_422(client: TestClient) -> None:
    resp = client.post("/api/devices/mv110/actions/reset_counter", json={"params": {"input": 33}})
    assert resp.status_code == 422


# ---------- ПЧВ: валидация до похода в Flask ----------


def test_pchv_unknown_action_400(client: TestClient) -> None:
    resp = client.post("/api/devices/pchv/actions/reverse_polarity", json={})
    assert resp.status_code == 400


def test_pchv_frequency_out_of_range_422(client: TestClient) -> None:
    # Валидация диапазона происходит в pchv.dispatch_async до запроса к Flask.
    resp = client.post("/api/devices/pchv/actions/set_frequency", json={"params": {"frequency": 99}})
    assert resp.status_code == 422


def test_pchv_frequency_missing_param_422(client: TestClient) -> None:
    resp = client.post("/api/devices/pchv/actions/set_frequency", json={"params": {}})
    assert resp.status_code == 422


def test_pchv_journal_endpoint_ok_even_offline(client: TestClient) -> None:
    resp = client.get("/api/devices/pchv/journal")
    assert resp.status_code == 200
    assert "journal" in resp.json()
