import React from "react";

const events = {
  CLEANING_UPDATED: "Cleaning updated",
  ROOM_BLOCKED: "Blocked",
  BLOCK_CLEARED: "Returned to service",
  AUTO_CHECKOUT: "Guest checked out",
};
const time = (at) =>
  new Date(at * 1000).toLocaleString("en-GB", {
    timeZone: "Asia/Amman",
    dateStyle: "medium",
    timeStyle: "short",
  });
const condition = (s) =>
  s
    ? `${s.cleaning} · ${s.operational}${s.active ? "" : " · Inactive"}`
    : "New room";

// Read-only. Housekeeping and the manager see the same records.
export default function RoomHistory({ log, close }) {
  return (
    <div className="card stack">
      <h2>Room {log.number} history</h2>
      {log.history.length === 0 && <p>No changes are recorded.</p>}
      {log.history.map((h) => (
        <p key={h.id}>
          <b>{events[h.after.event] || "Room record saved"}</b> · {time(h.at)} ·{" "}
          {h.actor}
          <br />
          {condition(h.before)} → {condition(h.after)}
          {h.after.reason && ` · ${h.after.reason}`}
        </p>
      ))}
      <button className="alt" onClick={close}>
        Close history
      </button>
    </div>
  );
}
