import type { LeakIncident } from '../types/api';

type LeakTableProps = {
  leaks: LeakIncident[];
  selectedId: number | null;
  onSelect: (id: number) => void;
};

const severityClass: Record<number, string> = {
  1: 'severity-1',
  2: 'severity-2',
  3: 'severity-3',
  4: 'severity-4',
  5: 'severity-5',
};

export function LeakTable({ leaks, selectedId, onSelect }: LeakTableProps) {
  if (!leaks.length) {
    return <div className="empty-state">No active leak incidents.</div>;
  }

  return (
    <div className="leak-table">
      {leaks.map((leak) => {
        const severity = leak.severity ?? 1;
        const active = selectedId === leak.id;

        return (
          <button
            key={leak.id}
            type="button"
            className={`leak-row ${severityClass[severity] ?? 'severity-1'} ${active ? 'selected' : ''}`}
            onClick={() => onSelect(leak.id)}
          >
            <div className="leak-row-header">
              <span>#{leak.id}</span>
              <span className="pill">{leak.detection_type || 'Unknown'}</span>
            </div>
            <div className="leak-row-meta">
              <span>Severity {severity}</span>
              <span>{(leak.priority_score ?? 0).toFixed(1)}</span>
            </div>
            <div className="leak-row-meta secondary">
              <span>{leak.detected_at ? new Date(leak.detected_at).toLocaleString() : '—'}</span>
              <span>{leak.estimated_loss_liters ?? 0} L</span>
            </div>
          </button>
        );
      })}
    </div>
  );
}
