import React, { useState } from "react";
import { api, fields, key, context } from "./api";
import { Feedback } from "./Feedback";
import { Credentials } from "./Booking";
export default function BookingChanges({ user, run }) {
  const [auth, setAuth] = useState(),
    [stay, setStay] = useState(),
    [reset, setReset] = useState(),
    [notice, setNotice] = useState(""),
    [quote, setQuote] = useState(null);
  function display(s, msg = "") {
    setStay(s);
    setNotice(msg);
    setQuote(null);
  }
  function lookup(e) {
    e.preventDefault();
    const data = fields(e);
    run(async () => {
      const s = await api("bookings/view", data);
      setAuth(data);
      setReset(null);
      display(s);
    });
  }
  async function saved(r, prefix, amount) {
    if (amount > 0) {
      const fresh = await api("bookings/view", auth).catch(() => null);
      const pending = !fresh || fresh.refund_pending;
      display(fresh || r, [
        pending ? "warning" : "success",
        prefix +
          (pending ? " Refund pending · " : " Refunded · ") +
          amount +
          " JOD.",
      ]);
    } else
      display(r, [
        "success",
        prefix +
          (r.difference > 0
            ? " Payment successful · " + r.difference + " JOD."
            : ""),
      ]);
  }
  function change(e) {
    e.preventDefault();
    const data = fields(e);
    run(async () => {
      const r = await api("bookings/change", {
        ...auth,
        ...data,
        party: Number(data.party),
        version: stay.version,
        request_id: key(),
      });
      if (r.payment) {
        setNotice([
          r.payment === "Failed" ? "error" : "warning",
          (r.payment === "Failed"
            ? "Payment declined"
            : r.payment === "Reversed"
              ? "Payment reversed"
              : "Payment needs review. Contact reception") +
            ". Original booking preserved.",
        ]);
        return;
      }
      await saved(
        r,
        "Booking saved.",
        r.difference.startsWith("-") ? r.difference.slice(1) : 0,
      );
    });
  }
  function cancel() {
    if (
      !confirm(
        "Cancel this booking? Full refund only with at least 24 hours’ notice.",
      )
    )
      return;
    run(async () => {
      const r = await api("bookings/cancel", {
        ...auth,
        version: stay.version,
        request_id: key(),
      });
      await saved(
        r,
        Number(r.refund)
          ? "Booking cancelled."
          : "Booking cancelled. No refund due.",
        r.refund,
      );
    });
  }
  function estimate(e) {
    const f = fields(e),
      nights = (Date.parse(f.departure) - Date.parse(f.arrival)) / 86400000;
    if (nights > 0) {
      const delta =
        BigInt(nights) * BigInt(stay.rate.replace(".", "")) -
        BigInt(stay.total.replace(".", ""));
      const magnitude = delta < 0n ? -delta : delta;
      setQuote(
        (delta < 0n ? "-" : "") +
          String(magnitude / 1000n) +
          "." +
          String(magnitude % 1000n).padStart(3, "0"),
      );
    } else setQuote(null);
  }
  return (
    <section className="stack">
      <small>{user ? "Reception" : "Guest access"} · One reservation</small>
      <h1>Manage booking</h1>
      {!stay ? (
        <form className="card stack" onSubmit={lookup}>
          <label>
            Booking reference
            <input
              required
              name="reference"
              placeholder="DA-…"
              autoComplete="off"
            />
          </label>
          {!user && (
            <label>
              Secret access code
              <input required type="password" name="code" autoComplete="off" />
            </label>
          )}
          <button>View booking</button>
        </form>
      ) : (
        <>
          <div className="row">
            <b>
              {stay.reference} · {stay.status}
            </b>
            <button
              className="alt"
              onClick={() => {
                setAuth(null);
                display(null);
                setReset(null);
              }}
            >
              Close booking
            </button>
          </div>
          {notice && !stay.can_cancel && (
            <Feedback tone={notice[0]}>{notice[1]}</Feedback>
          )}
          <div className="grid">
            <div className="card stack">
              <h2>{stay.room}</h2>
              <p>
                {stay.arrival} — {stay.departure} · {stay.party} guests
              </p>
              <p>{stay.contact}</p>
              <h3>{stay.total} JOD</h3>
              {stay.can_cancel && (
                <>
                  <p>
                    {stay.can_move
                      ? "Cancellation currently qualifies for a full refund."
                      : "Cancellation is still possible, with no refund."}{" "}
                    The cutoff is 24 hours before 14:00 in Amman.
                  </p>
                  <button className="danger" onClick={cancel}>
                    Cancel booking
                  </button>
                </>
              )}
              {user && stay.status === "Confirmed" && (
                <form
                  className="stack"
                  onSubmit={(e) => {
                    e.preventDefault();
                    run(async () => {
                      if (
                        !confirm(
                          "Replace the code and invalidate the previous one?",
                        )
                      )
                        return;
                      const r = await api("bookings/reset", {
                        ...auth,
                        verified: true,
                      });
                      setReset(r);
                      display(await api("bookings/view", auth));
                    });
                  }}
                >
                  <label className="check">
                    <input type="checkbox" required />I verified this guest’s ID
                    and booking details in person.
                  </label>
                  <button className="alt">Replace access code</button>
                </form>
              )}
              {reset && <Credentials value={reset} />}
            </div>
            {stay.can_cancel && (
              <form
                key={stay.version}
                className="card stack"
                onSubmit={change}
                onChange={(e) => {
                  setNotice("");
                  estimate(e);
                }}
              >
                <h2>Change your stay</h2>
                <div className="row">
                  <label>
                    Check-in
                    <input
                      required
                      type="date"
                      name="arrival"
                      min={context.today}
                      readOnly={!stay.can_move}
                      defaultValue={stay.arrival}
                    />
                  </label>
                  <label>
                    Check-out
                    <input
                      required
                      type="date"
                      name="departure"
                      readOnly={!stay.can_move}
                      defaultValue={stay.departure}
                    />
                  </label>
                </div>
                <label>
                  Guests
                  <input
                    type="number"
                    min="1"
                    required
                    name="party"
                    defaultValue={stay.party}
                  />
                </label>
                <label>
                  Booking email
                  <input
                    type="email"
                    name="contact"
                    required
                    defaultValue={stay.contact}
                  />
                </label>
                {quote > 0 && (
                  <label>
                    Simulated payment · +{quote} JOD
                    <select required name="mode" defaultValue="">
                      <option disabled value="">
                        Select an outcome
                      </option>
                      <option value="approve">
                        Approve additional payment
                      </option>
                      <option value="decline">Simulate decline</option>
                      <option value="uncertain">
                        Simulate uncertain payment
                      </option>
                    </select>
                  </label>
                )}
                {quote < 0 && <p>Estimated refund · {quote.slice(1)} JOD</p>}
                {notice && <Feedback tone={notice[0]}>{notice[1]}</Feedback>}
                <button>Save changes</button>
              </form>
            )}
          </div>
        </>
      )}
    </section>
  );
}
