# Recursive Minds — Contract Review Agent

A multi-agent contract review platform. Upload a contract (PDF / DOCX / TXT / MD), and a pipeline of specialized agents extracts the text, splits it into clauses, classifies each clause against the **41 CUAD labels** (RAG + LLM), routes work to **legal / compliance / financial** agents (in parallel), detects **missing / weak clauses** against standard templates, and produces a decision-ready **executive summary**. Every agent thought streams live into the **Workspace**; portfolio and drill-down views live in **Analytics**. All LLM calls can be traced in **Langfuse**.

```
upload ─► extract (dots.ocr / local) ─► split into clauses
      ─► type suggest (optional confirm) ─► CUAD classify + route
      ─► [ legal ‖ compliance ‖ financial ‖ missing_clause ]  (parallel)
      ─► merge findings ─► executive summary ─► chat / analytics
```

---

## Product surface (v2 UI)

| Route | Feature |
|-------|---------|
| `/chat`, `/chat/:contractId`, `/chat/s/:sessionId` | **Workspace** — sessions sidebar, conversation, live agent flow + event log, upload, Q&A |
| `/analytics`, `/analytics/:contractId` | **Analytics** — portfolio risk overview, pipeline status, findings drill-down, PDF export |
| `/policy` | **Policy Portal** — company legal / compliance / financial policy + standard contract templates (draft vs submitted) |
| `/observability` | **Observability** — Langfuse traces, LLM call drill-down, provider status |
| `/old/*` | Classic UI (legacy) |

After signup, users without a submitted policy land on **Policy**; once submitted, they land on **Workspace**.

---

## Architecture

| Layer | Tech |
|------|------|
| Backend | FastAPI (Python 3.11), SQLAlchemy + SQLite |
| LLM | OpenAI-compatible gateway, Groq, Gemini, optional Ollama — failover via `LLM_PRIMARY` |
| OCR | dots.ocr HTTP adapter, with PyMuPDF / python-docx fallback |
| RAG | `sentence-transformers` + ChromaDB (CUAD seed; optional full dataset) |
| Templates | Builtin standard contracts + optional custom uploads; embedding + LLM coverage |
| Observability | Langfuse (self-hosted or Cloud) |
| Frontend | React 18 + Vite + Tailwind (v2 shell, Radix UI primitives) |
| Streaming | Server-Sent Events for live agent activity and chat tokens |

### The agents

- **Document extract / clause splitter** — OCR or local extract, then split into reviewable clauses.
- **Type matcher** — suggests contract type (embedding shortlist + optional LLM); may pause for user confirmation.
- **CUAD classifier** — RAG top-k against CUAD; confidence gate chooses `rag+llm` vs `llm-direct`. Label → agent routing lives in [`backend/app/core/labels.py`](backend/app/core/labels.py). Agents are registered in [`backend/app/core/agents.py`](backend/app/core/agents.py) (swappable domain agents).
- **Legal / Compliance / Financial** — each reviews routed clauses against the submitted Policy Portal section; returns `is_risk`, severity, rationale, policy reference, recommendation. Optional **agentic ReAct** tool loops (`AGENTIC_*` in `.env`).
- **Missing-clause agent** — compares the upload to the standard template checklist (three-band similarity + document-level LLM coverage); flags missing / weak topics.
- **Executive summary agent** — merges findings into overview, severity counts, **key risks** (LLM-curated), and recommendations. Deterministic totals (`total_risks`, missing/weak counts) are computed in code.
- **Chat agents** — contract Q&A grounded on clauses + findings + policy; general workspace chat before upload (server-backed sessions).

---

## Prerequisites

- Python **3.11** (`py -3.11`)
- Node.js **18+**
- (Optional) Docker for self-hosted Langfuse
- At least one LLM provider key (or local Ollama). Without keys the app runs in **stub** mode.

---

## 1. Backend

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` — set at least one provider:

```ini
LLM_PRIMARY=openai
OPENAI_API_KEY=...
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o

# Or:
# LLM_PRIMARY=groq
# GROQ_API_KEY=gsk_...
# GEMINI_API_KEY=...
# OLLAMA_HOST=http://localhost:11434
```

Start the API (recommended — reload excludes `.venv` / `data` on Windows):

```powershell
.\.venv\Scripts\python.exe -m app
# or: .\.run_dev.ps1
```

Options: `--port 8090`, `--host 0.0.0.0`, `--no-reload`.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

> Prefer `python -m app` over bare `uvicorn --reload` (avoids reload loops when OneDrive / `.venv` churns).

First run downloads the embedding model and seeds CUAD + builtin templates in a background thread. On corporate TLS inspection, `truststore` uses the OS certificate store.

---

## 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to `http://localhost:8000`. If the backend uses another port:

```powershell
$env:VITE_API_TARGET="http://localhost:8090"; npm run dev
```

Optional: copy `frontend/.env.example` → `.env` for landing Spline scene URL.

---

## 3. Langfuse (optional)

**Self-hosted:**

```powershell
docker compose -f docker-compose.langfuse.yml up -d
```

Create a project at http://localhost:3000 and set:

```ini
LANGFUSE_HOST=http://localhost:3000
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_DASHBOARD_URL=http://localhost:3000
```

**Langfuse Cloud** — set `LANGFUSE_HOST` / keys / `LANGFUSE_DASHBOARD_URL` to your Cloud region (e.g. `https://jp.cloud.langfuse.com`).

Restart the backend. Traces appear under **Observability**; each contract analysis is one trace with nested generations.

---

## 4. dots.ocr (optional)

Default extraction is local (PyMuPDF / python-docx). For a dots.ocr server:

```ini
DOTS_OCR_URL=http://localhost:8000
```

The adapter calls `{DOTS_OCR_URL}/v1/ocr` and falls back if unreachable.

