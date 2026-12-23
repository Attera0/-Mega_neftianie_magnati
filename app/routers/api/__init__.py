"""API-роутеры FastAPI: /api/devices — статусы и действия приборов."""
from app.routers.api.devices import router as devices_router

__all__ = ["devices_router"]
