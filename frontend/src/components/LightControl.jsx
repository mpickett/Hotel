import { useState, useCallback, useRef } from "react";
import {
  setPower,
  setBrightness,
  setColor,
  setColorTemperature,
} from "../api.js";

const PRESETS = [
  { label: "Warm", kelvin: 2700 },
  { label: "Soft", kelvin: 3000 },
  { label: "Natural", kelvin: 4000 },
  { label: "Cool", kelvin: 5000 },
  { label: "Daylight", kelvin: 6500 },
];

// A curated palette of 24 colours for the swatches
const COLOR_SWATCHES = [
  // Warm reds / oranges
  { r: 255, g: 30,  b: 30  },
  { r: 255, g: 80,  b: 0   },
  { r: 255, g: 140, b: 0   },
  { r: 255, g: 200, b: 0   },
  // Yellows / greens
  { r: 200, g: 255, b: 0   },
  { r: 80,  g: 255, b: 0   },
  { r: 0,   g: 220, b: 50  },
  { r: 0,   g: 200, b: 130 },
  // Teals / blues
  { r: 0,   g: 200, b: 200 },
  { r: 0,   g: 150, b: 255 },
  { r: 0,   g: 80,  b: 255 },
  { r: 50,  g: 0,   b: 255 },
  // Purples / pinks
  { r: 130, g: 0,   b: 255 },
  { r: 200, g: 0,   b: 200 },
  { r: 255, g: 0,   b: 150 },
  { r: 255, g: 0,   b: 80  },
  // Pastels
  { r: 255, g: 180, b: 180 },
  { r: 255, g: 220, b: 180 },
  { r: 200, g: 255, b: 200 },
  { r: 180, g: 220, b: 255 },
  // Extra
  { r: 255, g: 100, b: 200 },
  { r: 100, g: 255, b: 200 },
  { r: 255, g: 255, b: 255 },
  { r: 140, g: 140, b: 255 },
];

