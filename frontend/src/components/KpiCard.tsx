type KpiCardProps = {
  label: string;
  value: string;
  hint?: string;
  accent?: 'blue' | 'green' | 'amber' | 'red' | 'slate';
};

export function KpiCard({ label, value, hint, accent = 'blue' }: KpiCardProps) {
  return (
    <div className={`kpi-card accent-${accent}`}>
      <span className="kpi-label">{label}</span>
      <strong className="kpi-value">{value}</strong>
      {hint ? <small className="kpi-hint">{hint}</small> : null}
    </div>
  );
}
