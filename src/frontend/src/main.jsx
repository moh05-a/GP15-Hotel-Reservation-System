import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { LogOut, Sunrise, X, LockKeyhole, Clock3 } from "lucide-react";
import "@fontsource/dm-sans/400.css";
import "@fontsource/dm-sans/600.css";
import "@fontsource/playfair-display/500.css";
import { boot, api } from "./api";
import { Feedback } from "./Feedback";
import StaffAccess from "./StaffAccess";
import { pages } from "./pages";
import "./style.css";

const routes = {
  HotelManager: ["dashboard", "rooms"],
  Receptionist: [
    "front-desk",
    "guests",
    "billing",
    "rooms",
    "search",
    "manage",
    "reserve",
  ],
  HousekeepingStaff: ["housekeeping", "rooms"],
  public: ["search", "manage", "reserve", "staff"],
};
const roles = {
  HotelManager: "Hotel manager",
  Receptionist: "Receptionist",
  HousekeepingStaff: "Housekeeping",
};
const screens = [
  ...pages,
  { id: "staff", title: "Staff sign in", screen: StaffAccess },
];

function App() {
  const [user, setUser] = useState(),
    [error, setError] = useState(""),
    [pending, setPending] = useState(0),
    [hash, setHash] = useState(location.hash);
  const [restoring, setRestoring] = useState(true);
  const [hold, setHold] = useState(null),
    [pick, setPick] = useState(null),
    [expired, setExpired] = useState(false);
  const role = user?.role || "public",
    ids = routes[role];
  const [route, param] = hash.slice(1).split("/");
  const id = ids.includes(route) ? route : ids[0];
  const Page = screens.find((p) => p.id === id).screen;
  function saveHold(h) {
    setHold(
      h ? { ...h, end: Date.now() + 1000 * (h.expires_at - h.now) } : null,
    );
    setPick(null);
    setExpired(false);
  }
  function clear() {
    saveHold(null);
    setUser(null);
    location.hash = "staff";
  }
  async function run(fn) {
    setPending((n) => n + 1);
    setError("");
    try {
      return await fn();
    } catch (e) {
      setError(e.message);
      window.scrollTo(0, 0);
    } finally {
      setPending((n) => n - 1);
    }
  }
  useEffect(() => {
    run(async () => setUser(await boot()));
    function navigate() {
      setHash(location.hash);
      setError("");
      window.scrollTo(0, 0);
    }
    window.addEventListener("hashchange", navigate);
    window.addEventListener("signedOut", clear);
    return () => {
      window.removeEventListener("hashchange", navigate);
      window.removeEventListener("signedOut", clear);
    };
  }, []);
  useEffect(() => {
    if (user === undefined || !ids.includes("reserve")) return;
    let live = true;
    setRestoring(true);
    run(async () => {
      try {
        const current = await api("holds/current");
        if (live) saveHold(current);
      } finally {
        if (live) setRestoring(false);
      }
    });
    return () => {
      live = false;
    };
  }, [user]);
  useEffect(() => {
    if (!hold) return;
    const timer = setTimeout(
      () => {
        setHold(null);
        setExpired(true);
      },
      Math.max(0, hold.end - Date.now()),
    );
    return () => clearTimeout(timer);
  }, [hold]);
  function login(u) {
    saveHold(null);
    setUser(u);
    location.hash = routes[u.role][0];
  }
  function choose(room) {
    if (!hold) setPick(room);
    setExpired(false);
    location.hash = "reserve";
  }
  const busy = pending > 0;
  return (
    <div className={user ? "portal" : "site"}>
      <header
        onClickCapture={(e) => {
          if (busy && e.target.closest("a")) e.preventDefault();
        }}
      >
        <div className="bar">
          <a className="brand" href={"#" + ids[0]}>
            <Sunrise />
            Dara<span>AMMAN</span>
          </a>
          <nav aria-label={user ? "Staff navigation" : "Hotel navigation"}>
            {ids.map((k) => {
              if (k === "reserve" && !hold && !pick) return null;
              const title =
                k === "reserve"
                  ? hold
                    ? "Resume payment"
                    : "Guest details"
                  : k === "search" && user
                    ? "New booking"
                    : screens.find((p) => p.id === k).title;
              return (
                <a
                  key={k}
                  href={"#" + k}
                  className={k === id ? "active" : ""}
                  aria-current={k === id ? "page" : undefined}
                >
                  {k === "staff" && <LockKeyhole />}
                  {k === "reserve" && <Clock3 />}
                  {title}
                </a>
              );
            })}
          </nav>
          {user && (
            <div className="identity">
              <span>
                {user.username}
                <br />
                {roles[role]}
              </span>
              <button
                className="quiet"
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    await api("auth/logout", {});
                    clear();
                  })
                }
              >
                <LogOut />
                Sign out
              </button>
            </div>
          )}
        </div>
      </header>
      <main className={id} aria-busy={busy}>
        {error && (
          <aside role="alert">
            {error}
            <button
              className="quiet"
              aria-label="Dismiss"
              onClick={() => setError("")}
            >
              <X />
            </button>
          </aside>
        )}
        {expired && id !== "reserve" && (
          <Feedback tone="warning">
            Your room hold expired. Check availability to start again.
          </Feedback>
        )}
        {user === undefined ? (
          <p>Connecting to Dara…</p>
        ) : id === "reserve" && restoring ? (
          <p>Checking for an active hold…</p>
        ) : (
          <fieldset disabled={busy}>
            <Page
              key={id + ":" + param + ":" + role}
              {...{
                user,
                run,
                login,
                hold,
                saveHold,
                pick,
                choose,
                expired,
                param,
              }}
            />
          </fieldset>
        )}
      </main>
      <footer>
        Dara Hotel · Amman, Jordan{" "}
        <span>Training website · Simulated payments only</span>
      </footer>
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
