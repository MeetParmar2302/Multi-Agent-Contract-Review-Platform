import { api } from "../../lib/api";
import { parseApiDate } from "./formatDate";

const DRAFT_KEY = "v2-chat-draft";
const contractKey = (id) => `v2-chat-msgs-${id}`;

export function saveDraftMessages(messages) {
  try {
    sessionStorage.setItem(DRAFT_KEY, JSON.stringify(messages));
  } catch {
    /* ignore */
  }
}

export function loadDraftMessages() {
  try {
    const raw = sessionStorage.getItem(DRAFT_KEY);
    if (!raw) return null;
    sessionStorage.removeItem(DRAFT_KEY);
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function saveContractMessages(contractId, messages) {
  if (!contractId) return;
  try {
    sessionStorage.setItem(contractKey(contractId), JSON.stringify(messages));
  } catch {
    /* ignore */
  }
}

export function loadContractMessages(contractId) {
  if (!contractId) return null;
  try {
    const raw = sessionStorage.getItem(contractKey(contractId));
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function clearContractMessages(contractId) {
  if (!contractId) return;
  try {
    sessionStorage.removeItem(contractKey(contractId));
  } catch {
    /* ignore */
  }
}

export function hasFileMessage(messages) {
  return messages?.some((m) => m.type === "user_file");
}

/** Normalize API row timestamps (snake_case or camelCase). */
export function normalizeSessionTimestamp(row) {
  return row?.updated_at ?? row?.updatedAt ?? row?.created_at ?? row?.createdAt ?? null;
}

/** Server-backed general chat sessions (replaces localStorage text sessions). */
export async function fetchTextSessions() {
  try {
    const rows = await api("/api/chat/sessions");
    return (rows || [])
      .map((s) => ({
        id: s.id,
        title: s.title,
        updatedAt: normalizeSessionTimestamp(s),
      }))
      .sort((a, b) => sessionSortTime(b.updatedAt) - sessionSortTime(a.updatedAt));
  } catch {
    return [];
  }
}

export async function fetchTextSessionHistory(sessionId) {
  const rows = await api(`/api/chat/sessions/${sessionId}/history`);
  return Array.isArray(rows) ? rows : [];
}

export async function deleteTextSessionApi(sessionId) {
  await api(`/api/chat/sessions/${sessionId}`, { method: "DELETE" });
}

export function sessionTitleFromMessages(messages) {
  const firstUser = messages?.find((m) => m.type === "user_text" && m.text?.trim());
  if (!firstUser) return "Text chat";
  const t = firstUser.text.trim();
  return t.length > 48 ? `${t.slice(0, 48)}…` : t;
}

/** Full content fingerprint (includes BTS steps) — for persistence checks. */
export function sessionMessagesFingerprint(messages) {
  if (!messages?.length) return "";
  return JSON.stringify(
    messages.map((m) => ({
      type: m.type,
      text: m.text ?? null,
      filename: m.filename ?? null,
      size: m.size ?? null,
      summary: m.summary ?? null,
      steps: m.steps ?? null,
    }))
  );
}

/** User-meaningful changes only — excludes live BTS step updates. */
export function sessionActivityFingerprint(messages) {
  if (!messages?.length) return "";
  return JSON.stringify(
    messages
      .filter((m) => m.type !== "assistant_steps")
      .map((m) => ({
        type: m.type,
        text: m.text ?? null,
        filename: m.filename ?? null,
        size: m.size ?? null,
        summary: m.summary ?? null,
      }))
  );
}

export function touchContractActivity(companyId, contractId) {
  if (!companyId || !contractId) return;
  try {
    const key = `v2-contract-activity-${companyId}`;
    const map = JSON.parse(localStorage.getItem(key) || "{}");
    map[String(contractId)] = new Date().toISOString();
    localStorage.setItem(key, JSON.stringify(map));
  } catch {
    /* ignore */
  }
}

export function getContractActivity(companyId, contractId) {
  if (!companyId || !contractId) return null;
  try {
    const map = JSON.parse(localStorage.getItem(`v2-contract-activity-${companyId}`) || "{}");
    return map[String(contractId)] || null;
  } catch {
    return null;
  }
}

export function enrichContractsWithActivity(companyId, contracts) {
  if (!companyId || !contracts?.length) return contracts || [];
  return contracts.map((c) => ({
    ...c,
    last_activity_at: getContractActivity(companyId, c.id) || c.created_at,
  }));
}

export function sessionSortTime(value) {
  const d = parseApiDate(value);
  if (!d) return 0;
  const t = d.getTime();
  return Number.isFinite(t) ? t : 0;
}

export function historyRowsToChatMessages(rows, nextId) {
  const chatMsgs = [];
  for (const r of rows) {
    if (r.role === "user") {
      chatMsgs.push({ id: nextId(), type: "user_text", text: r.text });
    } else {
      chatMsgs.push({ id: nextId(), type: "assistant_reply", text: r.text });
    }
  }
  return chatMsgs;
}
