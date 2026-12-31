import React, { useEffect, useState } from "react";
import { Feedback } from "./Feedback";
import { api, fields, context } from "./api";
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
        <Feedback tone="warning">{found.problem}</Feedback>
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
          {match === "yes" && (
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
          {match === "yes" && found.rooms.some((r) => r.problem) && (
            <div>
              <b>Unavailable rooms</b>
              {found.rooms
                .filter((r) => r.problem)
                .map((r) => (
                  <p key={r.id}>
                    {r.number} · {r.problem}
                  </p>
                ))}
            </div>
          )}
          {ready.length === 0 && <p>No room of this type is ready.</p>}
          <button
            className={match === "no" ? "danger" : ""}
            disabled={match === "yes" && ready.length === 0}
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
  const balance = out?.balance ?? stay.folio.balance;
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
      <div className="totals">
        {out && (
          <>
            <p>{out.note}</p>
            {out.charges.map((x, i) => (
              <div key={i} className="line">
                <span>
                  {x.description} · {x.date}
                </span>
                <span>{jod(x.amount)}</span>
              </div>
            ))}
          </>
        )}
        <div className="line">
          <span>Subtotal</span>
          <span>{jod(out?.total ?? stay.folio.subtotal)}</span>
        </div>
        <div className="line">
          <span>Tax ({stay.folio.tax_percent}%)</span>
          <span>
            {jod(
              out ? out.balance + stay.folio.paid - out.total : stay.folio.tax,
            )}
          </span>
        </div>
        <div className="line">
          <span>Grand total</span>
          <span>
            {jod(out ? out.balance + stay.folio.paid : stay.folio.total)}
          </span>
        </div>
        <div className="line">
          <span>Net payments received</span>
          <span>{jod(stay.folio.paid)}</span>
        </div>
        <b className="line">
          <span>{balance < 0 ? "To refund" : "Balance due"}</span>
          <span>{jod(Math.abs(balance))}</span>
        </b>
      </div>
      <a className="btn alt" href={"#billing/" + stay.booking.reference}>
        Open bill
      </a>
      {out ? (
        <>
          {out.timing === "Early" && (
            <label className="check">
              <input type="checkbox" name="early" required />
              The guest agreed to leave early.
            </label>
          )}
          <button>Check out</button>
        </>
      ) : (
        <Feedback>
          Checked out. Room {stay.room} is dirty and awaiting housekeeping.{" "}
          {balance > 0
            ? "Collect the remaining balance in Billing."
            : balance < 0
              ? "Review the refund in Billing."
              : "Bill settled."}
        </Feedback>
      )}
    </form>
  );
}

export default function FrontDesk({ run, param }) {
  const [attempt, setAttempt] = useState(0);
  const [tab, setTab] = useState(param ? "In house" : "Arrivals"),
    [term, setTerm] = useState(""),
    [success, setSuccess] = useState("");
  const [day, setDay] = useState(null),
    [found, setFound] = useState(null),
    [stay, setStay] = useState(null);
  const refresh = async () => setDay(await api("front-desk/today"));
  const refreshSaved = () =>
    refresh().catch(() => {
      throw new Error("Saved, but the lists could not be refreshed.");
    });
  useEffect(() => {
    run(async () => {
      await refresh();
      if (param) await open(param);
    });
  }, []);
  async function find(reference) {
    setSuccess("");
    setStay(null);
    setFound(null);
    setFound(await api("front-desk/arrivals/" + encodeURIComponent(reference)));
  }
  async function open(id) {
    setFound(null);
    setSuccess("");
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
      setAttempt((n) => n + 1);
      await find(found.reference).catch(() => {});
      throw e;
    }
    setFound(null);
    setStay(result);
    setSuccess(result.booking.guest + " checked in · Room " + result.room);
    await refreshSaved();
  }
  async function checkOut(data) {
    if (
      !confirm(
        "Complete checkout for room " +
          stay.room +
          " and send it to housekeeping?",
      )
    )
      return;
    setSuccess("");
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
  const items = {
    Arrivals: day?.arrivals || [],
    "In house": day?.stays || [],
    Departures:
      day?.stays.filter(
        (s) => s.overdue || s.booking.departure <= context.today,
      ) || [],
  };
  const filtered = items[tab].filter((x) => {
    const b = x.booking || x;
    return [b.guest, b.reference, x.room].some((t) =>
      t?.toLowerCase().includes(term.trim().toLowerCase()),
    );
  });
  function clearSelection() {
    setStay(null);
    setFound(null);
    setSuccess("");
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
      <div className="row">
        {Object.keys(items).map((k) => (
          <button
            key={k}
            aria-pressed={tab === k}
            className={tab === k ? "" : "alt"}
            onClick={() => {
              setTab(k);
              setTerm("");
              clearSelection();
            }}
          >
            {k} ({items[k].length})
          </button>
        ))}
      </div>
      <div className="grid split">
        <div className="card stack">
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const x = filtered[0];
              if (x) run(() => (x.booking ? open(x.id) : find(x.reference)));
              else if (term.trim()) run(() => find(term.trim()));
            }}
          >
            <label>
              Guest name, reference or room
              <input
                type="search"
                value={term}
                onChange={(e) => {
                  setTerm(e.target.value);
                  clearSelection();
                }}
              />
            </label>
            <button>
              {filtered.length
                ? "Open first match"
                : "Look up booking reference"}
            </button>
          </form>
          {!day ? (
            <p>Loading front desk…</p>
          ) : !filtered.length ? (
            <p>No matching {tab.toLowerCase()} records.</p>
          ) : null}
          <div className="choices">
            {filtered.map((x) => {
              const b = x.booking || x;
              return (
                <button
                  key={x.id}
                  className="alt"
                  onClick={() =>
                    run(() => (x.booking ? open(x.id) : find(x.reference)))
                  }
                >
                  <b>
                    {b.guest} · {x.room ? "Room " + x.room : b.room_type}
                  </b>
                  <span>
                    {b.reference} ·{" "}
                    {x.room
                      ? (x.overdue ? "Overdue " : "Leaves ") + b.departure
                      : b.arrival}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
        <div
          className="detail stack"
          key={found?.reference || stay?.id}
          ref={(el) => {
            if (el && (found || stay) && !el.dataset.open) {
              el.dataset.open = "1";
              el.scrollIntoView({ block: "start" });
            }
          }}
        >
          <Feedback>{success}</Feedback>
          {found && (
            <Arrival
              key={found.id + ":" + found.version + ":" + attempt}
              found={found}
              submit={submit(checkIn)}
            />
          )}
          {stay && (
            <StayCard key={stay.id} stay={stay} submit={submit(checkOut)} />
          )}
          {!found && !stay && (
            <div className="card stack">
              <h2>{tab === "Arrivals" ? "Check in" : "Stay & check-out"}</h2>
              <p>
                {tab === "Arrivals"
                  ? "Select a booking to verify identity and assign a ready room."
                  : "Select a stay to view its bill or check out."}
              </p>
              {day && (
                <div className="totals">
                  <div className="line">
                    <span>Waiting for check-in</span>
                    <b>{day.arrivals.length}</b>
                  </div>
                  <div className="line">
                    <span>Due to leave or overdue</span>
                    <b>{items.Departures.length}</b>
                  </div>
                  <div className="line">
                    <span>Overdue</span>
                    <b>{day.stays.filter((s) => s.overdue).length}</b>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
