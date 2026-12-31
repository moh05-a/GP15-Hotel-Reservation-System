import React, { useState } from "react";
import { api, fields } from "./api";
import { Feedback } from "./Feedback";
import { when } from "./money";

export function Details({ guest }) {
  return (
    <>
      {!guest && (
        <label>
          Full name
          <input
            required
            minLength={2}
            maxLength={120}
            name="name"
            autoComplete="name"
          />
        </label>
      )}
      <label>
        Contact email
        <input
          type="email"
          required
          name="email"
          defaultValue={guest?.email}
          autoComplete="email"
        />
      </label>
      <label>
        Phone number
        <input
          type="tel"
          name="phone"
          required
          defaultValue={guest?.phone}
          pattern="[+]?[0-9]{7,15}"
          title="7 to 15 digits, optional + prefix"
          autoComplete="tel"
        />
      </label>
    </>
  );
}

export function GuestSearch({ run, onSelect, title = "Find guests", exclude }) {
  const [hits, setHits] = useState(null);
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        const data = fields(e);
        run(async () => {
          setHits(null);
          onSelect(null);
          setHits(
            (await api("guests/search", data)).filter((g) => g.id !== exclude),
          );
        });
      }}
    >
      <label>
        Name, email, phone or booking reference
        <input
          name="query"
          required
          minLength={2}
          maxLength={120}
          autoComplete="off"
          onChange={() => setHits(null)}
        />
      </label>
      <button>{title}</button>
      {hits?.length === 0 && <p>No matching profiles.</p>}
      {hits?.length > 0 && (
        <div className="choices">
          {hits.map((g) => (
            <button
              className="alt"
              type="button"
              key={g.id}
              onClick={() => onSelect(g)}
            >
              {g.name} · {g.phone} · {g.email}
            </button>
          ))}
        </div>
      )}
    </form>
  );
}

function LinkBooking({ guest, reservation, run, linked, cancel }) {
  const [dest, setDest] = useState(null);
  return (
    <div
      className="card stack link"
      ref={(el) => {
        if (el && !el.dataset.open) {
          el.dataset.open = "1";
          el.scrollIntoView({ block: "nearest" });
        }
      }}
    >
      <h3>Link {reservation.reference}</h3>
      <p>
        From {guest.name} · {guest.email} · {guest.phone}
        <br />
        {reservation.arrival} — {reservation.departure}
      </p>
      <GuestSearch
        run={run}
        onSelect={setDest}
        title="Find existing profile"
        exclude={guest.id}
      />
      {dest && (
        <form
          key={dest.id}
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            if (
              !confirm(
                "Move " +
                  reservation.reference +
                  " from " +
                  guest.name +
                  " to " +
                  dest.name +
                  "?",
              )
            )
              return;
            run(async () => {
              await api("guests/" + dest.id + "/link", {
                reservation_id: reservation.id,
                verified: true,
              });
              await linked(dest.id);
            });
          }}
        >
          <b>
            To {dest.name} · {dest.email} · {dest.phone}
          </b>
          <label className="check">
            <input type="checkbox" required />I checked the guest’s ID against
            both records in person.
          </label>
          <button>Link reservation</button>
        </form>
      )}
      <button className="quiet" onClick={cancel}>
        Cancel linking
      </button>
    </div>
  );
}

export default function Guests({ run }) {
  const [guest, setGuest] = useState(null),
    [link, setLink] = useState(null),
    [note, setNote] = useState("");
  async function select(id, msg = "") {
    setLink(null);
    setNote("");
    setGuest(null);
    if (id) {
      setGuest(await api("guests/" + id));
      setNote(msg);
    }
  }
  const submit = (fn) => (e) => {
    e.preventDefault();
    const data = fields(e);
    run(() => fn(data));
  };
  const current = (r) =>
    ["Confirmed", "Pending", "CheckedIn"].includes(r.status);
  return (
    <section className="stack">
      <h1>Guest directory</h1>
      <div className="grid split">
        <div className="stack">
          <div className="card">
            <GuestSearch run={run} onSelect={(g) => run(() => select(g?.id))} />
          </div>
          <details className="card">
            <summary>Add a separate guest</summary>
            <form
              className="stack"
              onSubmit={submit(async (data) => {
                const g = await api("guests", data);
                await select(g.id, "Created a separate profile.");
              })}
            >
              <Details />
              <button>Create record</button>
            </form>
          </details>
        </div>
        {guest ? (
          <div key={guest.id} className="card stack detail">
            <h2>{guest.name}</h2>
            <p>
              {guest.email} · {guest.phone}
            </p>
            <Feedback>{note}</Feedback>
            <details>
              <summary>Edit contact details</summary>
              <form
                className="stack"
                onSubmit={submit(async (data) => {
                  await api("guests/" + guest.id, data, "PUT");
                  await select(
                    guest.id,
                    "Contact saved. Booking contacts are unchanged.",
                  );
                })}
              >
                <Details guest={guest} />
                <button>Save contact</button>
              </form>
            </details>
            {[true, false].map((active) => {
              const group = guest.reservations
                .filter((r) => current(r) === active)
                .sort(
                  (a, b) =>
                    (active ? 1 : -1) * a.arrival.localeCompare(b.arrival),
                );
              return (
                <React.Fragment key={String(active)}>
                  <h3>
                    {active ? "Upcoming & active" : "Previous bookings & stays"}
                  </h3>
                  {!group.length && <p>No reservations in this section.</p>}
                  {group.map((r) => (
                    <div key={r.id} className="record">
                      <b>
                        {r.reference || "Unpaid"} · {r.status}
                      </b>
                      <p>
                        {r.arrival} — {r.departure}
                      </p>
                      {r.stay && (
                        <p>
                          Room {r.stay.room} · {when(r.stay.arrival)}{" "}
                          {r.stay.departure && " — " + when(r.stay.departure)}
                        </p>
                      )}
                      {r.status === "Confirmed" &&
                        (link === r.id ? (
                          <LinkBooking
                            {...{ guest, run, reservation: r }}
                            cancel={() => setLink(null)}
                            linked={(id) =>
                              select(id, "Verified reservation linked.")
                            }
                          />
                        ) : (
                          <button
                            className="quiet"
                            onClick={() => setLink(r.id)}
                          >
                            Link to existing guest
                          </button>
                        ))}
                    </div>
                  ))}
                </React.Fragment>
              );
            })}
          </div>
        ) : (
          <div className="card">
            <h2>Guest history</h2>
            <p>
              Search by booking reference or guest details. Open a profile to
              review stays or link a confirmed reservation.
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
