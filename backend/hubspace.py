"""
Hub Space API client.

Hub Space is Lowe's smart home platform. This client uses the reverse-engineered
REST API. Authentication is via Keycloak (OpenID Connect password grant).

Key notes for LED rope lights:
  - functionClass "color-mode" switches between "color" (RGB) and "white" (tunable white)
  - functionClass "color-rgb" sets RGB values when in color mode
  - functionClass "color-temperature" sets Kelvin (2700–6500) when in white mode
  - functionClass "brightness" sets level 1–100
  - functionClass "power" turns device on/off

If your specific device uses different functionInstance values, run discover.py
to inspect the raw device payload and adjust the constants below.
"""

import aiohttp
import asyncio
import time
import logging
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)

AUTH_URL = (
    "https://accounts.hubspaceconnect.com/auth/realms/thd"
    "/protocol/openid-connect/token"
)
API_BASE = "https://api2.hubspaceconnect.com"

# Some devices report their functionInstance as the same string as functionClass;
# others use "primary". Adjust these if your device behaves differently.
INSTANCE_PRIMARY = "primary"


class HubSpaceClient:
    """Async client for the Hub Space cloud API."""

    def __init__(self, username: str, password: str):
        self.username = username
        self.password = password
        self._access_token: Optional[str] = None
        self._refresh_token: Optional[str] = None
        self._token_expiry: float = 0.0
        self._account_id: Optional[str] = None

    # ------------------------------------------------------------------
    # Auth
    # ------------------------------------------------------------------

    async def ensure_authenticated(self) -> None:
        """Re-authenticate if the token is missing or about to expire."""
        if not self._access_token or time.time() > self._token_expiry - 60:
            await self.authenticate()

    async def authenticate(self) -> None:
        """Obtain an access token via Keycloak password grant."""
        async with aiohttp.ClientSession() as session:
            payload = {
                "grant_type": "password",
                "client_id": "hubspace_android",
                "username": self.username,
                "password": self.password,
            }
            async with session.post(
                AUTH_URL,
                data=payload,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            ) as resp:
                if resp.status != 200:
                    body = await resp.text()
                    raise RuntimeError(
                        f"Hub Space authentication failed ({resp.status}): {body}"
                    )
                result = await resp.json()

        self._access_token = result["access_token"]
        self._refresh_token = result.get("refresh_token")
        self._token_expiry = time.time() + result.get("expires_in", 3600)
        logger.info("Hub Space token obtained, expires in %ds", result.get("expires_in"))

    # ------------------------------------------------------------------
    # Account
    # ------------------------------------------------------------------

    async def get_account_id(self) -> str:
        if self._account_id:
            return self._account_id

        await self.ensure_authenticated()
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{API_BASE}/api/2.1/accounts/me",
                headers=self._headers,
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()

        # The exact key varies across API versions
        self._account_id = (
            data.get("accountId")
            or data.get("id")
            or (data.get("data") or {}).get("accountId")
        )
        if not self._account_id:
            raise RuntimeError(f"Could not determine account ID from: {data}")
        return self._account_id

    # ------------------------------------------------------------------
    # Devices
    # ------------------------------------------------------------------

    async def get_devices(self) -> List[Dict]:
        """Return all metadevices on the account."""
        await self.ensure_authenticated()
        account_id = await self.get_account_id()

        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{API_BASE}/api/2.1/accounts/{account_id}/metadevices"
                "?expansions=device",
                headers=self._headers,
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()

        return data if isinstance(data, list) else data.get("data", [])

    async def get_device_state(self, device_id: str) -> Dict:
        """Fetch the current state of a single device."""
        await self.ensure_authenticated()
        account_id = await self.get_account_id()

        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{API_BASE}/api/2.1/accounts/{account_id}"
                f"/metadevices/{device_id}",
                headers=self._headers,
            ) as resp:
                resp.raise_for_status()
                return await resp.json()

    # ------------------------------------------------------------------
    # Control primitives
    # ------------------------------------------------------------------

    async def _send_state(self, device_id: str, values: List[Dict]) -> Dict:
        """PUT a state-update payload to the device."""
        await self.ensure_authenticated()
        account_id = await self.get_account_id()

        payload = {"metadeviceId": device_id, "values": values}

        primary_url = (
            f"{API_BASE}/api/2.1/accounts/{account_id}"
            f"/metadevices/{device_id}/state"
        )
        fallback_url = f"{API_BASE}/api/2.1/devices/{device_id}/states"

        async with aiohttp.ClientSession() as session:
            async with session.put(
                primary_url, headers=self._headers, json=payload
            ) as resp:
                if resp.status == 404:
                    # Older API layout
                    async with session.put(
                        fallback_url, headers=self._headers, json=payload
                    ) as resp2:
                        resp2.raise_for_status()
                        return await resp2.json()
                resp.raise_for_status()
                return await resp.json()

    # ------------------------------------------------------------------
    # High-level device commands
    # ------------------------------------------------------------------

    async def set_power(self, device_id: str, on: bool) -> None:
        await self._send_state(device_id, [
            {
                "functionClass": "power",
                "functionInstance": INSTANCE_PRIMARY,
                "value": on,
            }
        ])

    async def set_brightness(self, device_id: str, brightness: int) -> None:
        """brightness: 1–100"""
        brightness = max(1, min(100, brightness))
        await self._send_state(device_id, [
            {
                "functionClass": "brightness",
                "functionInstance": INSTANCE_PRIMARY,
                "value": brightness,
            }
        ])

    async def set_color_rgb(self, device_id: str, r: int, g: int, b: int) -> None:
        """Switch to RGB color mode and set the colour."""
        await self._send_state(device_id, [
            {
                "functionClass": "color-mode",
                "functionInstance": "color-mode",
                "value": "color",
            },
            {
                "functionClass": "color-rgb",
                "functionInstance": "color-rgb",
                "value": {"color-rgb": {"r": r, "g": g, "b": b}},
            },
        ])

    async def set_color_temperature(self, device_id: str, kelvin: int) -> None:
        """Switch to white mode and set colour temperature (2700–6500 K)."""
        kelvin = max(2700, min(6500, kelvin))
        await self._send_state(device_id, [
            {
                "functionClass": "color-mode",
                "functionInstance": "color-mode",
                "value": "white",
            },
            {
                "functionClass": "color-temperature",
                "functionInstance": INSTANCE_PRIMARY,
                "value": kelvin,
            },
        ])

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @property
    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
            "User-Agent": "HubSpace/1.6.3 (Android)",
        }
