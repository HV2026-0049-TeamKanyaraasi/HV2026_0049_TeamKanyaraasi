import type { LeakIncident } from '../types/api';
import { resolveLeak } from '../api/leaks';

type LeakDetailProps = {
  leak: LeakIncident | null;
  onResolved?: () => void;
};

export function LeakDetail({ leak, onResolved }: LeakDetailProps) {
  if (!leak) {
    return <div className="empty-state">Select a leak to inspect details.</div>;
  }

  async function handleResolve() {
    try {
      await resolveLeak(leak.id);
      onResolved?.();
    } catch (error) {
      console.error('Unable to resolve leak', error);
    }
  }

  return (
    <div className="detail-panel">
      <div className="detail-header">
        <div>
          <p className="eyebrow">Incident</p>
          <h3>#{leak.id}</h3>
        </div>
        <button type="button" className="resolve-button" onClick={handleResolve}>
          Resolve
        </button>
      </div>

      <dl className="detail-grid">
        <div><dt>Type</dt><dd>{leak.detection_type ?? 'Unknown'}</dd></div>
        <div><dt>Severity</dt><dd>{leak.severity ?? '—'}</dd></div>
        <div><dt>Priority</dt><dd>{leak.priority_score ?? '—'}</dd></div>
        <div><dt>Estimated loss</dt><dd>{leak.estimated_loss_liters ?? '—'} L</dd></div>
        <div><dt>Detected</dt><dd>{leak.detected_at ? new Date(leak.detected_at).toLocaleString() : '—'}</dd></div>
        <div><dt>Status</dt><dd>{leak.status ?? 'active'}</dd></div>
      </dl>

      <div className="ai-panel">
        <h4>AI Analysis</h4>
          {/* Determine whether AI actually analyzed this incident */}
          { (leak.ai_anomaly_score == null && leak.ai_detected == null) ? (
            // No AI analysis executed or telemetry unavailable
            <div className="empty-state">
              <p>Status: <strong>NOT ANALYZED</strong></p>
              <p>Score: —</p>
              <p>Source: {leak.report_source === 'user' ? 'USER-REPORTED' : (leak.detection_source ?? '—')}</p>
              <p>Reason: {leak.report_source === 'user' ? 'No sensor telemetry available' : '—'}</p>
              <p>Model: —</p>
            </div>
          ) : (
            // AI was executed (ai_detected true/false or a score is present)
            <>
              <dl className="detail-grid">
                <div><dt>Model</dt><dd>{leak.ai_model ?? '—'}</dd></div>
                <div><dt>Score</dt><dd>{leak.ai_anomaly_score ?? '—'}</dd></div>
                <div><dt>Status</dt><dd>{leak.ai_detected ? 'ANOMALY DETECTED' : 'NO ANOMALY'}</dd></div>
                <div><dt>Source</dt><dd>{leak.detection_source ?? '—'}</dd></div>
                <div style={{gridColumn: '1 / -1'}}><dt>Reason</dt><dd>{leak.ai_reason ?? '—'}</dd></div>
              </dl>
              <p className="ai-note">Rules provide immediate deterministic detection. AI identifies unusual usage patterns.</p>
            </>
          )}
      </div>
    </div>
  );
}
