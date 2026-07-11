import { useCallback, useEffect, useRef, useState } from "react";
import { api, streamSSE } from "../../lib/api";
import { isRunningStatus } from "../lib/eventSummary";

const STOPPED_EVENT = {
  type: "error",
  agent: "system",
  message: "Analysis stopped by user.",
};

export function useContractSession(contractId) {
  const [contract, setContract] = useState(null);
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(!!contractId);
  const abortRef = useRef(null);
  const kickedRef = useRef(false);
  const userStoppedRef = useRef(false);
  const [userStopped, setUserStopped] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [runEpoch, setRunEpoch] = useState(0);

  const fetchDetail = useCallback(async () => {
    if (!contractId) return null;
    const c = await api(`/api/contracts/${contractId}`);
    if (userStoppedRef.current && c.status !== "cancelled") {
      setContract({ ...c, status: "cancelled", error: "Cancelled by user" });
      return { ...c, status: "cancelled", error: "Cancelled by user" };
    }
    setContract(c);
    return c;
  }, [contractId]);

  useEffect(() => {
    if (!contractId) {
      setContract(null);
      setEvents([]);
      setLoading(false);
      userStoppedRef.current = false;
      setUserStopped(false);
      return;
    }

    userStoppedRef.current = false;
    setUserStopped(false);

    let stopped = false;
    setLoading(true);
    setEvents([]);

    (async () => {
      try {
        await fetchDetail();
      } finally {
        if (!stopped) setLoading(false);
      }

      abortRef.current = streamSSE(`/api/contracts/events/contract-${contractId}`, {
        onEvent: (ev) => {
          if (userStoppedRef.current) return;
          setEvents((prev) => {
            if (ev.seq != null && prev.some((e) => e.seq === ev.seq)) return prev;
            return [...prev, ev];
          });
          if (
            ev.type === "done" ||
            ev.type === "error" ||
            ev.type === "summary" ||
            ev.type === "type_suggestion"
          ) {
            fetchDetail();
          }
        },
      });
    })();

    return () => {
      stopped = true;
      abortRef.current?.();
    };
  }, [contractId, runEpoch, fetchDetail]);

  useEffect(() => {
    kickedRef.current = false;
  }, [contractId]);

  useEffect(() => {
    if (
      !contractId ||
      !contract ||
      contract.status !== "uploaded" ||
      events.length > 0 ||
      kickedRef.current ||
      userStoppedRef.current
    ) {
      return;
    }
    const t = setTimeout(async () => {
      try {
        const res = await api(`/api/contracts/${contractId}/kick`, { method: "POST" });
        if (res?.started) {
          kickedRef.current = true;
          setRunEpoch((n) => n + 1);
          await fetchDetail();
        }
      } catch {
        /* ignore */
      }
    }, 5000);
    return () => clearTimeout(t);
  }, [contract, contractId, events.length, fetchDetail]);

  const cancel = async () => {
    if (!contractId || cancelling || userStoppedRef.current) return;
    userStoppedRef.current = true;
    setUserStopped(true);
    setCancelling(true);

    setContract((prev) =>
      prev ? { ...prev, status: "cancelled", error: "Cancelled by user" } : prev
    );
    setEvents((prev) => {
      const last = prev[prev.length - 1];
      if (last?.message === STOPPED_EVENT.message) return prev;
      return [...prev, { ...STOPPED_EVENT, ts: Date.now() / 1000 }];
    });

    abortRef.current?.();
    abortRef.current = null;

    try {
      await api(`/api/contracts/${contractId}/cancel`, { method: "POST" });
    } catch {
      /* 409 if already terminal */
    } finally {
      await fetchDetail();
      setCancelling(false);
    }
  };

  const confirmType = async (contractType) => {
    if (!contractId) return;
    await api(`/api/contracts/${contractId}/confirm-type`, {
      method: "POST",
      body: { contract_type: contractType },
    });
    setRunEpoch((n) => n + 1);
    await fetchDetail();
  };

  const running =
    !userStopped && contract ? isRunningStatus(contract.status) : false;

  return {
    contract,
    events,
    loading,
    running,
    userStopped,
    cancelling,
    fetchDetail,
    cancel,
    confirmType,
    setRunEpoch,
  };
}
