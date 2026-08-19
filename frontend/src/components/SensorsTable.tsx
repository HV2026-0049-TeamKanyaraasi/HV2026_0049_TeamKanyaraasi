import React from 'react'

export default function SensorsTable({sensors}:{sensors:any[]}){
  if(sensors===null) return <div>Loading...</div>
  if(sensors.length===0) return <div>No sensors found</div>
  return (
    <table className="sensors-table">
      <thead>
        <tr><th>Sensor</th><th>Building</th><th>Zone</th><th>Flow</th><th>Tank</th><th>Pressure</th><th>Last Update</th><th>Online</th></tr>
      </thead>
      <tbody>
        {sensors.map(s=> (
          <tr key={s.sensor_id}>
            <td>{s.sensor_id}</td>
            <td>{s.building_id}</td>
            <td>{s.zone_id}</td>
            <td>{s.last_reading?.flow_rate ?? '-'}</td>
            <td>{s.last_reading?.tank_level ?? '-'}</td>
            <td>{s.last_reading?.pressure_bar ?? '-'}</td>
            <td>{s.last_reading?.timestamp ? new Date(s.last_reading.timestamp).toLocaleString() : '-'}</td>
            <td>{s.online ? '✓' : '✗'}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
