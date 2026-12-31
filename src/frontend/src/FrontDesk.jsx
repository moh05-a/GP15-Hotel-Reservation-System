import React, { useEffect, useState } from "react";
import { api, fields } from "./api";
import { jod, when } from "./money";

function Booking({ b }) {
  return (
    <p>
      <b>{b.reference}</b> · {b.status}
      <br />
      {b.room_type} · {b.guests} guest(s) · {b.arrival} to {b.departure}
    </p>
  );
}

function Arrival({ found, submit }) {
  const [match, setMatch] = useState("");
  const ready = found.rooms.filter((r) => !r.problem);
  return (
    <form className="card stack" onSubmit={submit}>
      <h2>Arrival · {found.guest}</h2>
      <Booking b={found} />
      {found.problem ? (
        <p role="status">{found.problem}</p>
      ) : (
        <>
          <label>
            Compare the presented ID with “{found.guest}”
            <select
              name="match"
              required
              value={match}
              onChange={(e) => setMatch(e.target.value)}
            >
              <option value="">Choose a result</option>
              <option value="yes">The ID matches</option>
              <option value="no">The ID does not match</option>
            </select>
          </label>
          <p>Do not record the ID number or keep a picture of it.</p>
          {match !== "no" && (
            <label>
              Room
              <select name="room" required>
                <option value="">Choose a ready room</option>
                {found.rooms.map((r) => (
                  <option key={r.id} value={r.id} disabled={!!r.problem}>
                    {r.number}
                    {r.problem ? " · " + r.problem : " · Ready"}
                  </option>
                ))}
              </select>
            </label>
          )}
          {ready.length === 0 && <p>No room of this type is ready.</p>}
          <button
            className={match === "no" ? "danger" : ""}
            disabled={match !== "no" && ready.length === 0}
          >
            {match === "no" ? "Refuse arrival" : "Check in"}
          </button>
        </>
      )}
    </form>
  );
}

function StayCard({ stay, submit }) {
  const out = stay.checkout;
  return (
    <form className="card stack" onSubmit={submit}>
      <h2>
        Room {stay.room} · {stay.booking.guest}
      </h2>
      <Booking b={stay.booking} />
      <p>
        ID checked by {stay.verified_by}
        <br />
        Arrived {when(stay.checked_in_at)}
        {stay.checked_out_at && (
          <>
            <br />
            Departed {when(stay.checked_out_at)}
          </>
        )}
      </p>
      <h3>Folio · {stay.folio.status}</h3>
      {stay.folio.lines.map((x, i) => (
        <div key={i}>
          {x.date} · {x.description} · {jod(x.amount)}
        </div>
      ))}
      <b>Charges before tax: {jod(stay.folio.subtotal)}</b>
      {!out && (
        <p>
          Total with tax: {jod(stay.folio.total)} · Paid: {jod(stay.folio.paid)}
        </p>
      )}
      {out ? (
        <>
          <p role="status">{out.note}</p>
          {out.charges.map((x, i) => (
            <div key={i}>
              {x.date} · {x.description} · {jod(x.amount)}
            </div>
          ))}
          {out.charges.length > 0 && (
            <b>Charges after checkout: {jod(out.total)}</b>
          )}
          <b>Balance due with tax: {jod(out.balance)}</b>
          {out.timing === "Early" && (
            <label className="check">
              <input type="checkbox" name="early" required />
              The guest agreed to leave early.
            </label>
          )}
          <button>Check out</button>
        </>
      ) : (
        <p role="status">
          Checked out. The room was marked Dirty at checkout.{" "}
          {stay.folio.balance > 0
            ? `Balance due: ${jod(stay.folio.balance)}. Take the payment in Billing.`
            : "Nothing is due."}
        </p>
      )}
    </form>
  );
}

export default function FrontDesk({ run }) {
  const [day, setDay] = useState(null),
    [found, setFound] = useState(null),
    [stay, setStay] = useState(null);
  const refresh = async () => setDay(await api("front-desk/today"));
  const refreshSaved = () =>
    refresh().catch(() => {
      throw new Error("Saved, but the lists could not be refreshed.");
    });
  useEffect(() => {
    run(refresh);
  }, []);
  async function find(reference) {
    setStay(null);
    setFound(null);
    setFound(await api("front-desk/arrivals/" + encodeURIComponent(reference)));
  }
  async function open(id) {
    setFound(null);
    setStay(await api("front-desk/stays/" + id));
  }
  const submit = (fn) => (e) => {
    e.preventDefault();
    const data = fields(e);
    run(() => fn(data));
  };
  async function checkIn(data) {
    let result;
    try {
      result = await api("front-desk/reservations/" + found.id + "/check-in", {
        version: found.version,
        ...(data.match === "yes"
          ? { room_id: Number(data.room), verified: true }
          : { verified: false }),
      });
    } catch (e) {
      // Reload the booking and clear the form, so the ID is compared again.
      await find(found.reference).catch(() => {});
      throw e;
    }
    setFound(null);
    setStay(result);
    await refreshSaved();
  }
  async function checkOut(data) {
    try {
      setStay(
        await api("front-desk/stays/" + stay.id + "/check-out", {
          expected_total: stay.checkout.total,
          expected_balance: stay.checkout.balance,
          early_confirmed: data.early === "on",
        }),
      );
    } catch (e) {
      // Show the current charges next to the reason for the refusal.
      await open(stay.id).catch(() => {});
      throw e;
    }
    await refreshSaved();
  }
  return (
    <section className="stack">
      <small>Reception · Arrivals and departures</small>
      <h1>Front desk</h1>
      {day?.shortages.length > 0 && (
        <p className="card">
          <b>Room shortage: {day.shortages.join(", ")}.</b> Bookings need more
          rooms than are usable. Tell the manager before the guests arrive.
        </p>
      )}
      <div className="grid">
        <div className="stack">
          <form
            className="card stack"
            onSubmit={submit((d) => find(d.reference))}
          >
            <label>
              Booking reference
              <input name="reference" required maxLength={40} />
            </label>
            <button>Find booking</button>
          </form>
          <div className="card stack">
            <h2>Arrivals</h2>
            {day?.arrivals.length === 0 && <p>No arrivals waiting.</p>}
            {day?.arrivals.map((b) => (
              <button
                key={b.id}
                className="alt"
                onClick={() => run(() => find(b.reference))}
              >
                {b.guest} · {b.room_type} · {b.arrival}
              </button>
            ))}
          </div>
          <div className="card stack">
            <h2>In house</h2>
            {day?.stays.length === 0 && <p>No active stays.</p>}
            {day?.stays.map((s) => (
              <button
                key={s.id}
                className="alt"
                onClick={() => run(() => open(s.id))}
              >
                Room {s.room} · {s.booking.guest} ·{" "}
                {s.overdue ? "OVERDUE since" : "leaves"} {s.booking.departure}
              </button>
            ))}
          </div>
        </div>
        {found && (
          <Arrival key={found.id} found={found} submit={submit(checkIn)} />
        )}
        {stay && (
          <StayCard key={stay.id} stay={stay} submit={submit(checkOut)} />
        )}
        {!found && !stay && (
          <div className="card">
            <h2>Start here</h2>
            <p>Choose an arrival or a guest in house.</p>
          </div>
        )}
      </div>
    </section>
  );
}
