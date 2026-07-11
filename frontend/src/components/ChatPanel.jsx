import { useRef, useState, useEffect } from "react";
import { api, streamSSE } from "../lib/api";
import { Spinner } from "./ui";

export default function ChatPanel({ contractId, ready }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const endRef = useRef(null);

  // Load persisted conversation once.
  useEffect(() => {
    let active = true;
    api(`/api/contracts/${contractId}/chat/history`)
      .then((rows) => { if (active && Array.isArray(rows)) setMessages(rows); })
      .catch(() => {});
    return () => { active = false; };
  }, [contractId]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const send = (e) => {
    e.preventDefault();
    const q = input.trim();
    if (!q || streaming) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", text: q }, { role: "assistant", text: "" }]);
    setStreaming(true);

    streamSSE(`/api/contracts/${contractId}/chat`, {
      method: "POST",
      body: { question: q },
      onEvent: (ev) => {
        if (ev.type === "token") {
          setMessages((m) => {
            const copy = [...m];
            copy[copy.length - 1] = {
              role: "assistant",
              text: copy[copy.length - 1].text + ev.text,
            };
            return copy;
          });
        } else if (ev.type === "done") {
          setStreaming(false);
        }
      },
      onError: () => {
        setMessages((m) => {
          const copy = [...m];
          copy[copy.length - 1] = { role: "assistant", text: "[connection error]" };
          return copy;
        });
        setStreaming(false);
      },
      onDone: () => setStreaming(false),
    });
  };

  return (
    <div className="flex flex-col h-full">
      <div className="px-4 py-3 border-b border-slate-100">
        <h2 className="font-medium text-slate-800">Ask about this contract</h2>
        <p className="text-xs text-slate-400">Grounded only on this document and its findings.</p>
      </div>
      <div className="flex-1 overflow-y-auto scroll-thin p-4 space-y-3">
        {messages.length === 0 && (
          <p className="text-sm text-slate-400">
            e.g. "What is the liability cap?" · "List the high-severity risks." · "Can we terminate early?"
          </p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={m.role === "user" ? "text-right" : ""}>
            <div
              className={`inline-block max-w-[85%] text-sm rounded-2xl px-3.5 py-2 whitespace-pre-wrap ${
                m.role === "user"
                  ? "bg-brand-600 text-white rounded-br-sm"
                  : "bg-slate-100 text-slate-800 rounded-bl-sm"
              }`}
            >
              {m.text || (streaming && i === messages.length - 1 ? <Spinner /> : "")}
            </div>
          </div>
        ))}
        <div ref={endRef} />
      </div>
      <form onSubmit={send} className="p-3 border-t border-slate-100 flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={ready ? "Ask a question…" : "Analysis still running…"}
          className="flex-1 border border-slate-200 rounded-lg px-3 py-2 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none"
        />
        <button
          type="submit"
          disabled={streaming || !input.trim()}
          className="px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-medium disabled:opacity-50"
        >
          Send
        </button>
      </form>
    </div>
  );
}
