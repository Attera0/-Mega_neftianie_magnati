"""Конфигурация приложения: порты, адрес Flask-сервиса, тайм-ауты."""
import os

FASTAPI_PORT: int = int(os.getenv("FASTAPI_PORT", "8000"))
FLASK_PORT: int = int(os.getenv("FLASK_PORT", "5001"))

# Адрес Flask-сервиса ПЧВ. В docker-compose подменяется на http://vfd-service:5001
VFD_BASE_URL: str = os.getenv("VFD_BASE_URL", f"http://127.0.0.1:{FLASK_PORT}")

# Тайм-аут ответа Flask-сервиса, сек. По истечении — состояние "offline".
VFD_TIMEOUT: float = float(os.getenv("VFD_TIMEOUT", "2.0"))

# Единые цветовые состояния (используются в UI и API).
STATES = {
    "OK": "normal",        # зелёный
    "WARN": "warning",     # жёлтый
    "ERROR": "error",      # красный
    "UNKNOWN": "unknown",  # серый — нет связи / нет данных
    "INFO": "info",        # синий
}

# Демо-режим эмуляторов: HMI само «получает данные от приборов».
# По умолчанию выключен — страницы приборов управляются формами вручную.
DEMO_MODE: bool = os.getenv("DEMO_MODE", "0") == "1"
