import { Component, OnInit } from '@angular/core';
import { ApiService } from '../../services/api.service';
import { Vehicle } from '../../models/models';

@Component({
  selector: 'app-vehicle-list',
  templateUrl: './vehicle-list.component.html',
  styleUrls: ['./vehicle-list.component.scss']
})
export class VehicleListComponent implements OnInit {
  vehicles: Vehicle[] = [];

  constructor(private api: ApiService) {}

  ngOnInit(): void {
    this.api.getVehicles().subscribe(vs => this.vehicles = vs);
  }
}
