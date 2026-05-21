import { Component, OnInit } from '@angular/core';
import { ChartData, ChartOptions } from 'chart.js';
import { ApiService } from '../../services/api.service';
import { FleetSummary, Vehicle, Trip } from '../../models/models';

@Component({
  selector: 'app-dashboard',
  templateUrl: './dashboard.component.html',
  styleUrls: ['./dashboard.component.scss']
})
export class DashboardComponent implements OnInit {
  fleet: FleetSummary | null = null;
  vehicles: Vehicle[] = [];
  displayedColumns = ['plate', 'vehicle', 'owner', 'policy', 'actions'];

  scoreChartData: ChartData<'bar'> = {
    labels: ['A (≥90)', 'B (78-89)', 'C (65-77)', 'D (50-64)', 'F (<50)'],
    datasets: [{
      label: 'Trips by Driver Grade',
      data: [],
      backgroundColor: ['#4CAF50', '#8BC34A', '#FFC107', '#FF9800', '#F44336']
    }]
  };

  barChartOptions: ChartOptions<'bar'> = {
    responsive: true,
    plugins: { legend: { display: false } },
    scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } }
  };

  constructor(private api: ApiService) {}

  ngOnInit(): void {
    this.api.getFleetSummary().subscribe(f => this.fleet = f);
    this.api.getVehicles().subscribe(vs => {
      this.vehicles = vs;
      this.loadScoreDistribution(vs);
    });
  }

  private loadScoreDistribution(vehicles: Vehicle[]): void {
    const counts = [0, 0, 0, 0, 0];
    let pending = vehicles.length;
    if (pending === 0) return;

    vehicles.forEach(v => {
      this.api.getVehicleTrips(v.id).subscribe(trips => {
        trips.forEach(t => {
          const s = t.driver_score ?? 0;
          if (s >= 90)      counts[0]++;
          else if (s >= 78) counts[1]++;
          else if (s >= 65) counts[2]++;
          else if (s >= 50) counts[3]++;
          else              counts[4]++;
        });
        pending--;
        if (pending === 0) {
          this.scoreChartData = { ...this.scoreChartData, datasets: [{ ...this.scoreChartData.datasets[0], data: [...counts] }] };
        }
      });
    });
  }

  scoreClass(score: number | null): string {
    if (score === null) return '';
    if (score >= 78) return 'score-good';
    if (score >= 50) return 'score-avg';
    return 'score-bad';
  }
}