function rgbToHex(r, g, b) {
  return "#" + [r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("");
}

function hexToRgb(hex) {
  const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
  return result
    ? { r: parseInt(result[1], 16), g: parseInt(result[2], 16), b: parseInt(result[3], 16) }
    : { r: 255, g: 255, b: 255 };
}

function kelvinToStyle(k) {
  // Very rough approximation — just for the UI indicator
  if (k <= 2700) return { background: "#ff9a3c" };
  if (k <= 3500) return { background: "#ffbf6a" };
  if (k <= 4500) return { background: "#ffd9a0" };
  if (k <= 5500) return { background: "#f0f0f0" };
  return { background: "#cce8ff" };
}

export default function LightControl({ device, roomCode }) {
  const supports = device.supports || [];
  const canBrightness = supports.includes("brightness");
  const canColor = supports.includes("color");
  const canTemp = supports.includes("color_temperature");

  const [power, setPowerState] = useState(true);
  const [brightness, setBrightnessState] = useState(80);
  const [mode, setMode] = useState("color"); // "color" | "white"
  const [rgb, setRgb] = useState({ r: 255, g: 140, b: 50 });
  const [kelvin, setKelvin] = useState(3000);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState(null); // "ok" | "err"

  const debounceRef = useRef(null);

  const flash = (type) => {
    setFeedback(type);
    setTimeout(() => setFeedback(null), 1200);
  };

  const send = useCallback(
    async (fn) => {
      if (busy) return;
      setBusy(true);
      try {
        await fn();
        flash("ok");
      } catch (e) {
        flash("err");
        console.error(e);
      } finally {
        setBusy(false);
      }
    },
    [busy]
  );

  const debounce = useCallback(
    (fn, delay = 400) => {
      clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(() => send(fn), delay);
    },
    [send]
  );

  // ------- handlers -------

  const togglePower = () => {
    const next = !power;
    setPowerState(next);
    send(() => setPower(device.id, roomCode, next));
  };

  const handleBrightness = (val) => {
    setBrightnessState(val);
    debounce(() => setBrightness(device.id, roomCode, val));
  };

  const handleSwatch = (color) => {
    setRgb(color);
    setMode("color");
    send(() => setColor(device.id, roomCode, color.r, color.g, color.b));
  };

  const handleColorPicker = (hex) => {
    const color = hexToRgb(hex);
    setRgb(color);
    setMode("color");
    debounce(() => setColor(device.id, roomCode, color.r, color.g, color.b), 300);
  };

  const handlePreset = (k) => {
    setKelvin(k);
    setMode("white");
    send(() => setColorTemperature(device.id, roomCode, k));
  };

  const handleKelvinSlider = (val) => {
    setKelvin(val);
    setMode("white");
    debounce(() => setColorTemperature(device.id, roomCode, val));
  };

  return (
    <div className={`light-card ${!power ? "light-card--off" : ""}`}>
      {/* Header */}
      <div className="light-header">
        <div className="light-info">
          <span className="light-icon">&#128161;</span>
          <span className="light-name">{device.name}</span>
        </div>
        <button
          className={`power-toggle ${power ? "power-toggle--on" : "power-toggle--off"}`}
          onClick={togglePower}
          aria-label={power ? "Turn off" : "Turn on"}
        >
          <span className="power-icon">&#9211;</span>
        </button>
      </div>

      {/* Feedback strip */}
      {feedback && (
        <div className={`feedback-strip feedback-strip--${feedback}`}>
          {feedback === "ok" ? "Updated" : "Failed — try again"}
        </div>
      )}

      {/* Controls (hidden when off) */}
      {power && (
        <div className="light-controls">
          {/* Brightness */}
          {canBrightness && (
            <div className="control-section">
              <div className="control-label">
                <span>Brightness</span>
                <span className="control-value">{brightness}%</span>
              </div>
              <input
                type="range"
                className="slider brightness-slider"
                min={1}
                max={100}
                value={brightness}
                onChange={(e) => handleBrightness(Number(e.target.value))}
                style={{ "--val": `${brightness}%` }}
              />
            </div>
          )}

          {/* Mode tabs */}
          {(canColor || canTemp) && (
            <div className="mode-tabs">
              {canColor && (
                <button
                  className={`mode-tab ${mode === "color" ? "mode-tab--active" : ""}`}
                  onClick={() => setMode("color")}
                >
                  Color
                </button>
              )}
              {canTemp && (
                <button
                  className={`mode-tab ${mode === "white" ? "mode-tab--active" : ""}`}
                  onClick={() => setMode("white")}
                >
                  White
                </button>
              )}
            </div>
          )}

          {/* Color mode */}
          {mode === "color" && canColor && (
            <div className="control-section">
              {/* Colour picker + swatches */}
              <div className="color-picker-row">
                <input
                  type="color"
                  className="color-picker-native"
                  value={rgbToHex(rgb.r, rgb.g, rgb.b)}
                  onChange={(e) => handleColorPicker(e.target.value)}
                  title="Custom colour"
                />
                <span className="color-picker-hint">or pick a colour below</span>
              </div>
              <div className="swatches">
                {COLOR_SWATCHES.map((c, i) => (
                  <button
                    key={i}
                    className={`swatch ${rgb.r === c.r && rgb.g === c.g && rgb.b === c.b ? "swatch--active" : ""}`}
                    style={{ background: rgbToHex(c.r, c.g, c.b) }}
                    onClick={() => handleSwatch(c)}
                    aria-label={`Colour ${i + 1}`}
                  />
                ))}
              </div>
            </div>
          )}

          {/* White / temperature mode */}
          {mode === "white" && canTemp && (
            <div className="control-section">
              <div className="control-label">
                <span>White Temperature</span>
                <span
                  className="kelvin-badge"
                  style={kelvinToStyle(kelvin)}
                >
                  {kelvin}K
                </span>
              </div>
              <input
                type="range"
                className="slider temp-slider"
                min={2700}
                max={6500}
                step={100}
                value={kelvin}
                onChange={(e) => handleKelvinSlider(Number(e.target.value))}
              />
              <div className="temp-presets">
                {PRESETS.map((p) => (
                  <button
                    key={p.label}
                    className={`preset-btn ${kelvin === p.kelvin ? "preset-btn--active" : ""}`}
                    onClick={() => handlePreset(p.kelvin)}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
