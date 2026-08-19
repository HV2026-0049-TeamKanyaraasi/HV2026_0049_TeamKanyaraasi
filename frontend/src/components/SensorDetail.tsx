import React, {useEffect, useState} from 'react'
import { getSensorReadings } from '../services/api'
import FlowChart from './FlowChart'

export default function SensorDetail({sensor_id}:{sensor_id:string}){
  const [readings,setReadings]=useState<any[] | null>(null)
  useEffect(()=>{
    let mounted=true
    async function load(){
      try{
        const r = await getSensorReadings(sensor_id,50)
        if(!mounted) return
        setReadings(r)
      }catch(err){
        setReadings([])
      }
    }
    load()
    const id = setInterval(load,5000)
    return ()=>{mounted=false;clearInterval(id)}
  },[sensor_id])

  if(readings===null) return <div>Loading readings...</div>
  return (
    <div>
      <h3>Sensor {sensor_id}</h3>
      <FlowChart sensor_id={sensor_id} />
      <table style={{width:'100%',marginTop:8}}>
        <thead><tr><th>Time</th><th>Flow</th><th>Tank</th><th>Pressure</th><th>Temp</th></tr></thead>
        <tbody>
          {readings.map((r:any, idx:number)=> (
            <tr key={idx}><td>{new Date(r.timestamp).toLocaleString()}</td><td>{r.flow_rate}</td><td>{r.tank_level}</td><td>{r.pressure_bar}</td><td>{r.temperature_c}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
