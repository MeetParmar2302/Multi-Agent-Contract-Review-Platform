import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams, useLocation, Link } from "react-router-dom";
import { api, streamSSE } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { useContractSession } from "../hooks/useContractSession";
import { buildStepTimeline, buildStepTimelineForContract, buildChatThinkingSteps, buildStoppedStepTimeline } from "../lib/eventSummary";
import {
  saveDraftMessages,
  loadDraftMessages,
  saveContractMessages,
  loadContractMessages,
  clearContractMessages,
  hasFileMessage,
  fetchTextSessions,
  fetchTextSessionHistory,
  deleteTextSessionApi,
  sessionTitleFromMessages,
  touchContractActivity,
  enrichContractsWithActivity,
  sessionActivityFingerprint,
  historyRowsToChatMessages,
  normalizeSessionTimestamp,
  sessionSortTime,
} from "../lib/chatSession";
import ChatLayout from "../layouts/ChatLayout";
import SessionsSidebar from "../components/chat/SessionsSidebar";
import MessageList from "../components/chat/MessageList";
import ChatComposer from "../components/chat/ChatComposer";
import LiveEventsPanel from "../components/events/LiveEventsPanel";
import { Button } from "../components/ui/button";
import { Sheet, SheetContent, SheetTrigger } from "../components/ui/sheet";
import { Badge } from "../components/ui/badge";
import ConfirmDialog from "../components/ui/confirm-dialog";
import { Loader2, PanelRight, PanelLeft, BarChart3 } from "lucide-react";

let msgId = 0;
const nextId = () => `msg-${++msgId}`;

function restoreRefsFromMessages(msgs, refs) {
  const steps = msgs.find((m) => m.type === "assistant_steps");
  if (steps) refs.stepsMsgIdRef.current = steps.id;
  if (msgs.some((m) => m.type === "assistant_summary")) refs.summaryAddedRef.current = true;
  if (msgs.some((m) => m.type === "assistant_type_confirm")) refs.typeConfirmAddedRef.current = true;
  if (msgs.some((m) => m.type === "assistant_reply" || m.type === "assistant_chat")) {
    refs.chatLoadedRef.current = true;
  }
}

