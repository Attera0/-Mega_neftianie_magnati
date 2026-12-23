"""HTML-страницы HMI: главная, приборы, журнал событий."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory="app/templates")

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Главная страница: перечень приборов и общий журнал статусов."""
    return templates.TemplateResponse(request, "index.html")


@router.get("/bkk1", response_class=HTMLResponse)
async def bkk1(request: Request):
    return templates.TemplateResponse(request, "bkk1.html", {"device_id": "bkk1"})


@router.get("/pvt110", response_class=HTMLResponse)
async def pvt110(request: Request):
    return templates.TemplateResponse(request, "pvt110.html", {"device_id": "pvt110"})


@router.get("/pchv", response_class=HTMLResponse)
async def pchv(request: Request):
    return templates.TemplateResponse(request, "pchv.html", {"device_id": "pchv"})


@router.get("/io", response_class=HTMLResponse)
async def io(request: Request):
    return templates.TemplateResponse(request, "io.html", {"device_id": "mv110"})


@router.get("/events", response_class=HTMLResponse)
async def events(request: Request):
    return templates.TemplateResponse(request, "events.html")
