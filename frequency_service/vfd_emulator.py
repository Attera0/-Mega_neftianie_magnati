"""Эмулятор ПЧВ1-1К5-А: внутренняя модель преобразователя частоты.

Модель типа «настоящей» машины: команда 0x2001 (пуск/останов), задание
частоты через 0x2000 (контракт /api/vfd/frequency). Выходная частота
плавно «едет» к заданной в реальном времени (ускорение/замедление),
как у реального привода. AI1 — сигнал обратной связи 4-20 мА, TTL —
ток нагрузки, растёт при разгоне (учебные коэффициенты, UNSET: реальные
тарировки тока ПЧВ1-1К5-А в карте регистров не заданы).
"""
from __future__ import annotations

import threading
import time
from typing import Any

FREQ_MIN, FREQ_MAX = 0.0, 50.0  # Гц, учебный диапазон (согласовано с FastAPI)
ACCEL_HZ_PER_SEC = 10.0  # скорость разгона/замедления, Гц/с (учебное значение)
AI1_SCALE = 3.2  # мА на Гц при 4-20 мА: 4 + freq/50 * 16 ≈ расчёт ниже
TTL_BASE_A = 0.4  # ток холостого хода, А (учебное значение)
TTL_PER_HZ = 0.018  # прибавка на Гц (учебное значение, UNSET в карте)

COMMAND_START_FWD = 0x0001  # запуск в прямом направлении (регистр 0x2001)
COMMAND_STOP_DECEL = 0x0005  # останов с замедлением


class VFDEmulator:
    """Потокобезопасная модель привода: состояние, задание, выходная частота."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._target_freq = 0.0
        self._output_freq = 0.0
        self._set_freq = 0.0
        self._last_t = time.monotonic()
        self._fault = False
        self._fault_text: str | None = None

    # ---------- обслуживание ----------

    def tick(self) -> None:
        """Плавное приближение выходной частоты к заданию (разгон/торможение)."""
        now = time.monotonic()
        with self._lock:
            dt = min(now - self._last_t, 1.0)
            self._last_t = now
            if not self._running:
                # останов: выходная частота съезжает к 0 (замедление)
                if self._output_freq > 0:
                    self._output_freq = max(0.0, self._output_freq - ACCEL_HZ_PER_SEC * dt)
                return
            if self._target_freq > self._output_freq:
                self._output_freq = min(self._target_freq, self._output_freq + ACCEL_HZ_PER_SEC * dt)
            elif self._target_freq < self._output_freq:
                self._output_freq = max(self._target_freq, self._output_freq - ACCEL_HZ_PER_SEC * dt)

    def start(self) -> dict[str, Any]:
        with self._lock:
            if self._fault:
                return {"accepted": False, "error": f"Авария привода: {self._fault_text}"}
            self._running = True
            self._target_freq = self._set_freq
            return {"accepted": True}

    def stop(self) -> dict[str, Any]:
        with self._lock:
            self._running = False
            self._target_freq = 0.0
            return {"accepted": True}

    def set_frequency(self, frequency: float) -> dict[str, Any]:
        """Задание частоты. При работающем приводе меняет цель сразу."""
        with self._lock:
            self._set_freq = frequency
            if self._running:
                self._target_freq = frequency
            return {"accepted": True, "frequency": frequency}

    def status(self) -> dict[str, Any]:
        with self._lock:
            if self._fault:
                state = "error"
            elif self._running and self._output_freq > 0.01:
                state = "normal"
            elif self._running:
                state = "warning"  # идёт разгон
            else:
                state = "normal"  # останов штатный
            ai1 = None if not self._running else round(4.0 + (self._output_freq / FREQ_MAX) * 16.0, 2)
            ttl = None if self._output_freq == 0 else round(
                TTL_BASE_A + TTL_PER_HZ * self._output_freq, 2)
            return {
                "state": state,
                "running": self._running,
                "freq": round(self._output_freq, 2),
                "set_freq": round(self._set_freq, 2),
                "ai1": ai1,  # мА
                "ttl": ttl,  # А
                "fault": self._fault,
                "fault_text": self._fault_text,
                "command_start": COMMAND_START_FWD,
                "command_stop": COMMAND_STOP_DECEL,
            }

    def trigger_fault(self, text: str = "авария внешнего устройства") -> dict[str, Any]:
        """Учебная кнопка аварии (сброс — командой stopped/перезапуском нет; см. reset_fault)."""
        with self._lock:
            self._fault = True
            self._fault_text = text
            self._running = False
            self._target_freq = 0.0
            return {"accepted": True}

    def reset_fault(self) -> dict[str, Any]:
        """Сброс аварии — команда 0x0007 карты ПЧВ."""
        with self._lock:
            self._fault = False
            self._fault_text = None
            return {"accepted": True}
