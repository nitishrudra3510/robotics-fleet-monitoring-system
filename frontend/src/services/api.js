const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL;
const defaultBaseUrl = import.meta.env.DEV ? 'http://127.0.0.1:8000' : '';
export const API_BASE_URL = (configuredBaseUrl || defaultBaseUrl).replace(/\/+$/, '');

export class ApiError extends Error {
  constructor(message, status = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

function formatDetail(detail, status) {
  if (typeof detail === 'string') {
    return detail;
  }
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const location = Array.isArray(item.loc) ? `${item.loc.join('.')}: ` : '';
        return `${location}${item.msg || 'Invalid request'}`;
      })
      .join(' ');
  }
  return `Backend request failed with HTTP ${status}.`;
}

async function request(path, { method = 'GET', body, signal } = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      signal,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    if (error.name === 'AbortError') {
      throw error;
    }
    throw new ApiError(
      `Could not reach the backend at ${API_BASE_URL}. Check that it is running and the URL is correct.`,
    );
  }

  const responseText = await response.text();
  let payload = null;
  if (responseText) {
    try {
      payload = JSON.parse(responseText);
    } catch {
      throw new ApiError(`Backend returned invalid JSON for ${path}.`, response.status);
    }
  }
  if (!response.ok) {
    throw new ApiError(
      formatDetail(payload?.detail, response.status),
      response.status,
    );
  }
  return payload;
}

const dashboardRequests = {
  health: (signal) => request('/health', { signal }),
  robots: (signal) => request('/api/robots', { signal }),
  fleetSummary: (signal) => request('/api/fleet/summary', { signal }),
  alerts: (signal) => request('/api/alerts', { signal }),
  equipment: (signal) => request('/api/equipment', { signal }),
  mqttStatus: (signal) => request('/api/mqtt/status', { signal }),
  plcStatus: (signal) => request('/api/plc/status', { signal }),
  conveyor: (signal) => request('/api/plc/conveyor', { signal }),
  plcFaults: (signal) => request('/api/plc/faults', { signal }),
  transfers: (signal) => request('/api/plc/transfers', { signal }),
  incidents: (signal) => request('/api/troubleshooting/incidents', { signal }),
  logSummary: (signal) => request('/api/logs/summary', { signal }),
};

export async function fetchDashboardSnapshot(signal) {
  const entries = Object.entries(dashboardRequests);
  const results = await Promise.allSettled(
    entries.map(([, fetchData]) => fetchData(signal)),
  );
  const data = {};
  const errors = {};

  results.forEach((result, index) => {
    const [key] = entries[index];
    if (result.status === 'fulfilled') {
      data[key] = result.value;
    } else if (result.reason?.name !== 'AbortError') {
      errors[key] = result.reason?.message || 'Unable to load this data.';
    }
  });

  return { data, errors };
}

export const api = {
  setPlcMode: (mode) => request('/api/plc/mode', { method: 'POST', body: { mode } }),
  startConveyor: () => request('/api/plc/conveyor/start', { method: 'POST' }),
  stopConveyor: () => request('/api/plc/conveyor/stop', { method: 'POST' }),
  setEmergencyStop: (active) => request('/api/plc/emergency-stop', {
    method: 'POST',
    body: { active },
  }),
  resetPLC: () => request('/api/plc/reset', { method: 'POST' }),
  activateObstruction: () => request(
    '/api/troubleshooting/scenarios/amr07-obstruction/activate',
    { method: 'POST' },
  ),
  activateLocalization: () => request(
    '/api/troubleshooting/scenarios/amr07-localization/activate',
    { method: 'POST' },
  ),
  activateCommunicationLoss: (robotId, rssiDbm, keepaliveSeconds) => request(
    '/api/troubleshooting/scenarios/communication-loss/activate',
    {
      method: 'POST',
      body: {
        robot_id: robotId,
        rssi_dbm: rssiDbm,
        keepalive_seconds: keepaliveSeconds,
      },
    },
  ),
  activateLowBattery: (robotId, batteryLevel, threshold) => request(
    '/api/troubleshooting/scenarios/low-battery/activate',
    {
      method: 'POST',
      body: { robot_id: robotId, battery_level: batteryLevel, threshold },
    },
  ),
  activatePlcFault: (faultCode) => request(
    '/api/troubleshooting/scenarios/plc-fault/activate',
    { method: 'POST', body: { fault_code: faultCode } },
  ),
  recordInvestigation: (incidentId, outcome) => request(
    `/api/troubleshooting/incidents/${incidentId}/investigation`,
    { method: 'POST', body: { outcome } },
  ),
  recoverIncident: (incidentId) => request(
    `/api/troubleshooting/incidents/${incidentId}/recover`,
    { method: 'POST' },
  ),
};

export async function fetchLogs(queryString, signal) {
  const suffix = queryString ? `?${queryString}` : '';
  return request(`/api/logs${suffix}`, { signal });
}
