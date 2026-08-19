import { useEffect, useMemo, useState } from 'react';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { getSensorReadings } from '../api/sensors';
import type { SensorReading } from '../types/api';

type FlowChartProps = { sensorId: string | null };

export function FlowChart({ sensorId }: FlowChartProps) {
  const [readings, setReadings] = useState<SensorReading[]>([]);

  useEffect(() => {
    if (!sensorId) {
      setReadings([]);
      return;
    }

    let active = true;

    async function load() {
      try {
        const rows = await getSensorReadings(sensorId, 60);
        if (active) {
          setReadings(rows);
        }
      } catch {
        if (active) {
          setReadings([]);
        }
      }
    }

    load();
    const interval = window.setInterval(load, 5000);

    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, [sensorId]);

  const chartData = useMemo(
    () =>
      [...readings]
        .reverse()
        .map((row) => ({
          time: row.timestamp ? new Date(row.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '—',
          flow: row.flow_rate ?? 0,
        })),
    [readings],
  );

  if (!sensorId) {
    return <div className="empty-state">Select a sensor to view flow trends.</div>;
  }

  return (
    <div className="chart-panel">
      <ResponsiveContainer width="100%" height={280}>
        <LineChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b33" />
          <XAxis dataKey="time" tick={{ fontSize: 11 }} />
          <YAxis tick={{ fontSize: 11 }} />
          <Tooltip />
          <Line type="monotone" dataKey="flow" stroke="#2f6fed" strokeWidth={2.5} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
