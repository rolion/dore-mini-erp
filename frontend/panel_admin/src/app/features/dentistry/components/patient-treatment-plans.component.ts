import { Component, DestroyRef, Input, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { TranslatePipe } from '@ngx-translate/core';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { ModulesService } from '../../../core/service/modules.service';
import { PlanFailure, PlanSummary, planStatusLabel, planTone } from '../models/treatment-plan';
import { TreatmentPlansApiService } from '../services/treatment-plans-api.service';

/** Tarjeta «Planes de tratamiento» de la ficha del paciente: lista corta y acceso a «Nuevo plan». */
@Component({
  selector: 'app-patient-treatment-plans',
  imports: [RouterLink, TranslatePipe],
  template: `
    @if (!unavailable) {
    <div class="card shadow-sm border-0 mb-4">
      <div class="card-body">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
          <h5 class="card-title mb-0">{{ 'DENTISTRY.PLANS.SECCION_PACIENTE' | translate }}</h5>
          @if (active) {
            <a class="btn btn-sm btn-primary" [routerLink]="['/pocketbiz/dentistry/treatment-plans/nuevo']" [queryParams]="{ patientId: patientId }">{{ 'DENTISTRY.PLANS.NUEVO_PLAN' | translate }}</a>
          }
        </div>
        @if (loading) { <p role="status" class="mb-0">{{ 'DENTISTRY.PLANS.CARGANDO' | translate }}</p> }
        @if (error) { <p class="alert alert-danger mb-0" role="alert">{{ error }}</p> }
        @if (!loading && !error && !items.length) { <p class="text-muted mb-0">{{ 'DENTISTRY.PLANS.SIN_PLANES_PACIENTE' | translate }}</p> }
        @if (items.length) {
          <ul class="list-unstyled mb-0">
            @for (item of items; track item.id) {
              <li class="d-flex flex-wrap gap-2 align-items-center py-1">
                <a [routerLink]="['/pocketbiz/dentistry/treatment-plans', item.id]">{{ item.number }} · v{{ item.version }}</a>
                <span>{{ item.date }}</span>
                <span class="badge" [class]="tone(item.status)">{{ label(item.status) }}</span>
                <small class="text-muted">{{ 'DENTISTRY.PLANS.ITEMS_ACEPTADOS' | translate: { accepted: item.accepted_count, total: item.items_count } }}</small>
              </li>
            }
          </ul>
        }
      </div>
    </div>
    }`,
})
export class PatientTreatmentPlansComponent implements OnInit {
  private api = inject(TreatmentPlansApiService);
  private destroyRef = inject(DestroyRef);
  private modules = inject(ModulesService);

  @Input({ required: true }) patientId = '';
  @Input() active = true;

  readonly tone = planTone;
  readonly label = planStatusLabel;
  items: PlanSummary[] = [];
  loading = true;
  error = '';

  /** Los planes parten de Servicios: sin ese módulo la tarjeta se oculta en vez de fallar. */
  get unavailable(): boolean {
    return this.modules.isDisabled('services');
  }

  ngOnInit(): void {
    if (this.unavailable) {
      this.loading = false;
      return;
    }
    this.api.forPatient(this.patientId).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading = false))
      .subscribe({ next: page => this.items = page.results, error: (failure: PlanFailure) => this.error = failure.message });
  }
}
