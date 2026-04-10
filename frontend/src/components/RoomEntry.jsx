import { useState } from "react";
import { getRoom } from "../api.js";

export default function RoomEntry({ onAccess }) {
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!code.trim()) return;

    setLoading(true);
    setError("");
    try {
      const room = await getRoom(code.trim());
      onAccess(code.trim(), room);
    } catch (err) {
      setError(err.message === "Room not found" ? "Room not found. Check your code." : err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="room-entry">
      <div className="room-entry-card">
        <div className="welcome-icon">&#128205;</div>
        <h1 className="welcome-title">Welcome</h1>
        <p className="welcome-subtitle">
          Enter your room number to access your room controls.
        </p>

        <form onSubmit={handleSubmit} className="room-form">
          <input
            className={`room-input ${error ? "room-input--error" : ""}`}
            type="text"
            placeholder="Room number"
            value={code}
            onChange={(e) => {
              setCode(e.target.value);
              setError("");
            }}
            autoFocus
            autoComplete="off"
            inputMode="numeric"
          />
          {error && <p className="input-error">{error}</p>}
          <button
            type="submit"
            className="btn btn--primary btn--full"
            disabled={loading || !code.trim()}
          >
            {loading ? <span className="spinner" /> : "Enter Room"}
          </button>
        </form>
      </div>
    </div>
  );
}