---

## Using the product

1. **Sign up** a company → **Policy Portal**.
2. Fill **Legal / Compliance / Financial** fields (Auto-fill available). Configure **standard contracts** per type. **Submit** (agents use the submitted policy; drafts do not).
3. Open **Workspace** → message and/or **attach a contract**. Watch the **agent flow** and event log on the right.
4. Confirm contract type if prompted, then review the **executive summary** in chat.
5. Ask follow-up questions (markdown answers, grounded on this contract).
6. Open **Analytics** for portfolio stats, pipeline stages, and per-contract findings; **Export PDF** from the contract analytics page.

### Missing-clause demo

Builtin templates are seeded from `backend/samples/general_clauses/` (NDA, MSA, lease, employment, etc.).

1. Policy → NDA → use general clauses → Submit.
2. Upload `backend/samples/general_clauses/standard_nda.txt` → few/no missing clauses.
3. Upload a version with a section removed → expect **Missing clause** findings with `standard_reference`.

---

## Workspace ↔ Analytics

Both features share the same analysis artifacts:

| Source | Workspace | Analytics |
|--------|-----------|-----------|
| SSE events + `ContractEvent` | Live agent flow / log | — |
| `findings` | Feeds summary + chat | Full findings list (filter by agent / severity) |
| `executive_summary` | Summary card in chat | Overview, key risks, recommendations |
| `contracts.status` | Header badge | Pipeline status bars |

Links: Workspace → **View contract analytics**; Analytics → **Open workspace**.

---

## Configuration reference

All settings: `backend/.env` (see [`.env.example`](backend/.env.example)).

Notable groups:

- **LLM** — `LLM_PRIMARY`, OpenAI / Groq / Gemini / Ollama (+ `OLLAMA_FAST`)
- **RAG** — `EMBEDDING_MODEL`, `RAG_TOP_K`, `RAG_CONFIDENCE_THRESHOLD`, `CUAD_FULL`
- **Template / missing clause** — `TEMPLATE_*`, coverage window / workers / seed
- **Domain agents** — `POLICY_ANALYSIS_TEMPERATURE`, `POLICY_ANALYSIS_SEED`, `AGENTIC_*`
- **Chat** — `CHAT_*` context caps
- **Langfuse** — `LANGFUSE_HOST`, keys, `LANGFUSE_DASHBOARD_URL`

---

## Design decisions

| Decision | Why |
|----------|-----|
| **Multi-agent, not one prompt** | Mirrors a real review team; parallel domain + missing-clause coverage a single pass cannot match. |
| **Swappable agent registry** | New domain agents register in `core/agents.py` without rewriting the orchestrator. |
| **RAG + LLM classification** | Grounds CUAD labels in examples; confidence gate chooses `rag+llm` vs `llm-direct`. |
| **Label-based routing** | Each clause only hits relevant agents; unclassified fans out so nothing is dropped. |
| **One LLM gateway** | All calls through `llm/client.py` with provider failover and Langfuse hooks. |
| **Determinism (temp 0, seeds)** | Repeatable findings for demos and audits (best-effort across providers). |
| **Template matching** | Detects *absence* (missing / weak), not only present-clause risk. |
| **Executive synthesis** | Counts are deterministic; overview / key risks / recommendations are LLM-curated for leaders. |
| **SSE + persisted events** | Live transparency and replay after reconnect. |
| **SQLite** | Local-first PoC with no external DB required. |

---

## Evaluating multi-agent vs single-agent

Read-only harness: loads a completed contract’s multi-agent findings and compares to one generic “review the whole contract” call on the same gateway.

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.eval.single_vs_multi --latest
# --contract-id 12
# --md report.md
# --json
```

Does not modify the pipeline. Typical result: multi-agent separates domains, flags missing clauses, and cites clause-level evidence; single-agent returns a flat unattributed list.

---

## Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/ -q
```

Includes template matching, agent registry, policy overrides, legal / compliance agentic paths, and determinism checks.

---

## Known limitations

- Findings quality tracks **submitted policy** completeness (“policy silent” when empty).
- Cost and latency scale with clause count (classify + domain + coverage calls).
- OCR quality varies on scanned / complex PDFs.
- Missing-clause coverage needs a standard template for that contract type.
- Classification is English / CUAD-centric; unmatched clauses become `Unclassified`.
- Risk findings carry severity and rationale, not a separate numeric confidence score.
- Determinism is best-effort across model/provider changes.
- **Decision support, not legal advice** — a human should review outputs.

---

## Project layout

```
backend/
  app/
    core/          labels, agent registry, templates, observability
    llm/           provider client + prompts
    ocr/           dots.ocr + local fallback
    rag/           CUAD + Chroma store
    templates/     standard contracts, coverage, type suggest
    pipeline/      orchestrator, splitter, classifiers, domain + missing + executive, SSE events
    routers/       auth, policies, templates, contracts, chat, observability
    eval/          single-vs-multi and classify accuracy harnesses
    tools/         optional ReAct tools (severity, compliance, policy, retrieval)
  samples/         demo contracts + general_clauses standards
  tests/
  .env.example

frontend/
  src/
    v2/            primary app (Workspace, Analytics, Policy, Observability)
      pages/       ChatWorkspace, Analytics, ContractAnalytics, Onboarding, Observability
      components/  chat/, analytics/, events/, policy/, layout/, ui/
      hooks/       useContractSession, useContractsList
      lib/         chatSession, agentFlow, eventSummary, PDF export, …
    pages/         classic UI under /old
    lib/           api (REST + SSE), auth

docker-compose.langfuse.yml
```

---

## Health check

```powershell
curl http://localhost:8000/api/health
```

Returns active LLM provider, configuration flags, and Langfuse status.
