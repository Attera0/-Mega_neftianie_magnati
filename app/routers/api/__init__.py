"""API-роутеры FastAPI: /api/devices, /api/events."""
from app.routers.api.devices import router as devices_router
from app.routers.api.events import router as events_router

__all__ = ["devices_router", "events_router"]
