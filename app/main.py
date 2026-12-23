"""FastAPI приложение: точка входа, подключение роутеров, общий журнал."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.routers import pages
from app.routers.api import devices_router, events_router
from app.services.poller import poll_loop

DESCRIPTION = """
HMI для приборов команды №7: БКК1, ПВТ110, ПЧВ1-1К5-А, МВ110-24/220.32ДН.

FastAPI — основное приложение (страницы, общее API, журнал событий).
Flask — отдельный сервис преобразователя частоты (порт 5001), данные
страницы ПЧВ FastAPI получает у него по HTTP.
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Фоновый опрос приборов: стартует при старте приложения, гасится при остановке."""
    stop = asyncio.Event()
    task = asyncio.create_task(poll_loop(stop))
    yield
    stop.set()
    task.cancel()


app = FastAPI(
    title="HMI Команда №7",
    description=DESCRIPTION,
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(pages.router)
app.include_router(devices_router)
app.include_router(events_router)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/api/meta/devices")
async def meta_devices() -> dict:
    """Справочник приборов для главной страницы и сайдбара (названия, ссылки)."""
    from app.devices import all_devices

    return {
        "devices": [
            {
                "device_id": d.device_id,
                "title": d.title,
                "state": d.summary()["state"],
                "page_url": f"/{d.device_id}" if d.device_id != "mv110" else "/io",
            }
            for d in all_devices()
        ]
    }