export default function ChatWorkspace() {
  const { contractId, sessionId } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const { user } = useAuth();
  const [messages, setMessages] = useState([]);
  const [contractTypes, setContractTypes] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [recentContracts, setRecentContracts] = useState([]);
  const [textSessions, setTextSessions] = useState([]);
  const [sessionsLoading, setSessionsLoading] = useState(true);
  const [deletingId, setDeletingId] = useState(null);
  const [pendingDelete, setPendingDelete] = useState(null);

  const contractInitRef = useRef(null);
  const textInitRef = useRef(null);
  const stepsMsgIdRef = useRef(null);
  const summaryAddedRef = useRef(false);
  const typeConfirmAddedRef = useRef(false);
  const chatLoadedRef = useRef(false);
  const chatPhaseTimerRef = useRef(null);
  const contractMsgBaselineRef = useRef({ contractId: null, fingerprint: null });
  const contractStatusRef = useRef({});
  const suppressSidebarBumpRef = useRef(false);
  const chatHistorySettledRef = useRef(false);
  const textMsgBaselineRef = useRef({ sessionId: null, fingerprint: null });
  /** Which route the in-memory `messages` array belongs to — prevents cross-session writes. */
  const messagesOwnerRef = useRef(null);
  const refs = { stepsMsgIdRef, summaryAddedRef, typeConfirmAddedRef, chatLoadedRef };

  const { contract, events, loading, running, userStopped, cancelling, cancel, confirmType, fetchDetail } =
    useContractSession(contractId);

  const analysisStopped = userStopped || contract?.status === "cancelled";

  const policyReady = user?.template_status === "submitted";
  const fileAttached = hasFileMessage(messages);
  const allowUpload = !contractId && !fileAttached && !uploading;
  const companyId = user?.company_id;

  const loadSessions = useCallback(() => {
    return api("/api/contracts")
      .then((rows) => {
        const enriched = companyId ? enrichContractsWithActivity(companyId, rows) : rows;
        setRecentContracts(
          [...enriched].sort(
            (a, b) =>
              sessionSortTime(b.last_activity_at || normalizeSessionTimestamp(b) || b.created_at) -
              sessionSortTime(a.last_activity_at || normalizeSessionTimestamp(a) || a.created_at)
          )
        );
      })
      .catch(() => {})
      .finally(() => setSessionsLoading(false));
  }, [companyId]);

  const bumpTextSessionInSidebar = useCallback((id, title) => {
    const now = new Date().toISOString();
    setTextSessions((prev) => {
      const existing = prev.find((s) => s.id === id);
      const rest = prev.filter((s) => s.id !== id);
      return [{ id, title: title || existing?.title || "Text chat", updatedAt: now }, ...rest];
    });
  }, []);

  const refreshTextSessions = useCallback(() => {
    return fetchTextSessions()
      .then(setTextSessions)
      .catch(() => {
        setTextSessions([]);
        return [];
      });
  }, []);

  useEffect(() => {
    api("/api/policy/contract-types")
      .then((res) => setContractTypes(res.types || []))
      .catch(() => {});
    loadSessions();
    refreshTextSessions();
  }, [loadSessions, refreshTextSessions]);

  const bumpContractSidebar = useCallback(() => {
    if (!companyId || !contractId) return;
    touchContractActivity(companyId, contractId);
    setRecentContracts((prev) =>
      enrichContractsWithActivity(companyId, prev).sort(
        (a, b) =>
          sessionSortTime(b.last_activity_at || normalizeSessionTimestamp(b) || b.created_at) -
          sessionSortTime(a.last_activity_at || normalizeSessionTimestamp(a) || a.created_at)
      )
    );
  }, [companyId, contractId]);

  const finishContractHydration = useCallback(() => {
    if (!contractId || !suppressSidebarBumpRef.current) return;
    if (contractInitRef.current !== contractId) return;
    contractMsgBaselineRef.current = {
      contractId,
      fingerprint: sessionActivityFingerprint(messages),
    };
    suppressSidebarBumpRef.current = false;
  }, [contractId, messages]);

  const finishTextHydration = useCallback(() => {
    if (!sessionId || contractId || !suppressSidebarBumpRef.current) return;
    if (textInitRef.current !== sessionId) return;
    textMsgBaselineRef.current = {
      sessionId,
      fingerprint: sessionActivityFingerprint(messages),
    };
    suppressSidebarBumpRef.current = false;
  }, [sessionId, contractId, messages]);

  // Persist contract chat; bump sidebar order only on meaningful message changes
  useEffect(() => {
    if (!contractId || messages.length === 0) return;
    if (messagesOwnerRef.current !== `contract:${contractId}`) return;

    saveContractMessages(contractId, messages);

    const fingerprint = sessionActivityFingerprint(messages);
    const baseline = contractMsgBaselineRef.current;

    if (baseline.contractId !== contractId) {
      contractMsgBaselineRef.current = { contractId, fingerprint };
      return;
    }

    if (suppressSidebarBumpRef.current) return;

    if (fingerprint !== baseline.fingerprint) {
      contractMsgBaselineRef.current.fingerprint = fingerprint;
      bumpContractSidebar();
    }
  }, [contractId, messages, bumpContractSidebar]);

  // Text sessions are persisted on the server; refresh sidebar after meaningful updates.
  useEffect(() => {
    if (sessionId && !contractId && messages.length > 0 && !uploading && !fileAttached) {
      if (messagesOwnerRef.current !== `text:${sessionId}`) return;

      const fingerprint = sessionActivityFingerprint(messages);
      const baseline = textMsgBaselineRef.current;
      if (baseline.sessionId !== sessionId) {
        textMsgBaselineRef.current = { sessionId, fingerprint };
        return;
      }
      if (suppressSidebarBumpRef.current) return;
      if (fingerprint !== baseline.fingerprint) {
        textMsgBaselineRef.current.fingerprint = fingerprint;
        refreshTextSessions();
      }
    }
  }, [sessionId, contractId, messages, uploading, fileAttached, refreshTextSessions]);

  // End contract hydration after async restore (chat history, summary) on terminal sessions
  useEffect(() => {
    if (!contractId || !suppressSidebarBumpRef.current || !contract) return;
    const terminal = contract.status === "done" || contract.status === "cancelled";
    const hasSummaryMessage = messages.some((m) => m.type === "assistant_summary");
    const summaryPending =
      terminal && Boolean(contract.executive_summary) && !hasSummaryMessage;
    if (terminal && (!chatHistorySettledRef.current || summaryPending)) return;
    if (!terminal) return;
    finishContractHydration();
  }, [
    contractId,
    contract?.status,
    contract?.executive_summary,
    messages,
    finishContractHydration,
    contract,
  ]);

  // Bump activity only when analysis status transitions (not on initial open)
  useEffect(() => {
    if (!contractId || !companyId || !contract?.status) return;
    const prev = contractStatusRef.current[contractId];
    contractStatusRef.current[contractId] = contract.status;
    if (suppressSidebarBumpRef.current) return;
    if (prev !== undefined && prev !== contract.status) {
      bumpContractSidebar();
    }
  }, [contractId, companyId, contract?.status, bumpContractSidebar]);

  // End text-session hydration after stored messages are applied
  useEffect(() => {
    if (!sessionId || contractId || messages.length === 0) return;
    if (!suppressSidebarBumpRef.current) return;
    if (textInitRef.current !== sessionId) return;
    if (sessionActivityFingerprint(messages) !== textMsgBaselineRef.current.fingerprint) return;
    finishTextHydration();
  }, [sessionId, contractId, messages, finishTextHydration]);

  // Fresh chat at /chat (no contract, no text session)
  useEffect(() => {
    if (contractId || sessionId) return;
    textInitRef.current = null;
    contractInitRef.current = null;
    stepsMsgIdRef.current = null;
    summaryAddedRef.current = false;
    typeConfirmAddedRef.current = false;
    chatLoadedRef.current = false;
    messagesOwnerRef.current = null;
    setMessages([]);
  }, [contractId, sessionId]);

  // Load text-only session
  useEffect(() => {
    if (!sessionId || contractId) return;
    if (textInitRef.current === sessionId && messagesOwnerRef.current === `text:${sessionId}`) return;

    messagesOwnerRef.current = null;
    textInitRef.current = sessionId;
    contractInitRef.current = null;
    stepsMsgIdRef.current = null;
    summaryAddedRef.current = false;
    typeConfirmAddedRef.current = false;
    chatLoadedRef.current = false;

    fetchTextSessionHistory(sessionId)
      .then((rows) => {
        suppressSidebarBumpRef.current = true;
        const chatMsgs = historyRowsToChatMessages(rows, nextId);
        textMsgBaselineRef.current = {
          sessionId,
          fingerprint: sessionActivityFingerprint(chatMsgs),
        };
        messagesOwnerRef.current = `text:${sessionId}`;
        setMessages(chatMsgs);
        restoreRefsFromMessages(chatMsgs, refs);
        chatLoadedRef.current = chatMsgs.length > 0;
        chatHistorySettledRef.current = true;
      })
      .catch(() => {
        navigate("/chat", { replace: true });
      });
  }, [sessionId, contractId, navigate]);

  // Contract session switch — load draft, stored, or fresh
  useEffect(() => {
    if (!contractId) return;
    if (contractInitRef.current === contractId && messagesOwnerRef.current === `contract:${contractId}`) {
      return;
    }

    messagesOwnerRef.current = null;
    contractInitRef.current = contractId;
    textInitRef.current = null;
    stepsMsgIdRef.current = null;
    summaryAddedRef.current = false;
    typeConfirmAddedRef.current = false;
    chatLoadedRef.current = false;
    chatHistorySettledRef.current = false;

    const draft =
      loadDraftMessages() ||
      location.state?.preservedMessages ||
      loadContractMessages(contractId);

    if (location.state?.preservedMessages) {
      window.history.replaceState({}, "", location.pathname);
    }

    if (draft?.length) {
      suppressSidebarBumpRef.current = true;
      contractMsgBaselineRef.current = {
        contractId,
        fingerprint: sessionActivityFingerprint(draft),
      };
      messagesOwnerRef.current = `contract:${contractId}`;
      setMessages(draft);
      restoreRefsFromMessages(draft, refs);
      if (chatLoadedRef.current) {
        chatHistorySettledRef.current = true;
      }
    } else {
      suppressSidebarBumpRef.current = false;
      contractMsgBaselineRef.current = { contractId, fingerprint: "" };
      messagesOwnerRef.current = `contract:${contractId}`;
      setMessages([]);
    }
  }, [contractId, location.state, location.pathname]);

  // Append contract analysis messages (preserve prior chat)
  useEffect(() => {
    if (!contractId || !contract || stepsMsgIdRef.current) return;

    const stepsId = nextId();
    stepsMsgIdRef.current = stepsId;

    setMessages((m) => {
      const hasFile = m.some(
        (msg) => msg.type === "user_file" && msg.filename === contract.filename
      );
      const hasSteps = m.some((msg) => msg.type === "assistant_steps");
      if (hasSteps) return m;

      const next = [...m];
      if (!hasFile) {
        next.push({ id: nextId(), type: "user_file", filename: contract.filename });
      }
      next.push({ id: stepsId, type: "assistant_steps", steps: buildStepTimelineForContract(events, contract?.status) });
      return next;
    });
  }, [contractId, contract?.filename, contract, events]);

  useEffect(() => {
    if (!stepsMsgIdRef.current) return;

    const sid = stepsMsgIdRef.current;
    const steps = analysisStopped
      ? buildStoppedStepTimeline(events)
      : buildStepTimelineForContract(events, contract?.status);
    setMessages((m) => m.map((msg) => (msg.id === sid ? { ...msg, steps } : msg)));

    const terminal =
      contract?.status === "done" ||
      contract?.status === "cancelled" ||
      analysisStopped;
    if (suppressSidebarBumpRef.current && terminal && !running) {
      return;
    }

    if (analysisStopped) return;

    if (contract?.status === "awaiting_type" && !typeConfirmAddedRef.current) {
      typeConfirmAddedRef.current = true;
      setMessages((m) => {
        if (m.some((msg) => msg.type === "assistant_type_confirm")) return m;
        return [...m, { id: nextId(), type: "assistant_type_confirm" }];
      });
    }

    const summaryEv = events.find((e) => e.type === "summary");
    if (summaryEv?.data && !summaryAddedRef.current) {
      summaryAddedRef.current = true;
      setMessages((m) => {
        if (m.some((msg) => msg.type === "assistant_summary")) return m;
        return [...m, { id: nextId(), type: "assistant_summary", summary: summaryEv.data }];
      });
      loadSessions();
    } else if (contract?.executive_summary && contract.status === "done" && !summaryAddedRef.current) {
      summaryAddedRef.current = true;
      setMessages((m) => {
        if (m.some((msg) => msg.type === "assistant_summary")) return m;
        return [...m, { id: nextId(), type: "assistant_summary", summary: contract.executive_summary }];
      });
    }
  }, [events, contract?.status, contract?.executive_summary, analysisStopped, loadSessions]);

  useEffect(() => {
    if (!contractId) return;
    if (contract?.status !== "done" && contract?.status !== "cancelled") return;

    if (chatLoadedRef.current) {
      chatHistorySettledRef.current = true;
      return;
    }

    chatLoadedRef.current = true;
    api(`/api/contracts/${contractId}/chat/history`)
      .then((rows) => {
        if (!Array.isArray(rows) || rows.length === 0) return;
        const chatMsgs = [];
        for (const r of rows) {
          if (r.role === "user") {
            chatMsgs.push({ id: nextId(), type: "user_text", text: r.text });
          } else {
            chatMsgs.push({
              id: nextId(),
              type: "assistant_reply",
              text: r.text,
              steps: buildChatThinkingSteps("done"),
            });
          }
        }
        setMessages((m) => {
          const hasChat = m.some((msg) => msg.type === "assistant_reply" && msg.text);
          if (hasChat) return m;
          return [...m, ...chatMsgs];
        });
      })
      .catch(() => {})
      .finally(() => {
        chatHistorySettledRef.current = true;
      });
  }, [contractId, contract?.status]);

  useEffect(() => () => clearInterval(chatPhaseTimerRef.current), []);

  const handleUpload = async (file) => {
    if (contractId || fileAttached) return;

    const fileMsg = { id: nextId(), type: "user_file", filename: file.name, size: file.size };

    if (!policyReady) {
      setMessages((m) => [
        ...m,
        fileMsg,
        {
          id: nextId(),
          type: "assistant_reply",
          text: "Complete Policy Portal setup first so agents know your company's risk positions.",
          steps: buildChatThinkingSteps("done"),
        },
      ]);
      return;
    }

    setUploading(true);
    suppressSidebarBumpRef.current = false;

    const fromTextSession = sessionId;

    let preserved = null;
    setMessages((m) => {
      preserved = [...m, fileMsg];
      return preserved;
    });

    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await api("/api/contracts/upload", { method: "POST", body: fd });

      if (fromTextSession) {
        setTextSessions((prev) => prev.filter((s) => s.id !== fromTextSession));
        try {
          await deleteTextSessionApi(fromTextSession);
        } catch {
          /* best effort — sidebar already optimistically updated */
        }
        textInitRef.current = null;
        await refreshTextSessions();
      }

      saveDraftMessages(preserved);
      saveContractMessages(res.contract_id, preserved);
      if (companyId) touchContractActivity(companyId, res.contract_id);
      navigate(`/chat/${res.contract_id}`, { state: { preservedMessages: preserved } });
      await loadSessions();
    } catch (e) {
      setMessages((m) => [...m, { id: nextId(), type: "system", text: e.message, error: true }]);
    } finally {
      setUploading(false);
    }
  };

  const runChatThinkingAnimation = useCallback((replyId, onComplete) => {
    const phases = ["context", "findings", "answer"];
    let i = 0;
    clearInterval(chatPhaseTimerRef.current);
    chatPhaseTimerRef.current = setInterval(() => {
      setMessages((m) =>
        m.map((msg) =>
          msg.id === replyId ? { ...msg, steps: buildChatThinkingSteps(phases[i]) } : msg
        )
      );
      i += 1;
      if (i >= phases.length) {
        clearInterval(chatPhaseTimerRef.current);
        onComplete?.();
      }
    }, 400);
  }, []);

  const handleSendText = useCallback(
    (text) => {
      if (streaming || running) return;
      suppressSidebarBumpRef.current = false;

      const replyId = nextId();
      const userMsg = { id: nextId(), type: "user_text", text };
      const replyMsg = {
        id: replyId,
        type: "assistant_reply",
        text: "",
        ...(contractId ? { steps: buildChatThinkingSteps("context") } : {}),
      };

      setMessages((m) => [...m, userMsg, replyMsg]);

      setStreaming(true);
      if (contractId) {
        runChatThinkingAnimation(replyId, () => {});
      }

      const path = contractId ? `/api/contracts/${contractId}/chat` : "/api/chat";
      const body = contractId
        ? { question: text }
        : { question: text, ...(sessionId ? { session_id: sessionId } : {}) };

      const withReplySteps = (patch) => {
        if (!contractId) {
          const { steps: _steps, ...rest } = patch;
          return rest;
        }
        return patch;
      };

      streamSSE(path, {
        method: "POST",
        body,
        onEvent: (ev) => {
          if (ev.type === "token") {
            setMessages((m) =>
              m.map((msg) =>
                msg.id === replyId
                  ? withReplySteps({
                      ...msg,
                      text: msg.text + ev.text,
                      ...(contractId ? { steps: buildChatThinkingSteps("answer") } : {}),
                    })
                  : msg
              )
            );
          } else if (ev.type === "done") {
            setMessages((m) =>
              m.map((msg) =>
                msg.id === replyId
                  ? withReplySteps({
                      ...msg,
                      ...(contractId ? { steps: buildChatThinkingSteps("done") } : {}),
                    })
                  : msg
              )
            );
            setStreaming(false);
            if (!contractId && ev.session_id && !sessionId) {
              textInitRef.current = ev.session_id;
              messagesOwnerRef.current = `text:${ev.session_id}`;
              bumpTextSessionInSidebar(ev.session_id, sessionTitleFromMessages([userMsg, replyMsg]));
              navigate(`/chat/s/${ev.session_id}`, { replace: true });
              refreshTextSessions();
            } else if (!contractId && sessionId) {
              bumpTextSessionInSidebar(sessionId);
              refreshTextSessions();
            }
          }
        },
        onError: () => {
          setMessages((m) =>
            m.map((msg) =>
              msg.id === replyId
                ? withReplySteps({
                    ...msg,
                    text: "[connection error]",
                    ...(contractId ? { steps: buildChatThinkingSteps("done") } : {}),
                  })
                : msg
            )
          );
          setStreaming(false);
        },
        onDone: () => setStreaming(false),
      });
    },
    [contractId, sessionId, messages, companyId, streaming, running, runChatThinkingAnimation, navigate, refreshTextSessions, bumpTextSessionInSidebar]
  );

  const requestDeleteContract = (id, label) => {
    setPendingDelete({
      kind: "contract",
      id: String(id),
      label: label || "this contract review session",
    });
  };

  const requestDeleteTextSession = (id, label) => {
    setPendingDelete({
      kind: "text",
      id,
      label: label || "this chat session",
    });
  };

  const performDelete = async () => {
    if (!pendingDelete) return;
    const { kind, id, label } = pendingDelete;
    setDeletingId(`${kind}-${id}`);
    try {
      if (kind === "contract") {
        await api(`/api/contracts/${id}`, { method: "DELETE" });
        clearContractMessages(id);
        loadSessions();
        if (String(contractId) === String(id)) navigate("/chat");
      } else {
        await deleteTextSessionApi(id);
        refreshTextSessions();
        if (sessionId === id) navigate("/chat");
      }
      setPendingDelete(null);
    } catch (e) {
      setMessages((m) => [
        ...m,
        { id: nextId(), type: "system", text: e.message || `Could not delete ${label}.`, error: true },
      ]);
    } finally {
      setDeletingId(null);
    }
  };

  const handleDeleteContract = requestDeleteContract;
  const handleDeleteTextSession = requestDeleteTextSession;

  const textSessionTitle =
    sessionId && !contractId ? sessionTitleFromMessages(messages) : null;

  const handleConfirmType = async (contractType) => {
    suppressSidebarBumpRef.current = false;
    await confirmType(contractType);
    typeConfirmAddedRef.current = false;
    setMessages((m) => m.filter((msg) => msg.type !== "assistant_type_confirm"));
    await fetchDetail();
  };

  const header = (
    <div className="px-3 py-2 flex items-center justify-between gap-2 shrink-0 border-b border-border/50 bg-background/80 backdrop-blur-sm">
      <div className="flex items-center gap-2 min-w-0 lg:hidden">
        <Sheet>
          <SheetTrigger asChild>
            <Button variant="ghost" size="icon" className="h-8 w-8">
              <PanelLeft className="h-4 w-4" />
            </Button>
          </SheetTrigger>
          <SheetContent side="left" className="w-72 p-0">
            <SessionsSidebar
              contracts={recentContracts}
              textSessions={textSessions}
              loading={sessionsLoading}
              onDeleteContract={handleDeleteContract}
              onDeleteTextSession={handleDeleteTextSession}
              deletingId={deletingId}
            />
          </SheetContent>
        </Sheet>
      </div>

      <div className="flex items-center gap-2 min-w-0 flex-1">
        {contract ? (
          <>
            <span className="text-sm font-medium truncate">{contract.filename}</span>
            <Badge variant="secondary" className="text-[10px] capitalize shrink-0">
              {analysisStopped ? "cancelled" : contract.status?.replace(/_/g, " ")}
            </Badge>
          </>
        ) : textSessionTitle ? (
          <span className="text-sm font-medium truncate">{textSessionTitle}</span>
        ) : (
          <span className="text-sm text-muted-foreground">New review</span>
        )}
        {loading && <Loader2 className="h-3.5 w-3.5 animate-spin text-muted-foreground" />}
      </div>

      <div className="flex items-center gap-1 shrink-0">
        {!policyReady && (
          <Button variant="ghost" size="sm" className="h-8 text-xs hidden sm:inline-flex" asChild>
            <Link to="/policy">Setup policy</Link>
          </Button>
        )}
        <Sheet>
          <SheetTrigger asChild>
            <Button variant="ghost" size="icon" className="h-8 w-8 lg:hidden">
              <PanelRight className="h-4 w-4" />
            </Button>
          </SheetTrigger>
          <SheetContent side="right" className="w-full sm:max-w-sm p-0">
            <LiveEventsPanel
              events={events}
              running={running}
              stopped={analysisStopped}
              contractId={contractId}
            />
          </SheetContent>
        </Sheet>
      </div>
    </div>
  );

  return (
    <>
      <ConfirmDialog
        open={!!pendingDelete}
        onOpenChange={(open) => !open && !deletingId && setPendingDelete(null)}
        title="Delete session?"
        description={
          pendingDelete
            ? `“${pendingDelete.label}” will be permanently removed. This cannot be undone.`
            : ""
        }
        confirmLabel="Delete"
        onConfirm={performDelete}
        loading={!!deletingId}
        destructive
      />
      <ChatLayout
      header={header}
      sessions={
        <SessionsSidebar
          contracts={recentContracts}
          textSessions={textSessions}
          loading={sessionsLoading}
          onDeleteContract={handleDeleteContract}
          onDeleteTextSession={handleDeleteTextSession}
          deletingId={deletingId}
        />
      }
      chat={
        <div className="flex flex-col h-full min-h-0">
          <div className="workspace-panel-header normal-case font-medium text-foreground/70 flex items-center gap-2 shrink-0">
            <span>Conversation</span>
            {contract && (
              <span className="text-[10px] font-normal text-muted-foreground truncate">
                · {contract.filename}
              </span>
            )}
          </div>
          <MessageList
            messages={messages}
            contract={contract}
            contractId={contractId}
            contractTypes={contractTypes}
            onConfirmType={handleConfirmType}
            streaming={streaming}
          />
          {contract?.status === "done" && contractId && (
            <div className="px-4 pb-1 mx-auto max-w-3xl w-full shrink-0">
              <Button variant="outline" size="sm" className="gap-2 h-8 text-xs" asChild>
                <Link to={`/analytics/${contractId}`}>
                  <BarChart3 className="h-3.5 w-3.5" />
                  View contract analytics
                </Link>
              </Button>
            </div>
          )}
          <ChatComposer
            onSendText={handleSendText}
            onUploadFile={handleUpload}
            disabled={streaming}
            uploading={uploading}
            running={running}
            stopping={cancelling}
            onStop={cancel}
            allowUpload={allowUpload}
            placeholder={
              contractId
                ? "Ask about this contract…"
                : fileAttached
                  ? "One document per chat — continue the conversation…"
                  : "Message or attach a contract…"
            }
          />
        </div>
      }
      events={
        <LiveEventsPanel
          events={events}
          running={running}
          stopped={analysisStopped}
          contractId={contractId}
        />
      }
    />
    </>
  );
}
