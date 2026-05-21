import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Vehicle, VehicleCreate, Trip, OBDBatchPayload, FleetSummary, AIAnalysisResponse } from '../models/models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly base = 'http://localhost:8000/api/v1';

  constructor(private http: HttpClient) {}

  // ── Vehicles ──────────────────────────────────────────────
  getVehicles(): Observable<Vehicle[]> {
    return this.http.get<Vehicle[]>(`${this.base}/vehicles/`);
  }

  getVehicle(id: number): Observable<Vehicle> {
    return this.http.get<Vehicle>(`${this.base}/vehicles/${id}`);
  }

  createVehicle(data: VehicleCreate): Observable<Vehicle> {
    return this.http.post<Vehicle>(`${this.base}/vehicles/`, data);
  }

  deleteVehicle(id: number): Observable<void> {
    return this.http.delete<void>(`${this.base}/vehicles/${id}`);
  }

  getVehicleTrips(vehicleId: number): Observable<Trip[]> {
    return this.http.get<Trip[]>(`${this.base}/vehicles/${vehicleId}/trips`);
  }

  // ── OBD / Trips ───────────────────────────────────────────
  ingestOBD(vehicleId: number, payload: OBDBatchPayload): Observable<Trip> {
    return this.http.post<Trip>(`${this.base}/obd/vehicles/${vehicleId}/ingest`, payload);
  }

  uploadCSV(vehicleId: number, file: File): Observable<Trip> {
    const form = new FormData();
    form.append('file', file, file.name);
    return this.http.post<Trip>(`${this.base}/obd/vehicles/${vehicleId}/upload-csv`, form);
  }

  getTrip(tripId: number): Observable<Trip> {
    return this.http.get<Trip>(`${this.base}/obd/trips/${tripId}`);
  }

  // ── Dashboard ─────────────────────────────────────────────
  getFleetSummary(): Observable<FleetSummary> {
    return this.http.get<FleetSummary>(`${this.base}/dashboard/fleet`);
  }

  // ── AI Analysis ───────────────────────────────────────────
  getAIAnalysis(vehicleId: number): Observable<AIAnalysisResponse> {
    return this.http.post<AIAnalysisResponse>(
      `${this.base}/ai/vehicles/${vehicleId}/analyze`,
      {}
    );
  }
}
