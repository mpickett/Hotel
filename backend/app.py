"""
Hotel Guest Device Control — FastAPI backend.

Guests authenticate via their room code (e.g. "101") and then control
only the Hub Space devices assigned to that room.

Setup:
  1. Copy .env.example → .env and add your Hub Space credentials.
  2. Copy rooms.example.json → rooms.json and run discover.py to get real device IDs.
  3. uvicorn app:app --reload
"""

import json
import os
import logging
from contextlib import asynccontextmanager
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from hubspace import HubSpaceClient

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HUBSPACE_USERNAME = os.getenv("HUBSPACE_USERNAME", "")
HUBSPACE_PASSWORD = os.getenv("HUBSPACE_PASSWORD", "")
ROOMS_CONFIG = os.getenv("ROOMS_CONFIG", "rooms.json")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")

# Single shared client — re-authenticates automatically when token expires
_hs_client: Optional[HubSpaceClient] = None


def get_client() -> HubSpaceClient:
    global _hs_client
    if _hs_client is None:
        if not HUBSPACE_USERNAME or not HUBSPACE_PASSWORD:
            raise RuntimeError(
                "HUBSPACE_USERNAME / HUBSPACE_PASSWORD not set in .env"
            )
        _hs_client = HubSpaceClient(HUBSPACE_USERNAME, HUBSPACE_PASSWORD)
    return _hs_client


def load_rooms() -> dict:
    if not os.path.exists(ROOMS_CONFIG):
        logger.warning("rooms.json not found — copy rooms.example.json to rooms.json")
        return {}
    with open(ROOMS_CONFIG) as f:
        return json.load(f)


def verify_room_device(room_code: str, device_id: str) -> None:
    """Raise 403 if the device doesn't belong to the given room."""
    rooms = load_rooms()
    room = rooms.get(room_code)
    if not room:
        raise HTTPException(status_code=403, detail="Invalid room code")
    if device_id not in {d["id"] for d in room.get("devices", [])}:
        raise HTTPException(status_code=403, detail="Device not in your room")


# ------------------------------------------------------------------
# App
# ------------------------------------------------------------------

app = FastAPI(title="Hotel Guest Device Control", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------------
# Room endpoints (guest-facing)
# ------------------------------------------------------------------

@app.get("/api/room/{room_code}")
async def get_room(room_code: str):
    """Return public room info and its device list."""
    rooms = load_rooms()
    room = rooms.get(room_code)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    return {
        "room_number": room["room_number"],
        "name": room.get("name", f"Room {room['room_number']}"),
        "devices": room["devices"],
    }


# ------------------------------------------------------------------
# Device control endpoints
# ------------------------------------------------------------------

class PowerRequest(BaseModel):
    on: bool


class BrightnessRequest(BaseModel):
    brightness: int = Field(..., ge=1, le=100, description="1–100")


class ColorRequest(BaseModel):
    r: int = Field(..., ge=0, le=255)
    g: int = Field(..., ge=0, le=255)
    b: int = Field(..., ge=0, le=255)


class ColorTempRequest(BaseModel):
    kelvin: int = Field(..., ge=2700, le=6500, description="2700 (warm) – 6500 (cool)")


@app.post("/api/devices/{device_id}/power")
async def set_power(
    device_id: str,
    body: PowerRequest,
    room_code: str = Query(...),
):
    verify_room_device(room_code, device_id)
    try:
        await get_client().set_power(device_id, body.on)
    except Exception as exc:
        logger.exception("set_power failed")
        raise HTTPException(status_code=502, detail=str(exc))
    return {"status": "ok"}


@app.post("/api/devices/{device_id}/brightness")
async def set_brightness(
    device_id: str,
    body: BrightnessRequest,
    room_code: str = Query(...),
):
    verify_room_device(room_code, device_id)
    try:
        await get_client().set_brightness(device_id, body.brightness)
    except Exception as exc:
        logger.exception("set_brightness failed")
        raise HTTPException(status_code=502, detail=str(exc))
    return {"status": "ok"}


@app.post("/api/devices/{device_id}/color")
async def set_color(
    device_id: str,
    body: ColorRequest,
    room_code: str = Query(...),
):
    verify_room_device(room_code, device_id)
    try:
        await get_client().set_color_rgb(device_id, body.r, body.g, body.b)
    except Exception as exc:
        logger.exception("set_color failed")
        raise HTTPException(status_code=502, detail=str(exc))
    return {"status": "ok"}


@app.post("/api/devices/{device_id}/color-temperature")
async def set_color_temperature(
    device_id: str,
    body: ColorTempRequest,
    room_code: str = Query(...),
):
    verify_room_device(room_code, device_id)
    try:
        await get_client().set_color_temperature(device_id, body.kelvin)
    except Exception as exc:
        logger.exception("set_color_temperature failed")
        raise HTTPException(status_code=502, detail=str(exc))
    return {"status": "ok"}


# ------------------------------------------------------------------
# Admin endpoint — lists raw Hub Space devices to help build rooms.json
# ------------------------------------------------------------------

@app.get("/api/admin/devices")
async def admin_list_devices():
    """
    Returns all Hub Space devices on your account.
    Use the 'id' field to populate rooms.json.
    Protect this route in production (e.g. add an API key check).
    """
    try:
        devices = await get_client().get_devices()
    except Exception as exc:
        logger.exception("admin_list_devices failed")
        raise HTTPException(status_code=502, detail=str(exc))
    return devices


# ------------------------------------------------------------------
# Serve the compiled React frontend (after `npm run build`)
# ------------------------------------------------------------------

if os.path.isdir(STATIC_DIR):
    app.mount("/assets", StaticFiles(directory=f"{STATIC_DIR}/assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        index = os.path.join(STATIC_DIR, "index.html")
        return FileResponse(index)
