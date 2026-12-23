"""Точка входа проекта: запуск FastAPI (8000) и Flask (5001)."""
import multiprocessing
import os

import uvicorn

from app.config import FASTAPI_PORT, FLASK_PORT


def run_flask() -> None:
    """Запуск Flask сервиса ПЧВ в отдельном процессе."""
    os.environ.setdefault("FLASK_PORT", str(FLASK_PORT))
    from frequency_service.app import app as flask_app

    flask_app.run(host="127.0.0.1", port=FLASK_PORT, debug=False)


def run_fastapi() -> None:
    """Запуск основного FastAPI приложения."""
    os.environ.setdefault("FASTAPI_PORT", str(FASTAPI_PORT))
    uvicorn.run("app.main:app", host="127.0.0.1", port=FASTAPI_PORT, reload=False)


def main() -> None:
    flask_proc = multiprocessing.Process(target=run_flask, daemon=True)
    flask_proc.start()
    try:
        run_fastapi()
    finally:
        if flask_proc.is_alive():
            flask_proc.terminate()
            flask_proc.join(timeout=3)


if __name__ == "__main__":
    main()
