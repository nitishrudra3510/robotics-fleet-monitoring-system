import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchDashboardSnapshot } from '../services/api.js';

const POLL_INTERVAL_MS = 4000;

export default function useDashboardData() {
  const [data, setData] = useState({});
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);
  const inFlight = useRef(null);

  const refresh = useCallback((force = false) => {
    if (inFlight.current && !force) {
      return inFlight.current.promise;
    }
    if (inFlight.current) {
      inFlight.current.controller.abort();
      inFlight.current = null;
    }

    const controller = new AbortController();
    const promise = (async () => {
      setRefreshing(true);
      const result = await fetchDashboardSnapshot(controller.signal);
      if (controller.signal.aborted) {
        return;
      }
      setData((current) => ({ ...current, ...result.data }));
      setErrors(result.errors);
      setLastUpdated(new Date());
      setLoading(false);
    })()
      .catch((error) => {
        if (!controller.signal.aborted) {
          setErrors({ dashboard: error.message || 'Dashboard refresh failed.' });
          setLoading(false);
        }
      })
      .finally(() => {
        if (inFlight.current?.controller === controller) {
          inFlight.current = null;
          if (!controller.signal.aborted) {
            setRefreshing(false);
          }
        }
      });

    inFlight.current = { controller, promise };
    return promise;
  }, []);

  const updateData = useCallback((updates) => {
    setData((current) => ({ ...current, ...updates }));
  }, []);

  useEffect(() => {
    let active = true;
    let timer;

    const poll = async () => {
      await refresh();
      if (active) {
        timer = window.setTimeout(poll, POLL_INTERVAL_MS);
      }
    };

    void poll();
    return () => {
      active = false;
      window.clearTimeout(timer);
      if (inFlight.current) {
        inFlight.current.controller.abort();
        inFlight.current = null;
      }
    };
  }, [refresh]);

  return {
    data,
    errors,
    loading,
    refreshing,
    lastUpdated,
    refresh,
    updateData,
  };
}
