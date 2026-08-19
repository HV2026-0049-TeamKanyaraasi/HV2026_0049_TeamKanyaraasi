const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

async function fetchJson<T>(path: string, opts: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(opts.headers || {}),
    },
    ...opts,
  });

  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(`${res.status} ${res.statusText}${text ? `: ${text}` : ''}`);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return (await res.json()) as T;
}

export async function getHealth() {
  return fetchJson<{ status: string; db: boolean; mqtt: boolean }>('/health');
}

export async function getLeaks() {
  return fetchJson<any[]>('/leaks');
}

export async function getActiveLeaks() {
  return fetchJson<any[]>('/leaks/active');
}

export async function getLeak(id: number) {
  return fetchJson<any>(`/leaks/${id}`);
}

export async function resolveLeak(id: number) {
  return fetchJson<any>(`/leaks/${id}/resolve`, { method: 'PATCH' });
}

export async function getSensors() {
  return fetchJson<any[]>('/sensors');
}

export async function getSensorReadings(sensor_id: string, limit = 100) {
  return fetchJson<any[]>(`/sensors/${sensor_id}/readings?limit=${limit}`);
}
