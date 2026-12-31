export let context = {};
export async function api(path, body, method = body ? "POST" : "GET") {
  const res = await fetch("/api/" + path, {
    method,
    headers: body
      ? { "Content-Type": "application/json", "X-CSRF": context.csrf }
      : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => {
    // A truncated success response is an unknown outcome for a financial write.
    if (res.ok)
      throw new Error(
        "Incomplete response. Check the last action before retrying.",
      );
    return {};
  });
  if (!res.ok) {
    if (res.status === 401 && path !== "auth/me" && path !== "auth/login")
      window.dispatchEvent(new Event("signedOut"));
    const problem = new Error(
      data.detail || "The hotel service is unavailable.",
    );
    throw Object.assign(problem, { status: res.status });
  }
  return data;
}
export async function boot() {
  context = await api("context");
  return context.authenticated ? api("auth/me").catch(() => null) : null;
}
export const fields = (e) => Object.fromEntries(new FormData(e.currentTarget));
export const key = () => crypto.randomUUID();
export const plus = (d, n) =>
  new Date(Date.parse(d) + 86400000 * n).toISOString().slice(0, 10);
