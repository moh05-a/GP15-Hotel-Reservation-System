import React, { useState } from "react";

export default function RoomList({ rooms, children }) {
  const [filter, setFilter] = useState({});
  const fields = {
    type: ["Room type", ...new Set(rooms.map((r) => r.type))],
    occupancy: ["Occupancy", "Occupied", "Vacant"],
    cleaning: ["Cleaning", "Inspected", "Clean", "Dirty"],
    operational: ["Operation", "InService", "OutOfOrder"],
    active: ["Inventory", "Active", "Inactive"],
  };
  const visible = rooms.filter((r) =>
    Object.entries(filter).every(([field, value]) => {
      if (!value) return true;
      if (field === "number")
        return r.number.toLowerCase().includes(value.toLowerCase());
      if (field === "occupancy") return r.occupied === (value === "Occupied");
      if (field === "active") return r.active === (value === "Active");
      return r[field] === value;
    }),
  );
  const input = (field) => ({
    value: filter[field] || "",
    onChange: (e) => setFilter({ ...filter, [field]: e.target.value }),
  });
  return (
    <>
      <div className="row filters">
        <label>
          Room number
          <input type="search" placeholder="e.g. 101" {...input("number")} />
        </label>
        {Object.entries(fields).map(([field, [label, ...options]]) => (
          <label key={field}>
            {label}
            <select {...input(field)}>
              <option value="">All</option>
              {options.map((v) => (
                <option key={v} value={v}>
                  {v.replace(/([a-z])([A-Z])/g, "$1 $2")}
                </option>
              ))}
            </select>
          </label>
        ))}
        <button className="quiet" onClick={() => setFilter({})}>
          Reset filters
        </button>
      </div>
      <p aria-live="polite">
        {visible.length
          ? visible.length + " of " + rooms.length + " rooms"
          : "No matching rooms."}
      </p>
      <div className="inventory">
        {visible.map((r) => {
          const status = !r.active
            ? "Inactive"
            : r.operational === "OutOfOrder"
              ? "Out of order"
              : r.occupied
                ? "Occupied"
                : r.cleaning === "Clean"
                  ? "Awaiting inspection"
                  : r.cleaning === "Inspected"
                    ? "Ready"
                    : "Dirty";
          return (
            <article key={r.id}>
              <div>
                <b>Room {r.number}</b>
                <p>{r.type}</p>
              </div>
              <div>
                <span className="badge" data-status={status}>
                  {status}
                </span>
                <p>
                  {r.occupied ? "Occupied" : "Vacant"} · {r.cleaning} ·{" "}
                  {r.operational === "InService"
                    ? "In service"
                    : "Out of order"}
                </p>
                {r.reason && (
                  <p>
                    {r.reason} {r.expected_end && "until " + r.expected_end}
                  </p>
                )}
              </div>
              <div className="tools">{children(r)}</div>
            </article>
          );
        })}
      </div>
    </>
  );
}
