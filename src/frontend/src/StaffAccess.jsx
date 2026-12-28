import React from "react";
import { LockKeyhole } from "lucide-react";
import { api, fields } from "./api";
export default function StaffAccess({ login, user, run }) {
  if (user)
    return (
      <section className="card">
        <p className="eyebrow">Staff workspace</p>
        <h1>Welcome, {user.username}.</h1>
        <p>
          Signed in as {user.role}. Use the navigation above for your assigned
          tasks.
        </p>
      </section>
    );
  return (
    <div className="hero">
      <div>
        <p className="eyebrow">Dara Hotel / Amman</p>
        <h1>Staff access</h1>
        <p>For reception, management and housekeeping.</p>
      </div>
      <form
        className="card stack"
        onSubmit={(e) => {
          e.preventDefault();
          const input = fields(e);
          run(async () => login(await api("auth/login", input)));
        }}
      >
        <label>
          Username
          <input name="username" required autoComplete="username" />
        </label>
        <label>
          Password
          <input
            type="password"
            name="password"
            required
            autoComplete="current-password"
          />
        </label>
        <button>
          <LockKeyhole /> Sign in
        </button>
      </form>
    </div>
  );
}
