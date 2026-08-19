import { API_BASE_URL, request } from './client';
import type { LeakIncident } from '../types/api';

export function getLeaks() {
  return request<LeakIncident[]>('/leaks');
}

export function getActiveLeaks() {
  return request<LeakIncident[]>('/leaks/active');
}

export function getLeak(id: number) {
  return request<LeakIncident>(`/leaks/${id}`);
}

export function resolveLeak(id: number) {
  return request<LeakIncident>(`/leaks/${id}/resolve`, { method: 'PATCH' });
}

export function reportLeak(formData: FormData) {
  return fetch(`${API_BASE_URL}/leaks/report`, { method: 'POST', body: formData }).then((r) => {
    if (!r.ok) {
      return r.text().then((text) => {
        throw new Error(`${r.status} ${r.statusText}${text ? `: ${text}` : ''}`);
      });
    }
    return r.json();
  });
}
