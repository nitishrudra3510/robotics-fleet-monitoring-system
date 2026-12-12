import { useEffect, useState } from 'react';
import { fetchLogs } from '../services/api.js';

const LOG_POLL_INTERVAL_MS = 4000;

export default function useLogMonitoring(filters) {
  const queryString = new URLSearchParams(
    Object.entries(filters).filter(([, value]) => value !== '' && value != null),
  ).toString();
  const [page, setPage] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let active = true;
    let timer;
    let controller;

    const poll = async () => {
      controller = new AbortController();
      setRefreshing(true);
      try {
        const result = await fetchLogs(queryString, controller.signal);
        if (active && !controller.signal.aborted) {
          setPage(result);
          setError(null);
          setLoading(false);
        }
      } catch (requestError) {
        if (active && requestError.name !== 'AbortError') {
          setError(requestError.message || 'Unable to load operational logs.');
          setLoading(false);
        }
      } finally {
        if (active) {
          setRefreshing(false);
          timer = window.setTimeout(poll, LOG_POLL_INTERVAL_MS);
        }
      }
    };

    setPage(null);
    setError(null);
    setLoading(true);
    void poll();
    return () => {
      active = false;
      window.clearTimeout(timer);
      controller?.abort();
    };
  }, [queryString, refreshKey]);

  return {
    page,
    error,
    loading,
    refreshing,
    refresh: () => setRefreshKey((current) => current + 1),
  };
}
