import { useEffect, useState } from "react";
import { api } from "../../lib/api";

export function useContractsList(pollMs = 10000) {
  const [contracts, setContracts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const list = await api("/api/contracts");
      setContracts(list);
      setError("");
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const interval = setInterval(load, pollMs);
    return () => clearInterval(interval);
  }, [pollMs]);

  return { contracts, loading, error, reload: load };
}
