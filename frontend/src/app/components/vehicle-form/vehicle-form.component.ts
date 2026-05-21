import { Component } from '@angular/core';
import { FormBuilder, FormGroup, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'app-vehicle-form',
  templateUrl: './vehicle-form.component.html',
  styleUrls: ['./vehicle-form.component.scss']
})
export class VehicleFormComponent {
  form: FormGroup;

  constructor(private fb: FormBuilder, private api: ApiService, private router: Router) {
    this.form = this.fb.group({
      plate:         ['', Validators.required],
      make:          ['', Validators.required],
      model:         ['', Validators.required],
      year:          [new Date().getFullYear(), [Validators.required, Validators.min(1990)]],
      owner_name:    ['', Validators.required],
      policy_number: ['', Validators.required],
    });
  }

  submit(): void {
    if (this.form.invalid) return;
    this.api.createVehicle(this.form.value as any).subscribe(v => {
      this.router.navigate(['/vehicles', v.id]);
    });
  }
}
