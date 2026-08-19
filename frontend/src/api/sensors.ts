import { request } from './client';
import type { SensorReading, SensorSummary } from '../types/api';

export function getSensors() {
  return request<SensorSummary[]>('/sensors');
}

export function getSensorReadings(sensorId: string, limit = 100) {
  return request<SensorReading[]>(`/sensors/${sensorId}/readings?limit=${limit}`);
}
