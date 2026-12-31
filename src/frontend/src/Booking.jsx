import React, { useState, useEffect } from "react";
import { Clock3, Copy } from "lucide-react";
import { Details, GuestSearch } from "./Guests";
import { api, fields, key } from "./api";
import { Feedback } from "./Feedback";
import { Photo } from "./Availability";

export function Credentials({ value }) {
  const [message, setMessage] = useState("");
  return (
    <div className="card stack">
      <h2>Booking access</h2>
      <p>
        Save both details before leaving this page. The secret code is shown
        only once.
      </p>
      {[
        ["Booking reference", value.reference],
        ["Secret access code", value.code],
      ].map(([label, text]) => (
        <div className="stack secret" key={label}>
          <b>{label}</b>
          <div>
            <code>{text}</code>
            <button
              className="alt"
              aria-label={"Copy " + label.toLowerCase()}
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(text);
                  setMessage(label + " copied.");
                } catch {
                  setMessage("Select the text to copy it manually.");
                }
              }}
            >
              <Copy />
              Copy
            </button>
          </div>
        </div>
      ))}
      <p role="status">{message}</p>
    </div>
  );
}

function Timer({ end }) {
  const [time, setTime] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setTime(Date.now()), 250);
    return () => clearInterval(timer);
  }, []);
  const left = Math.max(0, Math.ceil((end - time) / 1000));
  return (
    <h2>
      <Clock3 /> {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}{" "}
      remaining
    </h2>
  );
}

function Summary({ stay: s, paid }) {
  return (
    <article className="card summary stack">
      <Photo name={s.room} />
      <h2>{s.room}</h2>
      <p>
        Check-in · {s.arrival} at 14:00
        <br />
        Check-out · {s.departure} at 12:00
        <br />
        {s.party} {s.party === 1 ? "guest" : "guests"} · Amman local time
      </p>
      <h3>
        {paid ? "Paid" : "Accommodation"} · {s.total} JOD
      </h3>
      <p>
        Tax and extras are settled separately. Full refund with at least 24
        hours’ notice. Later cancellations before check-in receive no refund.
      </p>
    </article>
  );
}

export default function Booking({ run, user, hold, saveHold, pick, expired }) {
  const [result, setResult] = useState(null),
    [guest, setGuest] = useState(null),
    [notice, setNotice] = useState(null);
  const [request] = useState(key),
    [attempt, setAttempt] = useState(key);
  function reserve(e) {
    e.preventDefault();
    const { verified, ...profile } = fields(e);
    const { arrival, departure, type_id, party } = pick;
    run(async () => {
      const h = await api("holds", {
        type_id,
        party,
        arrival,
        departure,
        profile: guest
          ? { name: guest.name, email: guest.email, phone: guest.phone }
          : profile,
        request_id: request,
        guest_id: guest?.id ?? null,
        verified: !!verified,
      });
      saveHold(h);
      setNotice(null);
      window.scrollTo(0, 0);
    });
  }
  function pay(mode) {
    run(async () => {
      let r;
      try {
        r = await api("holds/" + hold.id + "/pay", {
          attempt_id: attempt,
          mode,
        });
      } catch (e) {
        const current = await api("holds/current").catch(() => undefined);
        if (current === null) {
          saveHold(null);
          setNotice([
            "warning",
            "The hold has closed. Contact reception to verify payment before booking again.",
          ]);
        } else {
          if (e.status === 409) setAttempt(key());
          setNotice([
            "warning",
            e.status
              ? e.message
              : "No payment response. Retry the same action or contact reception.",
          ]);
        }
        return;
      }
      setAttempt(key());
      if (r.code) {
        saveHold(null);
        setResult({ ...hold, ...r });
        window.scrollTo(0, 0);
      } else if (r.status === "Pending") {
        setNotice(
          r.payment === "Failed"
            ? ["error", "Payment declined. Retry before the original deadline."]
            : [
                "warning",
                "Payment needs review. Contact reception before trying again.",
              ],
        );
      } else {
        saveHold(null);
        setNotice([
          "warning",
          r.status === "Confirmed"
            ? "Already confirmed. Contact reception if you lost your code."
            : "Hold expired. Any late payment was reversed.",
        ]);
      }
    });
  }
  if (result)
    return (
      <section className="stack">
        <h1>Stay confirmed</h1>
        <Feedback>Payment successful · Your room is booked.</Feedback>
        <div className="grid payment">
          <Summary stay={result} paid />
          <Credentials value={result} />
        </div>
        <div className="actions">
          <a className="btn" href="#manage">
            Manage booking
          </a>
          <a className="btn alt" href="#search">
            Back to rooms
          </a>
        </div>
      </section>
    );
  const message = notice && <Feedback tone={notice[0]}>{notice[1]}</Feedback>;
  if (!hold && !pick)
    return (
      <section className="stack">
        {expired ? (
          <Feedback tone="warning">
            Your five-minute hold expired. Please check availability again.
          </Feedback>
        ) : (
          message || <p>No current reservation in progress.</p>
        )}
        <a className="btn" href="#search">
          Find a room
        </a>
      </section>
    );
  return (
    <section className="stack">
      <small>
        {user ? "Reception" : "Your stay"} ·{" "}
        {hold ? "Step 2 of 2" : "Step 1 of 2"}
      </small>
      <h1>{hold ? "Complete payment" : "Reserve a stay"}</h1>
      <div className={hold ? "grid payment" : "grid"}>
        <Summary stay={hold || pick} />
        {hold ? (
          <div className="card stack">
            <Timer end={hold.end} />
            <h3>Simulated payment</h3>
            <p>
              Demo Guest · •••• 4242 · Expires 12/30
              <br />
              No real money will be charged.
            </p>
            {message}
            <button onClick={() => pay("approve")}>Pay {hold.total} JOD</button>
            <button className="alt" onClick={() => pay("decline")}>
              Simulate decline
            </button>
            <button className="quiet" onClick={() => pay("uncertain")}>
              Simulate uncertain payment
            </button>
            <button
              className="quiet"
              onClick={() => {
                if (confirm("Release this room and end your hold?"))
                  run(async () => {
                    await api("holds/" + hold.id + "/release", {});
                    saveHold(null);
                    setNotice(["success", "Unpaid hold released."]);
                  });
              }}
            >
              Release hold
            </button>
          </div>
        ) : (
          <div className="card stack">
            <h2>Guest details</h2>
            {user && (
              <details>
                <summary>Find a returning guest</summary>
                <GuestSearch run={run} onSelect={setGuest} />
              </details>
            )}
            <form className="stack" key={guest?.id || "new"} onSubmit={reserve}>
              {guest ? (
                <>
                  <b>
                    {guest.name} · {guest.email} · {guest.phone}
                  </b>
                  <label className="check">
                    <input required name="verified" type="checkbox" />I verified
                    this returning guest in person.
                  </label>
                  <button
                    type="button"
                    className="alt"
                    onClick={() => setGuest(null)}
                  >
                    Use a separate guest record
                  </button>
                </>
              ) : (
                <>
                  {user && <p>Booking with a new guest record</p>}
                  <Details />
                </>
              )}
              <p>Continue to hold this room for five minutes while you pay.</p>
              <button>Go to payment</button>
              <button
                type="button"
                className="quiet"
                onClick={() => {
                  saveHold(null);
                  location.hash = "search";
                }}
              >
                Choose another room
              </button>
            </form>
          </div>
        )}
      </div>
    </section>
  );
}
