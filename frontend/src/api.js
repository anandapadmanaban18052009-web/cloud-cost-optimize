const API_BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  getOverview: () => request('/overview'),
  getServers: () => request('/servers'),
  getPredictions: (serverId = 'fleet', hours = 72) =>
    request(`/predictions?server_id=${encodeURIComponent(serverId)}&hours=${hours}`),
  getCostsForecast: () => request('/costs/forecast'),
  getRecommendations: () => request('/recommendations'),
  decideRecommendation: (recId, body) =>
    request(`/recommendations/${encodeURIComponent(recId)}/decision`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  resetSimulation: () => request('/simulation/reset', { method: 'POST' }),
  getAlerts: () => request('/alerts'),
  runWhatIf: (body) =>
    request('/simulator/what-if', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  askAssistant: (question) =>
    request('/assistant/chat', {
      method: 'POST',
      body: JSON.stringify({ question }),
    }),
  getIntegrations: () => request('/integrations'),
};
