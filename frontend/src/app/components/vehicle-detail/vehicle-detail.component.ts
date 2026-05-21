import { Component, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { ChartData, ChartOptions } from 'chart.js';
import { ApiService } from '../../services/api.service';
import { Vehicle, Trip, AIAnalysisResponse } from '../../models/models';

@Component({
  selector: 'app-vehicle-detail',
  templateUrl: './vehicle-detail.component.html',
  styleUrls: ['./vehicle-detail.component.scss']
})
export class VehicleDetailComponent implements OnInit {
  vehicle: Vehicle | null = null;
  trips: Trip[] = [];
  latestTrip: Trip | null = null;

  // CSV upload state
  csvUploading = false;
  csvError: string | null = null;
  csvSuccess: string | null = null;

  // AI analysis state
  aiLoading = false;
  aiError: string | null = null;
  aiResult: AIAnalysisResponse | null = null;
  showAiPanel = false;

  tripColumns = ['date', 'duration', 'distance', 'avg_speed', 'mpg', 'score', 'stress', 'actions'];

  patternChartData: ChartData<'doughnut'> = {
    labels: ['City', 'Highway', 'Aggressive', 'Mixed'],
    datasets: [{ data: [], backgroundColor: ['#42A5F5', '#66BB6A', '#EF5350', '#FFA726'] }]
  };

  doughnutOptions: ChartOptions<'doughnut'> = {
    responsive: true,
    plugins: { legend: { position: 'right' } }
  };

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private api: ApiService
  ) {}

  ngOnInit(): void {
    const id = Number(this.route.snapshot.paramMap.get('id'));
    this.api.getVehicle(id).subscribe(v => this.vehicle = v);
    this.loadTrips(id);
  }

  private loadTrips(vehicleId: number): void {
    this.api.getVehicleTrips(vehicleId).subscribe(trips => {
      this.trips = trips;
      if (trips.length > 0) {
        this.latestTrip = trips[0];
        this.buildPatternChart(trips);
      }
    });
  }

  // ── CSV Upload ───────────────────────────────────────────

  onCsvSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    if (!input.files?.length || !this.vehicle) return;
    const file = input.files[0];
    // reset input so the same file can be re-uploaded if needed
    input.value = '';
    this.uploadCsv(file);
  }

  private uploadCsv(file: File): void {
    if (!this.vehicle) return;
    this.csvUploading = true;
    this.csvError = null;
    this.csvSuccess = null;

    this.api.uploadCSV(this.vehicle.id, file).subscribe({
      next: (trip) => {
        this.csvUploading = false;
        this.csvSuccess = `Trip imported successfully — Score: ${trip.driver_score?.toFixed(0) ?? 'N/A'}/100 (${trip.driver_grade ?? '?'})`;
        this.loadTrips(this.vehicle!.id);
      },
      error: (err) => {
        this.csvUploading = false;
        this.csvError = err?.error?.detail ?? 'Failed to upload CSV. Please check the file format.';
      }
    });
  }

  // ── AI Analysis ──────────────────────────────────────────

  toggleAiPanel(): void {
    this.showAiPanel = !this.showAiPanel;
    if (!this.showAiPanel) {
      this.aiResult = null;
      this.aiError = null;
    }
  }

  runAiAnalysis(): void {
    if (!this.vehicle) return;
    this.aiLoading = true;
    this.aiError = null;
    this.aiResult = null;

    this.api.getAIAnalysis(this.vehicle.id).subscribe({
      next: (result) => {
        this.aiLoading = false;
        this.aiResult = result;
      },
      error: (err) => {
        this.aiLoading = false;
        this.aiError = err?.error?.detail ?? 'AI analysis failed. Check the server GITHUB_TOKEN and try again.';
      }
    });
  }

  riskClass(level: string | null): string {
    const map: Record<string, string> = {
      LOW: 'risk-low', MEDIUM: 'risk-medium', HIGH: 'risk-high', CRITICAL: 'risk-critical'
    };
    return level ? (map[level] ?? 'risk-unknown') : 'risk-unknown';
  }

  urgencyClass(level: string | null | undefined): string {
    const map: Record<string, string> = {
      LOW: 'chip-low', MEDIUM: 'chip-medium', HIGH: 'chip-high', CRITICAL: 'chip-critical'
    };
    return level ? (map[level] ?? 'chip-medium') : 'chip-medium';
  }

  confidenceClass(level: string | null | undefined): string {
    const map: Record<string, string> = {
      LOW: 'chip-low', MEDIUM: 'chip-medium', HIGH: 'chip-high'
    };
    return level ? (map[level] ?? 'chip-medium') : 'chip-medium';
  }

  statusClass(status: string | null | undefined): string {
    const map: Record<string, string> = {
      GOOD: 'status-good', FAIR: 'status-fair', POOR: 'status-poor', CRITICAL: 'status-critical'
    };
    return status ? (map[status] ?? '') : '';
  }

  // ── Helpers ──────────────────────────────────────────────

  private buildPatternChart(trips: Trip[]): void {
    const city  = trips.reduce((s, t) => s + (t.city_pct ?? 0), 0) / trips.length;
    const hwy   = trips.reduce((s, t) => s + (t.highway_pct ?? 0), 0) / trips.length;
    const agg   = trips.reduce((s, t) => s + (t.aggressive_pct ?? 0), 0) / trips.length;
    const mixed = trips.reduce((s, t) => s + (t.mixed_pct ?? 0), 0) / trips.length;
    this.patternChartData = {
      ...this.patternChartData,
      datasets: [{ ...this.patternChartData.datasets[0], data: [city, hwy, agg, mixed] }]
    };
  }

  formatDuration(sec: number | null): string {
    if (!sec) return '-';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return m > 0 ? `${m}m ${s}s` : `${s}s`;
  }

  gradeClass(grade: string | null): string {
    const map: Record<string, string> = { A: 'grade-a', B: 'grade-b', C: 'grade-c', D: 'grade-d', F: 'grade-f' };
    return grade ? (map[grade] ?? '') : '';
  }

  deleteVehicle(): void {
    if (!this.vehicle) return;
    if (confirm(`Remove vehicle ${this.vehicle.plate}? All trip data will be deleted.`)) {
      this.api.deleteVehicle(this.vehicle.id).subscribe(() => this.router.navigate(['/vehicles']));
    }
  }
}
