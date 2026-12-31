import React, { useEffect, useState } from "react";
import { Ban, Check, ClipboardCheck, History, Undo2, Wrench } from "lucide-react";
import { api, fields } from "./api";

// The work lists hold only rooms that can be changed now.
const open = (r) => r.active && !r.occupied && r.operational === "InService";
const filters = {
  All: () => true,
  Dirty: (r) => open(r) && r.cleaning === "Dirty",
  "To inspect": (r) => open(r) && r.cleaning === "Clean",
  Ready: (r) => !r.problem,
  "Out of order": (r) => r.operational === "OutOfOrder",
};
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

export default function Housekeeping({ run }) {
  const [rooms, setRooms] = useState([]),
    [shortages, setShortages] = useState([]),
    [filter, setFilter] = useState("All"),
    [blocking, setBlocking] = useState(null),
    [log, setLog] = useState(null),
    [message, setMessage] = useState("");
  const load = async () => {
    const d = await api("housekeeping");
    setRooms(d.rooms);
    setShortages(d.shortages);
  };
  useEffect(() => {
    run(load);
  }, []);
  function change(room, field, body) {
    setMessage("");
    run(async () => {
      const r = await api(`housekeeping/${room.id}/${field}`, body, "PUT");
      setBlocking(null);
      setLog(null);
      setMessage(`Room ${r.number} is now ${r.cleaning} and ${r.operational}.`);
      await load();
    });
  }
  function block(e) {
    e.preventDefault();
    const f = fields(e);
    change(blocking, "operation", {
      operational: "OutOfOrder",
      reason: f.reason,
      expected_end: f.expected_end || null,
    });
  }
  const shown = rooms.filter(filters[filter]);
  return (
    <section className="stack">
      <small>HousekeepingStaff · Room readiness</small>
      <h1>Housekeeping</h1>
      <div className="row">
        {Object.entries(filters).map(([name, match]) => (
          <button
            key={name}
            className={filter === name ? "" : "alt"}
            aria-pressed={filter === name}
            onClick={() => setFilter(name)}
          >
            {name} ({rooms.filter(match).length})
          </button>
        ))}
      </div>
      {shortages.length > 0 && (
        <p className="card">
          <b>Room shortage: {shortages.join(", ")}.</b> Bookings need more rooms
          than are usable. Tell the front desk and the manager. This message
          stays until the shortage is resolved.
        </p>
      )}
      {message && <p role="status">{message}</p>}
      {blocking && (
        <form key={blocking.id} className="card stack" onSubmit={block}>
          <h2>Block room {blocking.number}</h2>
          <div className="row">
            <label>
              Reason
              <input name="reason" required maxLength="240" autoFocus />
            </label>
            <label>
              Expected end (optional)
              <input name="expected_end" type="date" />
            </label>
          </div>
          <div className="row">
            <button className="danger">
              <Ban />
              Block room
            </button>
            <button
              type="button"
              className="alt"
              onClick={() => setBlocking(null)}
            >
              Cancel
            </button>
          </div>
        </form>
      )}
      {log && (
        <div className="card stack">
          <h2>Room {log.number} history</h2>
          {log.history.map((h) => (
            <p key={h.id}>
              <b>{events[h.after.event] || "Room record saved"}</b> ·{" "}
              {time(h.at)} · {h.actor}
              <br />
              {condition(h.before)} → {condition(h.after)}
              {h.after.reason && ` · ${h.after.reason}`}
            </p>
          ))}
          <button className="alt" onClick={() => setLog(null)}>
            Close history
          </button>
        </div>
      )}
      {!shown.length && <p>No rooms in this list.</p>}
      <div className="grid">
        {shown.map((r) => {
          const free = r.active && !r.occupied;
          const cleanable = open(r);
          return (
            <div className="card stack" key={r.id}>
              <small>
                {r.active ? "Active" : "Inactive"} ·{" "}
                {r.occupied ? "Occupied" : "Vacant"}
              </small>
              <h3>Room {r.number}</h3>
              <p>
                {r.type}
                <br />
                Cleaning: <b>{r.cleaning}</b>
                <br />
                Operation: <b>{r.operational}</b>
                {r.reason && (
                  <>
                    <br />
                    {r.reason}
                    {r.expected_end && ` (expected until ${r.expected_end})`}
                  </>
                )}
              </p>
              <p>{r.problem || "Ready for check-in."}</p>
              {cleanable && r.cleaning === "Dirty" && (
                <button
                  onClick={() => change(r, "cleaning", { cleaning: "Clean" })}
                >
                  <Check />
                  Mark {r.number} clean
                </button>
              )}
              {cleanable && r.cleaning === "Clean" && (
                <>
                  <button
                    onClick={() =>
                      change(r, "cleaning", { cleaning: "Inspected" })
                    }
                  >
                    <ClipboardCheck />
                    Pass inspection {r.number}
                  </button>
                  <button
                    className="alt"
                    onClick={() => change(r, "cleaning", { cleaning: "Dirty" })}
                  >
                    <Undo2 />
                    Needs cleaning {r.number}
                  </button>
                </>
              )}
              {cleanable && (
                <button
                  className="alt"
                  onClick={() => {
                    setBlocking(r);
                    setLog(null);
                    setMessage("");
                    window.scrollTo(0, 0);
                  }}
                >
                  <Ban />
                  Block {r.number}
                </button>
              )}
              {free && r.operational === "OutOfOrder" && (
                <button
                  onClick={() =>
                    change(r, "operation", { operational: "InService" })
                  }
                >
                  <Wrench />
                  Return {r.number} to service
                </button>
              )}
              <button
                className="quiet"
                onClick={() =>
                  run(async () => {
                    const d = await api(`housekeeping/${r.id}/history`);
                    setBlocking(null);
                    setLog({ number: r.number, ...d });
                    window.scrollTo(0, 0);
                  })
                }
              >
                <History />
                History {r.number}
              </button>
            </div>
          );
        })}
      </div>
    </section>
  );
}
