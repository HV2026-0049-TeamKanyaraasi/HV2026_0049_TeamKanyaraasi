import type { SensorSummary } from '../types/api';

type SensorCardProps = {
  sensor: SensorSummary;
  selected: boolean;
  onSelect: (sensorId: string) => void;
};

export function SensorCard({ sensor, selected, onSelect }: SensorCardProps) {
  const latest = sensor.last_reading;

  return (
    <button
      type="button"
      className={`sensor-card ${selected ? 'selected' : ''}`}
      onClick={() => onSelect(sensor.sensor_id)}
    >
      <div className="sensor-card-header">
        <strong>{sensor.sensor_id}</strong>
        <span className={`online-dot ${sensor.online ? 'online' : 'offline'}`} />
      </div>
      <div className="sensor-card-meta">
        <span>Building {sensor.building_id ?? '—'}</span>
        <span>Zone {sensor.zone_id ?? '—'}</span>
      </div>
      <div className="sensor-metrics">
        <span>Flow: {latest?.flow_rate ?? '—'} L/min</span>
        <span>Tank: {latest?.tank_level ?? '—'}%</span>
        <span>Pressure: {latest?.pressure_bar ?? '—'} bar</span>
      </div>
      <small>{latest?.timestamp ? new Date(latest.timestamp).toLocaleString() : 'No recent readings'}</small>
    </button>
  );
}
