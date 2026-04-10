import LightControl from "./LightControl.jsx";

export default function DevicePanel({ roomCode, room }) {
  const lights = room.devices.filter((d) => d.type === "light");

  return (
    <div className="device-panel">
      <div className="room-badge">
        <span className="room-badge-label">Room</span>
        <span className="room-badge-number">{room.room_number}</span>
        {room.name && <span className="room-badge-name">{room.name}</span>}
      </div>

      {lights.length === 0 && (
        <div className="empty-state">No controllable devices in this room.</div>
      )}

      <div className="devices-list">
        {lights.map((device) => (
          <LightControl
            key={device.id}
            device={device}
            roomCode={roomCode}
          />
        ))}
      </div>
    </div>
  );
}
