// All calls to the local backend go through here (content scripts can't call http://localhost from https pages).
const DEFAULT_BACKEND = "http://127.0.0.1:8000";

async function cfg() {
  const { backend } = await chrome.storage.sync.get("backend");
  const { token, email } = await chrome.storage.local.get(["token", "email"]);
  return { base: (backend || DEFAULT_BACKEND).replace(/\/$/, ""), token, email };
}

async function call(path, method, body, needAuth) {
  const { base, token } = await cfg();
  const headers = { "Content-Type": "application/json" };
  if (token) headers["Authorization"] = "Bearer " + token;
  const r = await fetch(base + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  const data = await r.json().catch(() => ({}));
  if (r.status === 401 && needAuth) {
    await chrome.storage.local.remove(["token", "email"]);
    return { ok: false, error: "Please log in: click the extension icon and sign in." };
  }
  return r.ok ? { ok: true, data, dashboard: base.replace(":8000", ":3000") } : { ok: false, error: data.detail || r.statusText };
}

chrome.runtime.onMessage.addListener((msg, _s, sendResponse) => {
  (async () => {
    try {
      if (msg.type === "status") {
        const { email, token } = await cfg();
        const h = await call("/api/health", "GET").catch(() => ({ ok: false }));
        sendResponse({ backend: h.ok, email: token ? email : "" });
      } else if (msg.type === "login") {
        const r = await call("/api/auth/login", "POST", { email: msg.email, password: msg.password });
        if (r.ok) await chrome.storage.local.set({ token: r.data.token, email: r.data.user.email });
        sendResponse(r);
      } else if (msg.type === "logout") {
        await chrome.storage.local.remove(["token", "email"]);
        sendResponse({ ok: true });
      } else if (msg.type === "capture") {
        sendResponse(await call("/api/jobs/capture", "POST", msg.payload, true));
      }
    } catch (e) {
      sendResponse({ ok: false, error: "Cannot reach the Job Portal backend. Is it running? (" + e.message + ")" });
    }
  })();
  return true;
});
