import React, { useEffect, useState } from "react";
import { Pencil, Plus, Check } from "lucide-react";
import RoomList from "./RoomList";
import RoomHistory from "./RoomHistory";
import { api, fields } from "./api";
export default function Rooms({ user, run }) {
  const [catalog, setCatalog] = useState({ rooms: [], types: [] }),
    [tab, setTab] = useState("rooms"),
    [edit, setEdit] = useState(null),
    [saved, setSaved] = useState(false);
  const [log, setLog] = useState(null);
  const manager = user.role === "HotelManager";
  const types = tab === "types";
  const load = async () => setCatalog(await api("rooms"));
  useEffect(() => {
    run(load);
  }, []);
  function save(e) {
    e.preventDefault();
    const f = fields(e);
    const data = types
      ? { ...f, capacity: Number(f.capacity) }
      : { ...f, type_id: Number(f.type_id), active: f.active === "yes" };
    run(async () => {
      await api(
        tab + (edit.id ? "/" + edit.id : ""),
        data,
        edit.id ? "PUT" : "POST",
      );
      await load();
      setEdit(null);
      setSaved(true);
    });
  }
  return (
    <section className="stack">
      <small>Inventory</small>
      <h1>Rooms & rates</h1>
      <div className="row">
        {["rooms", "types"].map((t) => (
          <button
            key={t}
            className={tab === t ? "" : "alt"}
            onClick={() => {
              setTab(t);
              setLog(null);
              setEdit(null);
              setSaved(false);
            }}
          >
            {t === "types" ? "Room types & rates" : "Physical rooms"}
          </button>
        ))}
        {manager && (
          <button
            className="alt"
            onClick={() => {
              setEdit({});
              setSaved(false);
            }}
          >
            <Plus />
            Add {types ? "room type" : "room"}
          </button>
        )}
      </div>
      {saved && <p role="status">Changes saved.</p>}
      {edit && manager && (
        <form key={tab + edit.id} className="card stack" onSubmit={save}>
          <h2>
            {edit.id ? "Edit" : "New"} {types ? "room type" : "room"}
          </h2>
          {types ? (
            <>
              <div className="row">
                <label>
                  Type name
                  <input name="name" required defaultValue={edit.name} />
                </label>
                <label>
                  Capacity
                  <input
                    type="number"
                    min="1"
                    max="100"
                    name="capacity"
                    required
                    defaultValue={edit.capacity}
                  />
                </label>
                <label>
                  Nightly rate (JOD)
                  <input
                    name="rate"
                    type="number"
                    min="0"
                    step=".001"
                    required
                    defaultValue={edit.rate}
                  />
                </label>
              </div>
              <label>
                Description
                <textarea
                  name="description"
                  required
                  defaultValue={edit.description}
                />
              </label>
            </>
          ) : (
            <div className="row">
              <label>
                Room number
                <input required name="number" defaultValue={edit.number} />
              </label>
              <label>
                Type
                <select name="type_id" required defaultValue={edit.type_id}>
                  {catalog.types.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Active
                <select
                  name="active"
                  defaultValue={edit.active === false ? "no" : "yes"}
                >
                  <option value="yes">Yes</option>
                  <option value="no">No</option>
                </select>
              </label>
            </div>
          )}
          <div className="row">
            <button>
              <Check />
              Save changes
            </button>
            <button type="button" className="alt" onClick={() => setEdit(null)}>
              Discard
            </button>
          </div>
        </form>
      )}
      {log && <RoomHistory log={log} close={() => setLog(null)} />}
      {types ? (
        <div className="grid">
          {catalog.types.map((r) => (
            <div className="card stack" key={r.id}>
              <h3>{r.name}</h3>
              <p>{r.description}</p>
              <b>
                {r.rate} JOD · Up to {r.capacity} guests
              </b>
              {manager && editButton(r)}
            </div>
          ))}
        </div>
      ) : (
        <RoomList
          rooms={catalog.rooms.map((r) => ({
            ...r,
            type: catalog.types.find((t) => t.id === r.type_id)?.name,
          }))}
        >
          {(r) => (
            <>
              {manager && editButton(r)}
              {user.role !== "Receptionist" && (
                <button
                  className="quiet"
                  onClick={() =>
                    run(async () => {
                      const d = await api("housekeeping/" + r.id + "/history");
                      setEdit(null);
                      setLog({ number: r.number, ...d });
                      window.scrollTo(0, 0);
                    })
                  }
                >
                  History {r.number}
                </button>
              )}
            </>
          )}
        </RoomList>
      )}
    </section>
  );
  function editButton(r) {
    return (
      <button
        className="alt"
        onClick={() => {
          setEdit(r);
          setSaved(false);
          setLog(null);
          window.scrollTo(0, 0);
        }}
      >
        <Pencil />
        Edit {types ? r.name : r.number}
      </button>
    );
  }
}
