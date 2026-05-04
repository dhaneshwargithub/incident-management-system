import { useState, useEffect, useCallback } from 'react';
import { fetchIncidentDetail } from '../api/client';

export function useIncidentDetail(id) {
  const [workItem, setWorkItem] = useState(null);
  const [signals, setSignals] = useState([]);
  const [rca, setRca] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchData = useCallback(async () => {
    if (!id) return;
    try {
      setLoading(true);
      const data = await fetchIncidentDetail(id);
      setWorkItem(data.work_item || null);
      setSignals(data.signals || []);
      setRca(data.rca || null);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to fetch incident detail');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  return { workItem, signals, rca, loading, error, refetch: fetchData };
}
