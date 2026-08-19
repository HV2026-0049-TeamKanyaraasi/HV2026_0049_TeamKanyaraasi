import { useEffect, useMemo, useState } from 'react';
import { getHealth } from '../api/health';
import { getLeaks } from '../api/leaks';
import { getSensors } from '../api/sensors';
import { FlowChart } from '../components/FlowChart';
import { KpiCard } from '../components/KpiCard';
import { LeakDetail } from '../components/LeakDetail';
import { LeakTable } from '../components/LeakTable';
import { SensorCard } from '../components/SensorCard';
import { SystemHealth } from '../components/SystemHealth';
import ReportLeak from '../components/ReportLeak';
import type { HealthStatus, LeakIncident } from '../types/api';

const formatValue = (value: number | null | undefined, suffix = '') => {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return 'N/A';
  }
  return `${value.toFixed(value >= 10 ? 1 : 2)}${suffix}`;
};

export default function Dashboard() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [sensors, setSensors] = useState<any[]>([]);
  const [allLeaks, setAllLeaks] = useState<LeakIncident[]>([]);
  const [selectedSensorId, setSelectedSensorId] = useState<string | null>(null);
  const [selectedLeakId, setSelectedLeakId] = useState<number | null>(null);

  const refresh = async () => {
    try {
      const nextHealth = await getHealth();
      setHealth(nextHealth);
    } catch (error) {
      console.error('Health fetch failed', error);
      setHealth(null);
    }

    try {
      const nextSensors = await getSensors();
      setSensors(nextSensors);
      if (!selectedSensorId && nextSensors.length > 0) {
        setSelectedSensorId(nextSensors[0].sensor_id);
      }
    } catch (error) {
      console.error('Sensors fetch failed', error);
      setSensors([]);
    }

    try {
      const nextLeaks = await getLeaks();
      setAllLeaks(nextLeaks);
      const activeLeaks = nextLeaks.filter((leak) => leak.status === 'active');
      if (!selectedLeakId && activeLeaks.length > 0) {
        setSelectedLeakId(activeLeaks[0].id);
      }
    } catch (error) {
      console.error('Leaks fetch failed', error);
      setAllLeaks([]);
    }
  };

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => {
      void refresh();
    }, 5000);

    return () => window.clearInterval(timer);
  }, []);

  const activeLeaks = useMemo(
    () => allLeaks.filter((leak) => leak.status === 'active' || !leak.status),
    [allLeaks],
  );

  const selectedSensor = useMemo(
    () => sensors.find((sensor) => sensor.sensor_id === selectedSensorId) ?? sensors[0] ?? null,
    [selectedSensorId, sensors],
  );

  const selectedLeak = useMemo(
    () => activeLeaks.find((leak) => leak.id === selectedLeakId) ?? activeLeaks[0] ?? null,
    [activeLeaks, selectedLeakId],
  );

  const currentFlow = selectedSensor?.last_reading?.flow_rate ?? null;
  const tankCapacity = Number(selectedSensor?.tank_capacity_liters ?? selectedSensor?.last_reading?.tank_capacity_liters ?? 10000);
  const tankLevelPercent = Number(selectedSensor?.tank_level_percent ?? selectedSensor?.last_reading?.tank_level ?? 0);
  const availableWater = Number(selectedSensor?.available_water_liters ?? selectedSensor?.last_reading?.available_water_liters ?? 0);
  const estimatedLoss = activeLeaks.reduce(
    (total, leak) => total + Number(leak.estimated_loss_liters ?? 0),
    0,
  );
  const tankProgress = Math.min(100, Math.max(0, tankLevelPercent));
  const aiStatus = activeLeaks.some((leak) => leak.ai_detected) ? 'ANOMALY DETECTED' : 'STABLE';
  const storageState = tankProgress >= 70 ? 'GOOD' : tankProgress >= 35 ? 'WARNING' : 'CRITICAL';

  return (
    <div className="dashboard-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Operations dashboard</p>
          <h1>SmartWater Guardian</h1>
        </div>
        <SystemHealth health={health} />
      </header>

      <section className="kpi-grid">
        <KpiCard label="Water Available" value={formatValue(availableWater, ' L')} accent="blue" hint={`Capacity ${formatValue(tankCapacity, ' L')}`} />
        <KpiCard label="Active Leaks" value={String(activeLeaks.length)} accent="red" hint="Live incidents" />
        <KpiCard label="Water Lost" value={formatValue(estimatedLoss, ' L')} accent="amber" hint="Combined loss" />
        <KpiCard label="AI Status" value={aiStatus} accent="green" hint="Rules + AI" />
        <KpiCard label="Current Flow" value={formatValue(currentFlow, ' L/min')} accent="slate" hint={selectedSensor ? `${selectedSensor.sensor_id}` : 'No data'} />
      </section>

      <main className="dashboard-grid">
        <section className="panel panel-wide">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Main storage</p>
              <h2>Water system</h2>
            </div>
            <span className={`storage-state ${storageState.toLowerCase()}`}>{storageState}</span>
          </div>
          <div className="storage-hero">
            <div>
              <div className="storage-value">{formatValue(availableWater, ' L')}</div>
              <div className="storage-caption">Available water</div>
            </div>
            <div className="storage-meter-wrap">
              <div className="storage-meter">
                <span style={{ width: `${tankProgress}%` }} className={`level-${storageState.toLowerCase()}`} />
              </div>
              <div className="storage-foot">
                <span>Capacity {formatValue(tankCapacity, ' L')}</span>
                <span>{formatValue(tankLevelPercent, '%')} level</span>
              </div>
            </div>
          </div>
        </section>

        <section className="panel panel-wide">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Live sensor view</p>
              <h2>Flow analysis</h2>
            </div>
            {selectedSensor ? <span className="pill">{selectedSensor.sensor_id}</span> : null}
          </div>
          <div className="chart-summary">
            <span>Current: {formatValue(currentFlow, ' L/min')}</span>
            <span>Latest reading: {selectedSensor?.last_reading?.timestamp ? new Date(selectedSensor.last_reading.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : 'No data'}</span>
          </div>
          <FlowChart sensorId={selectedSensor?.sensor_id ?? null} />
        </section>

        <section className="panel">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Field devices</p>
              <h2>Sensor status</h2>
            </div>
          </div>
          <div className="sensor-list compact">
            {sensors.length === 0 ? (
              <div className="empty-state">No sensors available.</div>
            ) : (
              sensors.map((sensor) => (
                <SensorCard
                  key={sensor.sensor_id}
                  sensor={sensor}
                  selected={sensor.sensor_id === selectedSensor?.sensor_id}
                  onSelect={setSelectedSensorId}
                />
              ))
            )}
          </div>
        </section>

        <section className="panel">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Live impact</p>
              <h2>Water impact</h2>
            </div>
          </div>
          <div className="impact-list">
            <div className="impact-row"><span>Water Lost</span><strong>{formatValue(estimatedLoss, ' L')}</strong></div>
            <div className="impact-row"><span>Current Flow</span><strong>{formatValue(currentFlow, ' L/min')}</strong></div>
            <div className="impact-row"><span>Active Leaks</span><strong>{String(activeLeaks.length)}</strong></div>
            <div className="impact-row"><span>AI Status</span><strong>{aiStatus}</strong></div>
          </div>
        </section>

        <section className="panel panel-wide">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Incident detection</p>
              <h2>Active leaks</h2>
            </div>
            <span className="pill">{activeLeaks.length} active</span>
          </div>

          <div className="leak-layout">
            <LeakTable leaks={activeLeaks} selectedId={selectedLeak?.id ?? null} onSelect={setSelectedLeakId} />
            <LeakDetail leak={selectedLeak} onResolved={refresh} />
            <ReportLeak onCreated={(id) => setSelectedLeakId(id)} />
          </div>
        </section>
      </main>
    </div>
  );
}
