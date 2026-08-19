import React from 'react'

export default function HealthStatus({health}:{health:any}){
  if(!health) return <div className="health">API: <span className="bad">unreachable</span></div>
  return (
    <div className="health">
      API: <span className="ok">✓</span>
      DB: <span className={health.db? 'ok':'bad'}>{health.db? '✓':'✗'}</span>
      MQTT: <span className={health.mqtt? 'ok':'bad'}>{health.mqtt? '✓':'✗'}</span>
    </div>
  )
}
