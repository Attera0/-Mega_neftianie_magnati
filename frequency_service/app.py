"""Flask-сервис ПЧВ1-1К5-А: эмулятор привода + собственный API (порт 5001).

FastAPI обращается сюда по HTTP (app/services/flask_client.py). Контракт:
- GET  /api/vfd/status      -> {state, running, freq, set_freq, ai1, ttl, ...}
- GET  /api/vfd/frequency   -> {set_freq}
- POST /api/vfd/frequency   -> {"frequency": <0..50>} задание частоты
- POST /api/vfd/start       -> пуск (команда 0x0001 регистра 0x2001)
- POST /api/vfd/stop        -> останов с замедлением (команда 0x0005)
- POST /api/vfd/fault       -> учебная имитация аварии
- POST /api/vfd/reset_fault -> сброс аварии (команда 0x0007)

Сервис не знает о FastAPI: это самостоятельная модель привода.
"""
from __future__ import annotations

import os

from flask import Flask, jsonify, request

from frequency_service.vfd_emulator import FREQ_MAX, FREQ_MIN, VFDEmulator

FLASK_PORT: int = int(os.getenv("FLASK_PORT", "5001"))

app = Flask(__name__)
emulator = VFDEmulator()


@app.get("/api/vfd/status")
def status() -> tuple[dict, int]:
    """Текущее состояние привода. Сначала шаг модели (разгон/торможение)."""
    emulator.tick()
    return jsonify(emulator.status()), 200


@app.get("/api/vfd/frequency")
def get_frequency() -> tuple[dict, int]:
    emulator.tick()
    return jsonify({"set_freq": emulator.status()["set_freq"]}), 200


@app.post("/api/vfd/frequency")
def set_frequency() -> tuple[dict, int]:
    """Задание частоты. Валидация диапазона 0…50 Гц."""
    body = request.get_json(silent=True) or {}
    try:
        frequency = float(body.get("frequency"))
    except (TypeError, ValueError):
        return jsonify({"error": ".frequency должен быть числом"}), 400
    if not (FREQ_MIN <= frequency <= FREQ_MAX):
        return jsonify({"error": f"Частота должна быть в диапазоне {FREQ_MIN}…{FREQ_MAX} Гц"}), 400
    emulator.tick()
    return jsonify(emulator.set_frequency(frequency)), 200


@app.post("/api/vfd/start")
def start() -> tuple[dict, int]:
    """Пуск. При аварии привод отвечает отказом (400)."""
    emulator.tick()
    result = emulator.start()
    if result.get("accepted"):
        return jsonify(result), 200
    return jsonify(result), 400


@app.post("/api/vfd/stop")
def stop() -> tuple[dict, int]:
    emulator.tick()
    return jsonify(emulator.stop()), 200


@app.post("/api/vfd/fault")
def fault() -> tuple[dict, int]:
    """Учебная имитация аварии (для демонстрации состояния error)."""
    body = request.get_json(silent=True) or {}
    text = body.get("text") if isinstance(body.get("text"), str) else None
    return jsonify(emulator.trigger_fault(text) if text else emulator.trigger_fault()), 200


@app.post("/api/vfd/reset_fault")
def reset_fault() -> tuple[dict, int]:
    return jsonify(emulator.reset_fault()), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=FLASK_PORT, debug=False)
