"""
Run this script once to discover all Hub Space devices on your account.
Copy the device IDs into rooms.json.

Usage:
  python discover.py
"""

import asyncio
import json
import os
from dotenv import load_dotenv
from hubspace import HubSpaceClient

load_dotenv()


async def main():
    username = os.getenv("HUBSPACE_USERNAME")
    password = os.getenv("HUBSPACE_PASSWORD")

    if not username or not password:
        print("ERROR: Set HUBSPACE_USERNAME and HUBSPACE_PASSWORD in .env first.")
        return

    print(f"Connecting as {username} …")
    client = HubSpaceClient(username, password)
    await client.authenticate()
    print("Authenticated OK\n")

    devices = await client.get_devices()

    if not devices:
        print("No devices found on this account.")
        return

    print(f"Found {len(devices)} device(s):\n")
    for dev in devices:
        # The raw payload structure varies; extract the most useful fields
        dev_id = dev.get("id") or dev.get("deviceId") or dev.get("metadeviceId", "?")
        name = (
            dev.get("friendlyName")
            or dev.get("name")
            or (dev.get("device") or {}).get("friendlyName", "Unknown")
        )
        model = (
            dev.get("model")
            or (dev.get("device") or {}).get("manufacturerName", "")
        )
        dev_type = dev.get("typeId") or dev.get("type", "")

        print(f"  Name : {name}")
        print(f"  ID   : {dev_id}")
        print(f"  Model: {model}")
        print(f"  Type : {dev_type}")

        # Show available function classes so you know what the device supports
        functions = (
            dev.get("functions")
            or (dev.get("device") or {}).get("functions", [])
        )
        if functions:
            classes = sorted({f.get("functionClass", "") for f in functions})
            print(f"  Supports: {', '.join(c for c in classes if c)}")

        print()

    print("Full JSON dump saved to devices_dump.json")
    with open("devices_dump.json", "w") as f:
        json.dump(devices, f, indent=2)


if __name__ == "__main__":
    asyncio.run(main())
