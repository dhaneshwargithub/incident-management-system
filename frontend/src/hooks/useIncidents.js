import { useState, useEffect, useCallback, useRef } from 'react';
import { fetchIncidents } from '../api/client';

export function useIncidents() {
  const [incidents, setIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const isFirstFetch = useRef(true);

  const fetchData = useCallback(async () => {
    try {
      if (isFirstFetch.current) {
        setLoading(true);
      }
      const data = await fetchIncidents();
      setIncidents(Array.isArray(data) ? data : []);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to fetch incidents');
    } finally {
      if (isFirstFetch.current) {
        setLoading(false);
        isFirstFetch.current = false;
      }
    }
  }, []);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 10000);
    return () => clearInterval(interval);
  }, [fetchData]);

  return { incidents, loading, error, refetch: fetchData };
}
