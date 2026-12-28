import React, { useState } from "react";
import { api, fields } from "./api";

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
export default function Guests({ run }) {
  const [hits, setHits] = useState(null),
    [guest, setGuest] = useState(null),
    [note, setNote] = useState("");
  async function select(id) {
    setGuest(await api("guests/" + id));
    setNote("");
  }
  const submit = (fn) => (e) => {
    e.preventDefault();
    const data = fields(e);
    run(() => fn(data));
  };
  return (
    <section className="stack">
      <small>Reception · Private records</small>
      <h1>Guest directory</h1>
      <div className="grid">
        <div className="stack">
          <form
            className="card stack"
            onSubmit={submit(async (data) => {
              setHits(await api("guests/search", data));
              setGuest(null);
              setNote("");
            })}
          >
            <label>
              Name, email, phone or booking reference
              <input name="query" required minLength={2} />
            </label>
            <button>Find guests</button>
            {hits?.length === 0 && <p>No matches.</p>}
            {hits?.map((g) => (
              <button
                className="alt"
                key={g.id}
                type="button"
                onClick={() => run(() => select(g.id))}
              >
                #{g.id} · {g.name} · {g.phone}
              </button>
            ))}
          </form>
          <form
            className="card stack"
            onSubmit={submit(async (data) => {
              const g = await api("guests", data);
              await select(g.id);
              setHits([g]);
              setNote("Created a separate profile.");
            })}
          >
            <h2>Add guest</h2>
            <Details />
            <button>Create record</button>
          </form>
        </div>
        {guest ? (
          <div className="card stack" key={guest.id}>
            <h2>
              {guest.name} · #{guest.id}
            </h2>
            {note && <p role="status">{note}</p>}
            <form
              className="stack"
              onSubmit={submit(async (data) => {
                await api("guests/" + guest.id, data, "PUT");
                await select(guest.id);
                setHits(null);
                setNote("Profile saved. Booking contacts stay unchanged.");
              })}
            >
              <Details guest={guest} />
              <button>Save contact</button>
            </form>
            <h3>Reservations & stays</h3>
            {guest.reservations.length === 0 && (
              <p>No linked reservations yet.</p>
            )}
            {guest.reservations.map((r) => (
              <div key={r.id}>
                <b>
                  #{r.id} · {r.reference || "Unpaid"} · {r.status}
                </b>
                <p>
                  {r.arrival} — {r.departure}
                </p>
                {r.stay && (
                  <p>
                    Stay · Room ID {r.stay.room_id} · {r.stay.status} ·{" "}
                    {new Date(r.stay.arrival * 1000).toLocaleDateString()}
                  </p>
                )}
              </div>
            ))}
            <form
              className="stack"
              onSubmit={submit(async (d) => {
                if (
                  !confirm(
                    "Move this confirmed reservation to " + guest.name + "?",
                  )
                )
                  return;
                await api("guests/" + guest.id + "/link", {
                  reservation_id: Number(d.id),
                  verified: d.verify === "on",
                });
                await select(guest.id);
                setNote("Verified reservation linked.");
              })}
            >
              <h3>Link a returning guest</h3>
              <label>
                Reservation ID from original profile
                <input name="id" type="number" min="1" required />
              </label>
              <label className="check">
                <input required name="verify" type="checkbox" />I checked ID
                against the original booking and this profile.
              </label>
              <button>Link reservation</button>
            </form>
          </div>
        ) : (
          <div className="card">
            <h2>Guest history</h2>
            <p>
              Select a guest to view bookings and stays. Confirm the identity in
              person before linking records.
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
