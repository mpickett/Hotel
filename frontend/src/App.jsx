import { useState } from "react";
import RoomEntry from "./components/RoomEntry.jsx";
import DevicePanel from "./components/DevicePanel.jsx";

export default function App() {
  const [session, setSession] = useState(null); // { roomCode, room }

  const handleRoomAccess = (roomCode, room) => {
    setSession({ roomCode, room });
  };

  const handleSignOut = () => setSession(null);

  return (
    <div className="app">
      <header className="app-header">
        <div className="header-inner">
          <span className="hotel-logo">&#9670;</span>
          <span className="hotel-name">Room Controls</span>
          {session && (
            <button className="sign-out-btn" onClick={handleSignOut}>
              Exit
            </button>
          )}
        </div>
      </header>

      <main className="app-main">
        {session ? (
          <DevicePanel
            roomCode={session.roomCode}
            room={session.room}
          />
        ) : (
          <RoomEntry onAccess={handleRoomAccess} />
        )}
      </main>
    </div>
  );
}
