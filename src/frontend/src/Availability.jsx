import React, { useEffect, useRef, useState } from "react";
import {
  Users,
  Search,
  ArrowRight,
  Minus,
  Plus,
  MapPin,
  CalendarDays,
  BedDouble,
} from "lucide-react";
import { api, fields, context, plus } from "./api";

const rooms = [
  "Standard Single",
  "Courtyard King",
  "Terrace Twin",
  "Deluxe King",
  "Family Room",
  "Panorama Suite",
];
export function Photo({ name }) {
  const index = rooms.indexOf(name);
  return (
    <img
      className="photo"
      alt={index < 0 ? "Dara Hotel terrace" : name + " interior"}
      src={index < 0 ? "/amman.webp" : "/room-" + index + ".webp"}
    />
  );
}

export default function Availability({ run, user, choose, hold }) {
  const [types, setTypes] = useState(null),
    [results, setResults] = useState(null),
    [query, setQuery] = useState(null);
  const [date, setDate] = useState(""),
    [leave, setLeave] = useState(""),
    [party, setParty] = useState(1),
    [type, setType] = useState("");
  const finder = useRef(null),
    heading = useRef(null);
  useEffect(() => {
    run(async () =>
      setTypes((await api("types")).sort((a, b) => a.rate - b.rate)),
    );
  }, []);
  useEffect(() => {
    if (results) heading.current.scrollIntoView({ block: "start" });
  }, [results]);
  function submit(e) {
    e.preventDefault();
    const values = fields(e);
    if (!values.type_id) delete values.type_id;
    run(async () => {
      setResults(null);
      setQuery(values);
      setResults(await api("availability?" + new URLSearchParams(values)));
    });
  }
  function selectRoom(t) {
    if (results) {
      choose({
        type_id: t.id,
        room: t.name,
        total: t.total,
        arrival: query.arrival,
        departure: query.departure,
        party: Number(query.party),
      });
    } else {
      setType(String(t.id));
      finder.current.scrollIntoView({ block: "center" });
      finder.current.elements.arrival.focus({ preventScroll: true });
    }
  }
  function step(n) {
    setParty((v) => Math.min(100, Math.max(1, Number(v) + n)));
    setResults(null);
  }
  const nights =
    query &&
    (Date.parse(query.departure) - Date.parse(query.arrival)) / 86400000;
  return (
    <section className="catalog">
      {user ? (
        <h1>New booking</h1>
      ) : (
        <div className="landscape">
          <div>
            <p className="eyebrow">
              <MapPin />
              Amman, Jordan
            </p>
            <h1>
              Stay in the hills
              <br />
              of Amman.
            </h1>
          </div>
        </div>
      )}
      <form
        className="card finder"
        ref={finder}
        onSubmit={submit}
        onChange={() => setResults(null)}
      >
        <label>
          <span>
            <CalendarDays />
            Check-in
          </span>
          <input
            type="date"
            required
            name="arrival"
            min={context.today}
            value={date}
            onChange={(e) => {
              const d = e.target.value;
              setDate(d);
              if (d && leave && d >= leave) setLeave(plus(d, 1));
            }}
          />
        </label>
        <label>
          <span>
            <CalendarDays />
            Check-out
          </span>
          <input
            type="date"
            required
            name="departure"
            min={plus(date || context.today, 1)}
            max={date ? plus(date, 365) : undefined}
            value={leave}
            onChange={(e) => setLeave(e.target.value)}
          />
        </label>
        <div className="guestCount">
          <span>
            <Users />
            Guests
          </span>
          <div className="counter">
            <button
              type="button"
              aria-label="Remove guest"
              disabled={party <= 1}
              onClick={() => step(-1)}
            >
              <Minus />
            </button>
            <input
              type="number"
              name="party"
              min="1"
              max="100"
              required
              aria-label="Guests"
              value={party}
              onChange={(e) => setParty(e.target.value)}
            />
            <button
              type="button"
              aria-label="Add guest"
              disabled={party >= 100}
              onClick={() => step(1)}
            >
              <Plus />
            </button>
          </div>
        </div>
        <label>
          <span>
            <BedDouble />
            Room type
          </span>
          <select
            name="type_id"
            value={type}
            onChange={(e) => setType(e.target.value)}
          >
            <option value="">All rooms</option>
            {types?.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        </label>
        <button>
          <Search />
          Check availability
        </button>
      </form>
      <div className="catalogHeading" ref={heading}>
        <div>
          <small>
            {results
              ? query.arrival + " — " + query.departure
              : "The collection"}
          </small>
          <h2>
            {results
              ? results.length
                ? "Available rooms"
                : "No matching rooms"
              : "Rooms & suites"}
          </h2>
        </div>
        {results ? (
          <button
            className="alt"
            onClick={() => {
              setType("");
              setResults(null);
            }}
          >
            Browse all rooms
          </button>
        ) : (
          <p>Standard rates per night. Select dates to see availability.</p>
        )}
      </div>
      {results && (
        <p className="terms">
          Accommodation is paid at booking. Tax and any extras are calculated on
          the hotel bill.
        </p>
      )}
      {!types && <p>Loading rooms…</p>}
      {(results || types)?.length === 0 && (
        <div className="card stack">
          <p>Try different dates, fewer guests or another room type.</p>
          <button
            onClick={() => {
              setType("");
              finder.current.elements.arrival.focus();
            }}
          >
            Adjust search
          </button>
        </div>
      )}
      <div className="grid">
        {(results || types)?.map((t) => (
          <article className="card room" key={t.id}>
            <Photo name={t.name} />
            <div className="stack">
              <small>
                <Users />
                Up to {t.capacity} {t.capacity === 1 ? "guest" : "guests"}
                {results && " · " + t.remaining + " left"}
              </small>
              <h3>{t.name}</h3>
              <p>{t.description}</p>
              <b>
                {t.rate} JOD <span>/ night</span>
              </b>
              {results && (
                <strong>
                  {nights} {nights === 1 ? "night" : "nights"} · {t.total} JOD
                  total
                </strong>
              )}
              <button
                className={results ? "" : "alt"}
                onClick={() => selectRoom(t)}
              >
                {results
                  ? hold
                    ? "Resume current hold"
                    : "Reserve"
                  : "Check availability"}
                <ArrowRight />
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
