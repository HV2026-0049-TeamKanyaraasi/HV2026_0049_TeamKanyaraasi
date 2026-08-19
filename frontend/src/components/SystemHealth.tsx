import type { HealthStatus } from '../types/api';

type SystemHealthProps = {
  health: HealthStatus | null;
};

export function SystemHealth({ health }: SystemHealthProps) {
  const apiStatus = health ? 'Online' : 'Offline';
  const dbStatus = health?.db ? 'OK' : 'Down';
  const mqttStatus = health?.mqtt ? 'OK' : 'Down';

  return (
    <div className="status-row" aria-live="polite">
      <span className="status-pill">
        <span className="status-label">API</span>
        <span className={health ? 'status-good' : 'status-bad'}>{health ? '✓' : '✗'}</span>
        <span>{apiStatus}</span>
      </span>
      <span className="status-pill">
        <span className="status-label">DB</span>
        <span className={health?.db ? 'status-good' : 'status-bad'}>{health?.db ? '✓' : '✗'}</span>
        <span>{dbStatus}</span>
      </span>
      <span className="status-pill">
        <span className="status-label">MQTT</span>
        <span className={health?.mqtt ? 'status-good' : 'status-bad'}>{health?.mqtt ? '✓' : '✗'}</span>
        <span>{mqttStatus}</span>
      </span>
    </div>
  );
}
