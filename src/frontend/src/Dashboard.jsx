import React, { useEffect, useState } from "react";
import { CalendarDays, History, RefreshCw } from "lucide-react";
import { api, fields, plus } from "./api";
import RoomHistory from "./RoomHistory";

const readiness = [
  ["inspected", "Inspected"],
  ["clean", "Clean"],
  ["dirty", "Dirty"],
  ["occupied", "Occupied"],
  ["out_of_order", "Out of order"],
];
const day = (d) =>
  new Date(d + "T00:00Z").toLocaleDateString("en-GB", {
    timeZone: "UTC",
    dateStyle: "medium",
  });

function Metric({ name, value, note }) {
  return (
    <div className="card stack metric">
      <small>{name}</small>
      <h2>{value}</h2>
      <p>{note}</p>
    </div>
  );
}

export default function Dashboard({ run }) {
  const [data, setData] = useState(null),
    [week, setWeek] = useState(null),
    [rooms, setRooms] = useState([]),
    [log, setLog] = useState(null);
  const show = (start, end) =>
    run(async () =>
      setData(
        await api(`dashboard/metrics?start_date=${start}&end_date=${end}`),
      ),
    );
  // Without dates the server uses the hotel's own today, also after midnight.
  async function today() {
    const current = await api("dashboard/metrics");
    setData(current);
    setWeek(await latest(current));
  }
  const latest = (current) =>
    api(
      "dashboard/metrics?start_date=" +
        plus(current.start_date, -6) +
        "&end_date=" +
        current.end_date,
    );
  const showToday = () => run(today);
  const showWeek = () =>
    run(async () => setData(await latest(await api("dashboard/metrics"))));
  useEffect(() => {
    run(async () => {
      await today();
      setRooms((await api("rooms")).rooms);
    });
  }, []);
  const recent =
    week &&
    week.end_date === data?.end_date &&
    data.start_date === plus(week.end_date, -1);
  const points = recent ? week.trend : data?.trend;
  function openHistory(e) {
    e.preventDefault();
    const room = rooms.find((r) => r.id === Number(fields(e).room));
    run(async () => {
      const d = await api(`housekeeping/${room.id}/history`);
      setLog({ number: room.number, ...d });
    });
  }
  function choose(e) {
    e.preventDefault();
    const f = fields(e);
    show(f.start, f.end);
  }
  return (
    <section className="stack">
      <small>Hotel operations</small>
      <h1>Dashboard</h1>
      {!data && <p>Loading hotel metrics…</p>}
      {data && (
        <>
          <form
            key={data.start_date + data.end_date}
            className="card row"
            style={{ alignItems: "end" }}
            onSubmit={choose}
          >
            <label>
              From
              <input
                type="date"
                name="start"
                required
                defaultValue={data.start_date}
              />
            </label>
            <label>
              End date (exclusive)
              <input
                type="date"
                name="end"
                required
                defaultValue={data.end_date}
              />
            </label>
            <button>
              <CalendarDays />
              Show period
            </button>
            <button type="button" className="alt" onClick={showToday}>
              <RefreshCw />
              Today
            </button>
            <button type="button" className="alt" onClick={showWeek}>
              Last 7 nights
            </button>
          </form>
          <p role="status">
            Showing {day(data.start_date)} to {day(data.end_date)}, end date not
            included. Occupancy and revenue count nights up to tonight only.
          </p>
          <div
            className="grid"
            style={{
              gridTemplateColumns:
                "repeat(auto-fit, minmax(min(230px, 100%), 1fr))",
            }}
          >
            <Metric
              name="Occupancy"
              value={
                data.occupancy_rate === null
                  ? "Unavailable"
                  : data.occupancy_rate + "%"
              }
              note={
                data.occupancy_rate === null
                  ? "No usable room-nights are recorded in this period."
                  : `${data.occupied_room_nights} of ${data.eligible_room_nights} usable room-nights`
              }
            />
            <Metric
              name="Earned revenue"
              value={
                data.recognized_revenue === null
                  ? "Unavailable"
                  : data.recognized_revenue + " JOD"
              }
              note={
                data.recognized_revenue === null
                  ? "This period has not started yet."
                  : "Folio charges before tax. Payments are not included."
              }
            />
            <Metric
              name="Expected arrivals"
              value={data.expected_arrivals}
              note="Confirmed bookings not checked in yet"
            />
            <Metric
              name="Expected departures"
              value={data.expected_departures}
              note="Guests in the hotel due to leave"
            />
          </div>
          {points?.length ? (
            <div className="grid">
              <Chart rows={points} field="occupancy" title="Occupancy" />
              <Chart rows={points} field="revenue" title="Earned revenue" />
            </div>
          ) : (
            <p>No recorded nights in this period yet.</p>
          )}
          {data.room_shortages.length > 0 && (
            <p className="card">
              <b>Room shortage: {data.room_shortages.join(", ")}.</b> Bookings
              need more rooms than are usable.
            </p>
          )}
          <div className="card stack">
            <small>Live status</small>
            <h2>Room readiness</h2>
            <div className="row">
              {readiness.map(([key, name]) => (
                <div key={key}>
                  <h3>{data.room_readiness[key]}</h3>
                  <p>{name}</p>
                </div>
              ))}
            </div>
            <p>
              <b>Overdue departures: {data.overdue_departures}.</b> Guests still
              checked in after 12:00 on their departure date.
            </p>
          </div>
          <form
            className="card row"
            style={{ alignItems: "end" }}
            onSubmit={openHistory}
          >
            <label>
              Room history
              <select name="room" required>
                <option value="">Choose a room</option>
                {rooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.number}
                  </option>
                ))}
              </select>
            </label>
            <button className="alt">
              <History />
              Show history
            </button>
          </form>
          {log && <RoomHistory log={log} close={() => setLog(null)} />}
        </>
      )}
    </section>
  );
}

function Chart({ rows, field, title }) {
  const percent = field === "occupancy";
  const max = percent
    ? 100
    : Math.max(1, ...rows.map((r) => Math.abs(Number(r[field]))));
  return (
    <article className="card stack">
      <h2>{title}</h2>
      <p>
        {day(rows[0].day)} – {day(rows.at(-1).day)} · Nightly
        {!percent && " JOD"}
      </p>
      <div className="chart">
        {rows.map((r) => {
          const v = r[field],
            label = v === null ? "N/A" : v + (percent ? "%" : "");
          return (
            <div key={r.day} className="column" title={r.day + " · " + label}>
              <b>{label}</b>
              <div className="track">
                {v !== null && (
                  <div
                    className={
                      percent ? "green" : Number(v) < 0 ? "negative" : "gold"
                    }
                    style={{ height: (Math.abs(Number(v)) / max) * 100 + "%" }}
                  />
                )}
              </div>
              <span>{r.day.slice(5)}</span>
            </div>
          );
        })}
      </div>
    </article>
  );
}
