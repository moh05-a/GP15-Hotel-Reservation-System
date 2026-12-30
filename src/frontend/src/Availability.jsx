import React, { useEffect, useState } from "react";
import { Users, Search, ArrowRight } from "lucide-react";
import { api, fields, context, plus } from "./api";
import Skyline from "./Skyline";
export default function Availability({ run, canBook = false }) {
  const [types, setTypes] = useState([]),
    [results, setResults] = useState(null),
    [query, setQuery] = useState(null),
    [date, setDate] = useState(plus(context.today, 1)),
    [leave, setLeave] = useState(plus(context.today, 3));
  useEffect(() => {
    run(async () => setTypes(await api("types")));
  }, []);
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
  function choose(t) {
    sessionStorage.setItem(
      "criteria",
      JSON.stringify({
        type_id: t.id,
        room: t.name,
        total: t.total,
        arrival: query.arrival,
        departure: query.departure,
        party: Number(query.party),
      }),
    );
    location.hash = "reserve";
  }
  return (
    <section className="stack">
      <div className="landscape">
        <Skyline />
        <div>
          <p className="eyebrow">Boutique stays · Amman, Jordan</p>
          <h1>
            Stay in the hills
            <br />
            of Amman.
          </h1>
        </div>
      </div>
      <form
        className="card finder"
        onSubmit={submit}
        onChange={() => setResults(null)}
      >
        <label>
          Check-in
          <input
            type="date"
            required
            name="arrival"
            min={context.today}
            value={date}
            onChange={(e) => {
              const d = e.target.value;
              setDate(d);
              if (d && d >= leave) setLeave(plus(d, 1));
            }}
          />
        </label>
        <label>
          Check-out
          <input
            type="date"
            required
            name="departure"
            min={date ? plus(date, 1) : context.today}
            value={leave}
            onChange={(e) => setLeave(e.target.value)}
          />
        </label>
        <label>
          Guests
          <input
            type="number"
            name="party"
            defaultValue="2"
            min="1"
            max="100"
            required
          />
        </label>
        <label>
          Room type
          <select name="type_id">
            <option value="">All rooms</option>
            {types.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        </label>
        <button>
          <Search />
          Search rooms
        </button>
      </form>
      <h2>
        {results === null
          ? "Explore our rooms"
          : results.length + " available room types"}
      </h2>
      {results?.length === 0 && (
        <p>Try another date range, room type or guest count.</p>
      )}
      <div className="grid">
        {(results || types).map((t) => (
          <article className="card stack room" key={t.id}>
            <small>
              <Users /> Sleeps {t.capacity}
              {results ? " · " + t.remaining + " available" : ""}
            </small>
            <h3>{t.name}</h3>
            <p>{t.description}</p>
            <b>
              {t.rate} JOD <span> / night</span>
            </b>
            {results && (
              <>
                <p>Stay total · {t.total} JOD</p>
                {canBook && (
                  <button onClick={() => choose(t)}>
                    Reserve <ArrowRight />
                  </button>
                )}
              </>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
