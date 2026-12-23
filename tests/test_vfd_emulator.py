"""Юнит-тесты эмулятора ПЧВ: разгон/торможение, аварии, AI1/TTL."""
from __future__ import annotations

import time

from frequency_service.vfd_emulator import VFDEmulator


def test_initial_state_idle():
    emu = VFDEmulator()
    st = emu.status()
    assert st["running"] is False
    assert st["freq"] == 0.0
    assert st["state"] == "normal"
    assert st["fault"] is False


def test_accelerate_to_target():
    emu = VFDEmulator()
    emu.set_frequency(30)
    emu.start()
    # равномерный «тик» ~0.1 с: 30 Гц достигается за ~3 с
    for _ in range(40):
        time.sleep(0.1)
        emu.tick()
    assert emu.status()["freq"] == 30.0


def test_deceleration_on_stop():
    emu = VFDEmulator()
    emu.set_frequency(20)
    emu.start()
    time.sleep(2.2)
    emu.tick()
    assert emu.status()["freq"] > 0

    emu.stop()
    for _ in range(30):
        time.sleep(0.1)
        emu.tick()
    assert emu.status()["freq"] == 0.0


def test_fault_block_and_reset():
    emu = VFDEmulator()
    emu.trigger_fault("тест аварии")
    assert emu.start()["accepted"] is False
    assert emu.status()["state"] == "error"
    assert emu.reset_fault()["accepted"] is True
    assert emu.start()["accepted"] is True


def test_ai1_current_4_to_20_ma():
    emu = VFDEmulator()
    emu.set_frequency(25)
    emu.start()
    for _ in range(30):
        time.sleep(0.1)
        emu.tick()
    st = emu.status()
    assert st["ai1"] is not None
    assert 4.0 <= st["ai1"] <= 20.0


def test_ttl_none_when_stopped():
    emu = VFDEmulator()
    assert emu.status()["ttl"] is None
