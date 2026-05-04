import axios from 'axios';

// ── Axios Instance ──────────────────────────────────────────────────────────
// In local dev: VITE_API_URL defaults to http://localhost:8000
// In Docker:    nginx proxies /api/* to the backend, so baseURL = '/api'
const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000',
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// ── Request Interceptor ─────────────────────────────────────────────────────
api.interceptors.request.use(
  (config) => {
    console.log(`→ ${config.method.toUpperCase()} ${config.url}`);
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// ── Response Interceptor ────────────────────────────────────────────────────
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response) {
      console.error(
        `✗ ${error.response.status} ${error.config?.url} ${error.response.data?.detail || error.message}`
      );
    } else if (error.request) {
      console.error('✗ Network Error — Cannot connect to IMS backend');
      throw new Error('Cannot connect to IMS backend');
    }
    return Promise.reject(error);
  }
);

// ── API Functions ───────────────────────────────────────────────────────────

export async function fetchIncidents() {
  const response = await api.get('/incidents');
  return response.data;
}

export async function fetchIncidentDetail(id) {
  const response = await api.get(`/incidents/${id}`);
  return response.data;
}

export async function updateIncidentStatus(id, status) {
  const response = await api.put(`/incidents/${id}/status`, { status });
  return response.data;
}

export async function submitRCA(id, rcaData) {
  const response = await api.post(`/incidents/${id}/rca`, rcaData);
  return response.data;
}

export async function fetchHealth() {
  const response = await api.get('/health');
  return response.data;
}

export default api;
