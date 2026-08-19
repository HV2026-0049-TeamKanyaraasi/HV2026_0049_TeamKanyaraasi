import React from 'react'

export default function LeakList({leaks}:{leaks:any[]}){
  if(!leaks) return <div>Loading...</div>
  if(leaks.length===0) return <div>No active leaks</div>
  return (
    <div className="leak-list">
      {leaks.map(l=> (
        <div key={l.id} className={`leak-item severity-${l.severity}`}>
          <div><strong>{l.detection_type}</strong> #{l.id}</div>
          <div>Detected: {new Date(l.detected_at).toLocaleString()}</div>
          <div>Priority: {l.priority_score}</div>
        </div>
      ))}
    </div>
  )
}
