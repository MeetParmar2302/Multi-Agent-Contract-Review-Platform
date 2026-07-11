// Lightweight API client + SSE reader (fetch-based, so we can send the auth
// header on streaming endpoints — EventSource can't).

const TOKEN_KEY = "cra_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(t) {
  if (t) localStorage.setItem(TOKEN_KEY, t);
  else localStorage.removeItem(TOKEN_KEY);
}

function authHeaders(extra = {}) {
  const t = getToken();
  return { ...(t ? { Authorization: `Bearer ${t}` } : {}), ...extra };
}

function formatApiError(detail) {
  if (!detail) return "Request failed";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => d.msg || JSON.stringify(d)).join("; ");
  }
  if (typeof detail === "object" && detail.msg) return detail.msg;
  return JSON.stringify(detail);
}

export async function api(path, { method = "GET", body, json = true } = {}) {
  const opts = { method, headers: authHeaders() };
  if (body !== undefined) {
    if (body instanceof FormData) {
      opts.body = body; // browser sets multipart boundary
    } else {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
  }
  const res = await fetch(path, opts);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      /* ignore */
    }
    const err = new Error(formatApiError(detail));
    err.status = res.status;
    throw err;
  }
  if (!json) return res;
  if (res.status === 204) return null;
  return res.json();
}

// Stream a Server-Sent-Events endpoint. onEvent receives each parsed JSON
// payload. Returns an abort function.
export function streamSSE(path, { method = "GET", body, onEvent, onError, onDone } = {}) {
  const controller = new AbortController();
  const opts = {
    method,
    headers: authHeaders(body ? { "Content-Type": "application/json" } : {}),
    signal: controller.signal,
  };
  if (body) opts.body = JSON.stringify(body);

  (async () => {
    try {
      const res = await fetch(path, opts);
      if (!res.ok || !res.body) throw new Error(`stream failed (${res.status})`);
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split("\n\n");
        buffer = frames.pop() || "";
        for (const frame of frames) {
          const line = frame.split("\n").find((l) => l.startsWith("data:"));
          if (!line) continue;
          const payload = line.slice(5).trim();
          if (!payload) continue;
          try {
            onEvent && onEvent(JSON.parse(payload));
          } catch {
            /* ignore malformed frame */
          }
        }
      }
      onDone && onDone();
    } catch (e) {
      if (e.name !== "AbortError") onError && onError(e);
    }
  })();

  return () => controller.abort();
}
