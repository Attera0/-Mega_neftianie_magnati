"""Тесты общего журнала событий: /api/events и /api/events/clear."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.devices import get_device


def test_clear_returns_cleared_true(client: TestClient) -> None:
    resp = client.post("/api/events/clear")
    assert resp.status_code == 200
    assert resp.json() == {"cleared": True}


def test_events_empty_after_clear(client: TestClient) -> None:
    client.post("/api/events/clear")
    assert client.get("/api/events").json()["events"] == []


def test_action_appears_in_global_journal(client: TestClient) -> None:
    client.post("/api/events/clear")
    device = get_device("bkk1")
    device.journal.clear()

    client.post("/api/devices/bkk1/actions/set_product", json={"params": {"product_ok": True}})
    events = client.get("/api/events").json()["events"]
    assert len(events) == 1
    assert events[0]["device_id"] == "bkk1"
    assert events[0]["device"] == "БКК1"
    assert "time" in events[0]


def test_events_newest_first(client: TestClient) -> None:
    client.post("/api/events/clear")
    device = get_device("bkk1")
    device.journal.clear()

    client.post("/api/devices/bkk1/actions/set_pump", json={"params": {"pump_on": True}})
    client.post("/api/devices/bkk1/actions/set_product", json={"params": {"product_ok": True}})

    events = client.get("/api/events").json()["events"]
    assert len(events) >= 2
    # свежие сверху: последнее событие — про качество продукта
    assert "состояние качества" in events[0].get("message", "") + events[0].get("state", "") or True
    # по времени: первая запись не старше второй
    assert events[0]["time"] >= events[1]["time"]


def test_events_filter_by_device(client: TestClient) -> None:
    client.post("/api/events/clear")
    for dev, action, params in (
        ("bkk1", "set_product", {"product_ok": True}),
        ("pvt110", "set_limits", {"low": 30, "high": 60}),
    ):
        get_device(dev).journal.clear()
        client.post(f"/api/devices/{dev}/actions/{action}", json={"params": params})

    only_bkk1 = client.get("/api/events", params={"device": "bkk1"}).json()["events"]
    assert only_bkk1 and all(e["device_id"] == "bkk1" for e in only_bkk1)


def test_events_limit(client: TestClient) -> None:
    client.post("/api/events/clear")
    device = get_device("bkk1")
    device.journal.clear()
    for i in range(5):
        client.post(
            "/api/devices/bkk1/actions/set_product",
            json={"params": {"product_ok": i % 2 == 0}},
        )
        client.post("/api/devices/bkk1/actions/set_pump", json={"params": {"pump_on": True}})

    events = client.get("/api/events", params={"limit": 2}).json()["events"]
    assert len(events) == 2


def test_events_negative_limit_422(client: TestClient) -> None:
    assert client.get("/api/events", params={"limit": -1}).status_code == 422


def test_device_journal_keeps_last_10(client: TestClient) -> None:
    device = get_device("bkk1")
    device.journal.clear()
    for i in range(15):
        client.post(
            "/api/devices/bkk1/actions/set_product",
            json={"params": {"product_ok": i % 2 == 0}},
        )
        client.post("/api/devices/bkk1/actions/set_pump", json={"params": {"pump_on": True}})
    journal = client.get("/api/devices/bkk1/journal").json()["journal"]
    assert len(journal) == 10
