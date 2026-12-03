import { Component, DestroyRef, Input, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { tr } from '../../../core/i18n/translate';
import { ModulesService } from '../../../core/service/modules.service';
import {
  EncounterPlanItem, OBSERVATIONS_MAX, PlanFailure, acceptanceLabel, acceptanceTone, reasonLabel,
} from '../models/treatment-plan';
import { TreatmentPlansApiService } from '../services/treatment-plans-api.service';

/** Panel «Tratamientos del paciente» de una atención en progreso: registra sesiones solo de ítems aceptados. */
@Component({
  selector: 'app-encounter-treatment-sessions',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe],
  template: `
    @if (!unavailable) {
    <div class="border rounded p-3 mb-4">
      <h5 class="mb-2">{{ 'DENTISTRY.PLANS.SEC_TRATAMIENTOS' | translate }}</h5>
      @if (loading) { <p role="status" class="mb-0">{{ 'DENTISTRY.PLANS.CARGANDO' | translate }}</p> }
      @if (error) { <p class="alert alert-danger" role="alert">{{ error }}</p> }
      @if (success) { <p class="alert alert-success" role="status">{{ success }}</p> }
      @if (!loading && !error && !items.length) { <p class="text-muted mb-0">{{ 'DENTISTRY.PLANS.SIN_TRATAMIENTOS' | translate }}</p> }
      @for (item of items; track item.item_id) {
        <div class="py-2 border-top">
          <div class="d-flex flex-wrap gap-2 align-items-center">
            <strong>{{ item.description }}</strong>
            <span>{{ item.piece_label || ('DENTISTRY.PLANS.SERVICIO_GENERAL' | translate) }}</span>
            <small class="text-muted">{{ item.plan_number }} · {{ 'DENTISTRY.PLANS.FASE_N' | translate: { n: item.phase } }} · {{ 'DENTISTRY.PLANS.SESIONES_DE' | translate: { done: item.sessions_done, planned: item.planned_sessions } }}</small>
            <span class="badge" [class]="tone(item)">{{ label(item) }}</span>
            @if (item.registered_here) { <span class="badge bg-success-subtle text-success-emphasis">{{ 'DENTISTRY.PLANS.SESION_REGISTRADA' | translate }}</span> }
            @if (item.acceptance.state === 'accepted' && !item.registered_here) {
              <button type="button" class="btn btn-sm btn-outline-primary ms-auto" [disabled]="saving" (click)="select(item)">{{ 'DENTISTRY.PLANS.REGISTRAR_SESION' | translate }}</button>
            }
          </div>
          @if (item.acceptance.state !== 'accepted') {
            <small class="d-block text-muted">{{ reason(item) }}
              @if (item.acceptance.proforma_id) { <a [routerLink]="['/pocketbiz/dentistry/proformas', item.acceptance.proforma_id]">{{ 'DENTISTRY.PLANS.RESOLVER_ACEPTACION' | translate }}</a> }
              @else { <a [routerLink]="['/pocketbiz/dentistry/treatment-plans', item.plan_id]">{{ 'DENTISTRY.PLANS.VER_PLAN' | translate }}</a> }
            </small>
          }
          @if (selected?.item_id === item.item_id) {
            <form class="mt-2" (submit)="$event.preventDefault(); register()" novalidate>
              <label [for]="'note-' + item.item_id">{{ 'DENTISTRY.PLANS.NOTA_SESION' | translate }}</label>
              <textarea [id]="'note-' + item.item_id" class="form-control" rows="2" [maxlength]="notesMax" [formControl]="notes"></textarea>
              <div class="d-flex gap-2 mt-2">
                <button type="submit" class="btn btn-sm btn-primary" [disabled]="saving || notes.invalid">{{ (saving ? 'DENTISTRY.PLANS.PROCESANDO' : 'DENTISTRY.PLANS.CONFIRMAR_SESION') | translate }}</button>
                <button type="button" class="btn btn-sm btn-light" [disabled]="saving" (click)="selected = undefined">{{ 'DENTISTRY.PLANS.VOLVER' | translate }}</button>
              </div>
            </form>
          }
        </div>
      }
    </div>
    }`,
})
export class EncounterTreatmentSessionsComponent implements OnInit {
  private api = inject(TreatmentPlansApiService);
  private destroyRef = inject(DestroyRef);
  private modules = inject(ModulesService);
  private fb = inject(FormBuilder).nonNullable;

  @Input({ required: true }) encounterId = '';

  readonly notesMax = OBSERVATIONS_MAX;
  readonly notes = this.fb.control('', Validators.maxLength(OBSERVATIONS_MAX));
  readonly tone = (item: EncounterPlanItem): string => acceptanceTone(item.acceptance.state);
  readonly label = (item: EncounterPlanItem): string => acceptanceLabel(item.acceptance.state);
  readonly reason = (item: EncounterPlanItem): string => reasonLabel(item.acceptance.reason);

  items: EncounterPlanItem[] = [];
  selected?: EncounterPlanItem;
  loading = true;
  saving = false;
  error = '';
  success = '';

  /** Los planes parten de Servicios: sin ese módulo el panel se oculta en vez de fallar. */
  get unavailable(): boolean {
    return this.modules.isDisabled('services');
  }

  ngOnInit(): void {
    if (this.unavailable) {
      this.loading = false;
      return;
    }
    this.load();
  }

  load(): void {
    this.loading = true;
    this.api.encounterItems(this.encounterId).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading = false))
      .subscribe({ next: result => this.items = result.items, error: (failure: PlanFailure) => this.error = failure.message });
  }

  select(item: EncounterPlanItem): void {
    this.selected = item;
    this.notes.reset('');
    this.success = '';
  }

  register(): void {
    const item = this.selected;
    if (!item || this.saving || this.notes.invalid) return;
    this.saving = true;
    this.error = '';
    this.api.registerSession(this.encounterId, item.item_id, this.notes.value.trim())
      .pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.saving = false)).subscribe({
        next: () => { this.selected = undefined; this.success = tr('DENTISTRY.PLANS.OK_SESION'); this.load(); },
        error: (failure: PlanFailure) => { this.error = failure.message; this.selected = undefined; this.load(); },
      });
  }
}
