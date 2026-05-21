export interface Vehicle {
  id: number;
  plate: string;
  make: string;
  model: string;
  year: number;
  owner_name: string;
  policy_number: string;
  created_at: string;
}

export interface VehicleCreate {
  plate: string;
  make: string;
  model: string;
  year: number;
  owner_name: string;
  policy_number: string;
}

export interface Trip {
  id: number;
  vehicle_id: number;
  started_at: string;
  ended_at: string | null;
  duration_sec: number | null;
  distance_mi: number | null;
  avg_speed_mph: number | null;
  max_speed_mph: number | null;
  avg_rpm: number | null;
  max_rpm: number | null;
  max_temp_f: number | null;
  fuel_used_gal: number | null;
  avg_mpg: number | null;
  overall_mpg: number | null;
  driver_score: number | null;
  driver_grade: string | null;
  hard_brakes: number | null;
  hard_accels: number | null;
  high_rpm_events: number | null;
  speeding_events: number | null;
  city_pct: number | null;
  highway_pct: number | null;
  aggressive_pct: number | null;
  mixed_pct: number | null;
  trip_stress_score: number | null;
}

export interface OBDReading {
  time_sec: number;
  engine_rpm?: number;
  vehicle_speed_mph?: number;
  coolant_temp_f?: number;
  engine_load_pct?: number;
  throttle_pct?: number;
  intake_pressure_inhg?: number;
  fuel_rate_galhr?: number;
  maf_lb_min?: number;
  o2_voltage?: number;
  short_fuel_trim_pct?: number;
  long_fuel_trim_pct?: number;
  module_voltage?: number;
  intake_air_temp_f?: number;
  accel_g?: number;
  baro_pressure_inhg?: number;
}

export interface OBDBatchPayload {
  readings: OBDReading[];
}

export interface FleetSummary {
  total_vehicles: number;
  total_trips: number;
  avg_driver_score: number | null;
  total_distance_mi: number;
  alerts: string[];
}

export interface AIReportIssue {
  title: string;
  severity: string;
  details: string;
  evidence: string;
}

export interface AIRecommendedAction {
  action: string;
  priority: string;
  owner: string;
  timeline: string;
}

export interface AIAnalysisResponse {
  risk_level: string;
  risk_score: number | null;
  summary: string;
  urgency_level: string;
  confidence_level: string;
  confidence_reason: string;
  top_issues: AIReportIssue[];
  likely_causes: string[];
  recommended_next_actions: AIRecommendedAction[];
  raw_response: string;
}
