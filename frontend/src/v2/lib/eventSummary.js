const PHASES = [
  { id: "extract", label: "Extracting document text", phases: ["extract", "start"] },
  { id: "split", label: "Splitting into clauses", phases: ["split"] },
  { id: "classify", label: "Classifying clauses", phases: ["classify", "embed"] },
  { id: "template", label: "Matching template", phases: ["template_match"] },
  { id: "analyze", label: "Analyzing risks", phases: ["analyze"] },
  { id: "summary", label: "Executive summary", phases: ["summary", "done"] },
];

export const CHAT_THINKING_STEPS = [
  { id: "context", label: "Reading contract context" },
  { id: "findings", label: "Reviewing findings & clauses" },
  { id: "answer", label: "Generating answer" },
];

function phaseForEvent(ev) {
  if (ev.type === "template_match") return "template";
  if (ev.type === "clause") return "classify";
  if (ev.type === "finding") return "analyze";
  if (ev.type === "summary") return "summary";
  if (ev.type === "done") return "summary";
  if (ev.type === "error") return null;
  if (ev.phase) {
    const match = PHASES.find((p) => p.phases.includes(ev.phase));
    if (match) return match.id;
  }
  if (ev.type === "status" && ev.phase === "extract") return "extract";
  return null;
}

export function buildStepTimeline(events) {
  const steps = PHASES.map((p) => ({
    id: p.id,
    label: p.label,
    status: "pending",
    detail: "",
    count: 0,
  }));

  let hasError = false;
  let activeId = null;

  for (const ev of events) {
    if (ev.type === "error") {
      hasError = true;
      if (activeId) {
        const step = steps.find((s) => s.id === activeId);
        if (step) {
          step.status = "error";
          step.detail = ev.message;
        }
      }
      continue;
    }

    const pid = phaseForEvent(ev);
    if (!pid) continue;

    const idx = steps.findIndex((s) => s.id === pid);
    if (idx === -1) continue;

    for (let i = 0; i < idx; i++) {
      if (steps[i].status === "pending" || steps[i].status === "active") {
        steps[i].status = "done";
      }
    }

    const step = steps[idx];
    step.status = "active";
    activeId = pid;

    if (ev.type === "clause") step.count += 1;
    if (ev.type === "finding" && ev.data?.is_risk) step.count += 1;

    if (ev.message) step.detail = ev.message;
    if (ev.type === "template_match" && ev.data?.name) {
      step.detail = `Matched: ${ev.data.name}`;
    }
    if (ev.type === "clause" && step.count > 0) {
      step.detail = `Classified ${step.count} clause${step.count !== 1 ? "s" : ""}`;
    }
    if (ev.type === "finding" && step.count > 0) {
      step.detail = `Found ${step.count} risk${step.count !== 1 ? "s" : ""}`;
    }
    if (ev.type === "summary" || ev.type === "done") {
      step.status = "done";
      step.detail = ev.message || "Complete";
      for (let i = 0; i <= idx; i++) steps[i].status = "done";
    }
  }

  const terminal = events.some((e) => e.type === "done" || e.type === "error");
  if (terminal && !hasError) {
    steps.forEach((s) => {
      if (s.status === "active" || s.status === "pending") s.status = "done";
    });
    const summaryStep = steps.find((s) => s.id === "summary");
    if (summaryStep && !summaryStep.detail) summaryStep.detail = "Complete";
  } else if (!terminal && activeId) {
    const activeIdx = steps.findIndex((s) => s.id === activeId);
    steps.forEach((s, i) => {
      if (i < activeIdx && s.status !== "error") s.status = "done";
    });
  }

  return steps;
}

/** All phases complete — used when analysis finished but events are unavailable. */
export function buildCompletedStepTimeline() {
  return PHASES.map((p) => ({
    id: p.id,
    label: p.label,
    status: "done",
    detail: p.id === "summary" ? "Complete" : "",
    count: 0,
  }));
}

export function buildStepTimelineForContract(events, contractStatus) {
  const terminal =
    contractStatus === "done" || contractStatus === "cancelled" || contractStatus === "error";
  const steps = buildStepTimeline(events);
  if (!terminal) return steps;
  const stuck = steps.every((s) => s.status === "pending");
  if (stuck || events.length === 0) return buildCompletedStepTimeline();
  return steps;
}

/** Freeze BTS steps when the user stops analysis mid-run. */
export function buildStoppedStepTimeline(events) {
  const steps = buildStepTimeline(events);
  for (const step of steps) {
    if (step.status === "active") {
      step.status = "stopped";
      step.detail = "Stopped";
    } else if (step.status === "pending") {
      step.status = "stopped";
      step.detail = "Skipped";
    }
  }
  return steps;
}

/** Only reveal steps that have started — progressive one-by-one display */
export function getVisibleSteps(steps) {
  if (!steps?.length) return [];
  const lastActive = steps.findIndex((s) => s.status === "active");
  const lastDone = steps.reduce(
    (acc, s, i) => (s.status === "done" || s.status === "error" || s.status === "stopped" ? i : acc),
    -1
  );
  const lastRevealed = Math.max(lastActive, lastDone);
  if (lastRevealed === -1) {
    const isChatThinking = steps.some((s) =>
      s.id === "context" || s.id === "findings" || s.id === "answer"
    );
    if (isChatThinking) {
      return [{ id: "thinking", label: "Thinking…", status: "active", detail: "" }];
    }
    return [{ id: "starting", label: "Starting analysis…", status: "active", detail: "Preparing agents" }];
  }
  return steps.slice(0, lastRevealed + 1);
}

export function buildChatThinkingSteps(phase) {
  const steps = CHAT_THINKING_STEPS.map((s) => ({
    ...s,
    status: "pending",
    detail: "",
  }));
  const idx = steps.findIndex((s) => s.id === phase);
  steps.forEach((s, i) => {
    if (i < idx) s.status = "done";
    else if (i === idx) s.status = "active";
  });
  if (phase === "done") steps.forEach((s) => { s.status = "done"; });
  return getVisibleSteps(steps);
}

export function isTerminalStatus(status) {
  return status === "done" || status === "error" || status === "cancelled";
}

export function isRunningStatus(status) {
  return status && !isTerminalStatus(status) && status !== "awaiting_type";
}

function isFieldEntry(value) {
  return value && typeof value === "object" && ("value" in value || "label" in value);
}

export function getSectionFields(section) {
  if (!section || typeof section !== "object") return [];
  return Object.entries(section).filter(([, v]) => isFieldEntry(v));
}
