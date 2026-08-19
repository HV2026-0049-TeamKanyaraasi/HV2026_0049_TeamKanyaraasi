export type HealthStatus = {
  status: string;
  db: boolean;
  mqtt: boolean;
};

export type SensorReading = {
  timestamp: string | null;
  flow_rate: number | null;
  tank_level: number | null;
  pressure_bar: number | null;
  temperature_c: number | null;
  tank_capacity_liters?: number | null;
  available_water_liters?: number | null;
};

export type SensorSummary = {
  sensor_id: string;
  name: string | null;
  building_id: number | null;
  zone_id: number | null;
  online: boolean;
  tank_capacity_liters?: number | null;
  tank_level_percent?: number | null;
  available_water_liters?: number | null;
  last_reading: SensorReading | null;
};

export type LeakIncident = {
  id: number;
  sensor_id?: number | null;
  building_id?: number | null;
  zone_id?: number | null;
  detection_type?: string;
  detected_at?: string | null;
  severity?: number | null;
  priority_score?: number | null;
  estimated_loss_liters?: number | null;
  status?: string | null;
  resolved_at?: string | null;
  // AI enrichment
  ai_anomaly_score?: number | null;
  ai_detected?: boolean | null;
  ai_model?: string | null;
  ai_reason?: string | null;
  detection_source?: string | null;
  // user report fields
  report_source?: string | null;
  photo_reference?: string | null;
  user_description?: string | null;
  cv_classification?: string | null;
  cv_confidence?: number | null;
  // new API fields compatibility
  priority_score?: number | null;
  estimated_loss_liters?: number | null;
};
