import { Component, OnInit } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { ChartData, ChartOptions } from 'chart.js';
import { ApiService } from '../../services/api.service';
import { Trip } from '../../models/models';

@Component({
  selector: 'app-trip-detail',
  templateUrl: './trip-detail.component.html',
  styleUrls: ['./trip-detail.component.scss']
})
export class TripDetailComponent implements OnInit {
  trip: Trip | null = null;

  patternChartData: ChartData<'doughnut'> = {
    labels: ['City', 'Highway', 'Aggressive', 'Mixed'],
    datasets: [{ data: [], backgroundColor: ['#42A5F5', '#66BB6A', '#EF5350', '#FFA726'] }]
  };

  doughnutOptions: ChartOptions<'doughnut'> = {
    responsive: true,
    plugins: { legend: { position: 'right' } }
  };

  constructor(private route: ActivatedRoute, private api: ApiService) {}

  ngOnInit(): void {
    const id = Number(this.route.snapshot.paramMap.get('id'));
    this.api.getTrip(id).subscribe(t => {
      this.trip = t;
      this.patternChartData = {
        ...this.patternChartData,
        datasets: [{
          ...this.patternChartData.datasets[0],
          data: [t.city_pct ?? 0, t.highway_pct ?? 0, t.aggressive_pct ?? 0, t.mixed_pct ?? 0]
        }]
      };
    });
  }

  formatDuration(sec: number | null): string {
    if (!sec) return '-';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return m > 0 ? `${m}m ${s}s` : `${s}s`;
  }

  scoreClass(score: number | null): string {
    if (score === null) return '';
    if (score >= 78) return 'score-good';
    if (score >= 50) return 'score-avg';
    return 'score-bad';
  }

  gradeClass(grade: string | null): string {
    const map: Record<string, string> = { A: 'grade-a', B: 'grade-b', C: 'grade-c', D: 'grade-d', F: 'grade-f' };
    return grade ? (map[grade] ?? '') : '';
  }
}
