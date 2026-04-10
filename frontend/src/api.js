const BASE = "/api";

async function request(method, path, body) {
  const opts = {
    method,
    headers: { "Content-Type": "application/json" },
  };
  if (body !== undefined) opts.body = JSON.stringify(body);

  const res = await fetch(`${BASE}${path}`, opts);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Request failed");
  }
  return res.json();
}

export const getRoom = (roomCode) => request("GET", `/room/${roomCode}`);

export const setPower = (deviceId, roomCode, on) =>
  request("POST", `/devices/${deviceId}/power?room_code=${roomCode}`, { on });

export const setBrightness = (deviceId, roomCode, brightness) =>
  request("POST", `/devices/${deviceId}/brightness?room_code=${roomCode}`, {
    brightness,
  });

export const setColor = (deviceId, roomCode, r, g, b) =>
  request("POST", `/devices/${deviceId}/color?room_code=${roomCode}`, {
    r,
    g,
    b,
  });

export const setColorTemperature = (deviceId, roomCode, kelvin) =>
  request(
    "POST",
    `/devices/${deviceId}/color-temperature?room_code=${roomCode}`,
    { kelvin }
  );
