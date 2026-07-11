import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { Card } from "../components/ui";

function Stat({ label, value, ok }) {
  return (
    <div className="flex items-center justify-between py-2 border-b border-slate-50 last:border-0">
      <span className="text-sm text-slate-500">{label}</span>
      <span className={`text-sm font-medium ${ok === false ? "text-amber-600" : "text-slate-800"}`}>
        {value}
      </span>
    </div>
  );
}

export default function Observability() {
  const [info, setInfo] = useState(null);
  useEffect(() => { api("/api/observability/info").then(setInfo); }, []);
  if (!info) return <div className="text-slate-400">Loading…</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Observability</h1>
        <p className="text-slate-500 text-sm">LLM provider status and Langfuse traces for every agent run.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card className="p-5">
          <h2 className="font-medium text-slate-800 mb-2">LLM &amp; RAG</h2>
          <Stat label="Primary provider" value={info.llm_primary} />
          <Stat label="Active provider" value={info.llm_active_provider}
                ok={info.llm_active_provider !== "stub"} />
          <Stat label="OpenAI-compatible" value={
                  info.openai_configured
                    ? `${info.openai_model} @ ${info.openai_base_url}`
                    : "not configured"
                }
                ok={info.openai_configured} />
          <Stat label="Groq" value={info.groq_configured ? info.groq_model : "not configured"}
                ok={info.groq_configured} />
          <Stat label="Gemini" value={info.gemini_configured ? info.gemini_model : "not configured"}
                ok={info.gemini_configured} />
          <Stat label="Ollama" value={
                  info.ollama_configured
                    ? `${info.ollama_model} @ ${info.ollama_host}`
                    : info.ollama_enabled
                      ? "enabled but no host"
                      : "disabled (OLLAMA=false)"
                }
                ok={info.ollama_configured} />
          <Stat label="dots.ocr" value={info.dots_ocr_configured ? "configured" : "local fallback"} />
          <Stat label="Embeddings" value={info.embedding_model} />
          <Stat label="RAG top-k / threshold" value={`${info.rag_top_k} / ${info.rag_confidence_threshold}`} />
        </Card>
        <Card className="p-5">
          <h2 className="font-medium text-slate-800 mb-2">Langfuse</h2>
          <Stat label="Status" value={info.langfuse_enabled ? "enabled" : "keys not set"}
                ok={info.langfuse_enabled} />
          <Stat label="Dashboard" value={info.langfuse_dashboard_url} />
          {!info.langfuse_enabled && (
            <p className="text-xs text-slate-400 mt-3">
              Start Langfuse with <code>docker compose -f docker-compose.langfuse.yml up -d</code>,
              create a project, and put the public/secret keys in <code>backend/.env</code>.
            </p>
          )}
        </Card>
      </div>

      <Card className="p-0 overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-100 flex items-center justify-between">
          <h2 className="font-medium text-slate-800">Langfuse Dashboard</h2>
          <a href={info.langfuse_dashboard_url} target="_blank" rel="noreferrer"
             className="text-sm text-brand-600 hover:underline">Open in new tab ↗</a>
        </div>
        <iframe
          title="Langfuse"
          src={info.langfuse_dashboard_url}
          className="w-full"
          style={{ height: "640px", border: "0" }}
        />
      </Card>
    </div>
  );
}
