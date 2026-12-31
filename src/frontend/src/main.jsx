import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { LogOut, Sunrise, X } from "lucide-react";
import "@fontsource/dm-sans/400.css";
import "@fontsource/dm-sans/600.css";
import "@fontsource/playfair-display/500.css";
import { boot, api } from "./api";
import StaffAccess from "./StaffAccess";
import { pages } from "./pages";
import "./style.css";

function App() {
  const [user, setUser] = useState(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const [hash, setHash] = useState(location.hash);
  function clear() {
    setUser(null);
    location.hash = "staff";
  }
  useEffect(() => {
    boot()
      .then(setUser)
      .catch((e) => setError(e.message));
    function route() {
      setHash(location.hash);
      setError("");
      window.scrollTo(0, 0);
    }
    window.addEventListener("hashchange", route);
    window.addEventListener("signedOut", clear);
    return () => {
      window.removeEventListener("hashchange", route);
      window.removeEventListener("signedOut", clear);
    };
  }, []);
  async function run(fn) {
    setBusy(true);
    setError("");
    try {
      return await fn();
    } catch (e) {
      setError(e.message);
      window.scrollTo(0, 0);
    } finally {
      setBusy(false);
    }
  }
  const visible = pages.filter((p) =>
    p.allow === "staff"
      ? user
      : p.allow === "desk"
        ? user?.role === "Receptionist"
        : p.allow === "house"
          ? user?.role === "HousekeepingStaff"
          : p.allow === "manager"
            ? user?.role === "HotelManager"
            : !user || user.role === "Receptionist",
  );
  const nav = [
    ...visible,
    {
      id: "staff",
      title: user ? user.username : "Staff sign in",
      screen: StaffAccess,
    },
  ];
  const active = nav.find((p) => "#" + p.id === hash) || nav[0];
  const Page = active.screen;
  function login(u) {
    setUser(u);
    location.hash = pages.find((p) => p.allow === "staff")?.id || "staff";
  }
  return (
    <>
      <header>
        <div className="bar">
          <a className="brand" href="#">
            <Sunrise />
            Dara<span>AMMAN</span>
          </a>
          <nav>
            {nav.map((p) => (
              <a
                key={p.id}
                href={"#" + p.id}
                className={p === active ? "active" : ""}
              >
                {p.title}
              </a>
            ))}
            {user && (
              <button
                className="quiet"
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
            )}
          </nav>
        </div>
      </header>
      <main>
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
        {user === undefined ? (
          <p>Connecting to Dara…</p>
        ) : (
          <fieldset disabled={busy}>
            <Page
              key={active.id + (user?.id || "public")}
              {...{ user, login, run, canBook: active.canBook }}
            />
          </fieldset>
        )}
      </main>
      <footer>
        Dara Hotel · Amman, Jordan{" "}
        <span>Training website · Simulated payments only</span>
      </footer>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
