import React, { useEffect, useState } from "react";
import { Clock3 } from "lucide-react";
import { Details } from "./Guests";
import { api, fields, key } from "./api";

export function Credentials({ value }) {
  return (
    <div className="card stack">
      <small>Save these details now</small>
      <h2>Booking access</h2>
      <p>
        The secret code appears only once. Keep both details to view or change
        this stay.
      </p>
      <label>
        Booking reference<code>{value.reference}</code>
      </label>
      <label>
        Secret access code<code>{value.code}</code>
      </label>
    </div>
  );
}
function Timer({ hold, stop }) {
  const [left, setLeft] = useState(Math.max(0, hold.expires_at - hold.now));
  useEffect(() => {
    const end = Date.now() + 1000 * (hold.expires_at - hold.now);
    const timer = setInterval(() => {
      const n = Math.max(0, Math.ceil((end - Date.now()) / 1000));
      setLeft(n);
      if (!n) {
        clearInterval(timer);
        stop();
      }
    }, 250);
    return () => clearInterval(timer);
  }, [hold]);
  return (
    <h2>
      <Clock3 /> {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}{" "}
      remaining
    </h2>
  );
}
export default function Booking({ run, user }) {
  const [pick, setPick] = useState(() =>
    JSON.parse(sessionStorage.getItem("criteria") || "null"),
  );
  const [hold, setHold] = useState(),
    [result, setResult] = useState(),
    [note, setNote] = useState("");
  const [request] = useState(key),
    [attempt, setAttempt] = useState(key);
  useEffect(() => {
    run(async () => setHold(await api("holds/current")));
  }, []);
  function clear() {
    setPick(null);
    sessionStorage.removeItem("criteria");
    setHold(null);
  }
  function reserve(e) {
    e.preventDefault();
    const { guest_id, verified, ...profile } = fields(e);
    const { arrival, departure, type_id, party } = pick;
    run(async () => {
      const h = await api("holds", {
        type_id,
        party,
        arrival,
        departure,
        profile,
        request_id: request,
        guest_id: guest_id ? Number(guest_id) : null,
        verified: !!verified,
      });
      setHold(h);
      setNote("");
      sessionStorage.removeItem("criteria");
    });
  }
  function pay(mode) {
    run(async () => {
      const r = await api("holds/" + hold.id + "/pay", {
        attempt_id: attempt,
        mode,
      });
      setAttempt(key());
      if (r.code) {
        clear();
        setResult(r);
      } else if (r.status === "Pending") {
        if (r.expires_at) setHold(r);
        setNote(
          r.payment === "Failed"
            ? "Payment declined. Try again before the original deadline."
            : "Payment needs review. Contact reception.",
        );
      } else {
        clear();
        setNote(
          r.status === "Confirmed"
            ? "Already confirmed. Contact reception if you lost the code."
            : "This hold expired. Any late payment was reversed.",
        );
      }
    });
  }
  if (result)
    return (
      <section className="stack">
        <h1>Stay confirmed</h1>
        <p>Simulated payment · {result.total} JOD</p>
        <Credentials value={result} />
        <a href="#search">Back to room search</a>
      </section>
    );
  if (hold === undefined) return <p>Checking for a saved hold…</p>;
  const s = hold || pick;
  return (
    <section className="stack">
      <small>Reservations · {user ? "Reception" : "Guest"}</small>
      <h1>{hold ? "Complete payment" : "Reserve a stay"}</h1>
      {note && <p role="status">{note}</p>}
      {!s ? (
        <div>
          <a href="#search" className="btn">
            Find a room
          </a>
        </div>
      ) : (
        <div className="grid">
          <div className="card stack summary">
            <h2>{s.room}</h2>
            <p>
              {s.arrival} — {s.departure}
            </p>
            <p>{s.party} guests · Check-in 14:00 · Check-out 12:00</p>
            <h3>{s.total} JOD</h3>
            <p>
              Full refund until 24 hours before arrival. Later cancellations
              before check-in receive no refund. All times are local to Amman.
            </p>
          </div>
          {!hold ? (
            <form className="card stack" onSubmit={reserve}>
              <h2>Guest details</h2>
              <Details />
              {user && (
                <>
                  <label>
                    Verified guest ID (optional)
                    <input type="number" name="guest_id" min="1" />
                  </label>
                  <label className="check">
                    <input type="checkbox" name="verified" />I verified this
                    returning guest in person.
                  </label>
                </>
              )}
              <p>
                Continuing reserves one room of this type for five minutes. Your
                final price appears before payment.
              </p>
              <button>Go to payment</button>
            </form>
          ) : (
            <div className="card stack">
              <Timer
                hold={hold}
                stop={() => {
                  clear();
                  setNote("Hold expired. Please choose a room again.");
                }}
              />
              <h3>Payment details</h3>

<p>
  Demo payment card. No real card details are required
  and no money will be charged.
</p>

<label>
  Cardholder name
  <input value="Demo Guest" readOnly />
</label>

<label>
  Test card number
  <input value="•••• •••• •••• 4242" readOnly />
</label>

<div className="row">
  <label>
    Expiry date
    <input value="12/30" readOnly />
  </label>

  <label>
    Security code
    <input value="•••" readOnly />
  </label>
</div>
              <button onClick={() => pay("approve")}>
                Pay {hold.total} JOD
              </button>
              <button className="alt" onClick={() => pay("decline")}>
                Simulate decline
              </button>
              <button
                className="quiet"
                onClick={() =>
                  run(async () => {
                    await api("holds/" + hold.id + "/release", {});
                    clear();
                    setNote("Unpaid hold released.");
                  })
                }
              >
                Release hold
              </button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
