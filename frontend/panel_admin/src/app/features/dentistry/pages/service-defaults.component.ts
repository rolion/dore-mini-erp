import { Component, DestroyRef, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormArray, FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { NgSelectComponent } from '@ng-select/ng-select';
import { TranslatePipe } from '@ngx-translate/core';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { HasUnsavedChanges } from '../../../core/guard/unsaved-changes.guard';
import { tr } from '../../../core/i18n/translate';
import { fetchAll } from '../../agenda/services/fetch-all';
import { CatalogService } from '../../services/models/service';
import { ServicesApiService } from '../../services/services/services-api.service';
import { ConditionRule, RuleInput, ServiceRef } from '../models/service-defaults';
import { PlanFailure, conditionLabel } from '../models/treatment-plan';
import { ServiceDefaultsApiService } from '../services/service-defaults-api.service';

interface ServiceOption { id: string; label: string; }

type RuleGroup = FormGroup<{
  condition: FormControl<string>;
  default_service_id: FormControl<string | null>;
  alternative_service_ids: FormControl<string[]>;
}>;

/** Servicio por diagnóstico: servicio predeterminado y alternativas del catálogo activo por condición del odontograma. */
@Component({
  selector: 'app-service-defaults',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe, NgSelectComponent],
  templateUrl: './service-defaults.component.html',
})
export class ServiceDefaultsComponent implements OnInit, HasUnsavedChanges {
  private api = inject(ServiceDefaultsApiService);
  private servicesApi = inject(ServicesApiService);
  private destroyRef = inject(DestroyRef);

  readonly conditionLabel = conditionLabel;
  readonly rows = new FormArray<RuleGroup>([]);
  /** Raíz del formulario: sin directiva en el <form>, (ngSubmit) no se dispara y el navegador recarga la página. */
  readonly form = new FormGroup({ rows: this.rows });

  conditions: ConditionRule[] = [];
  services: CatalogService[] = [];
  loading = true;
  saving = false;
  error = '';
  success = '';
  rowErrors: Record<string, string>[] = [];
  /** Opciones por fila, calculadas una vez: un arreglo nuevo en cada ciclo hace que ng-select pierda el clic. */
  rowOptions: ServiceOption[][] = [];

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading = true;
    this.error = '';
    let pending = 2;
    const done = () => { if (--pending === 0) this.loading = false; };
    fetchAll(page => this.servicesApi.list({ active: true, pageSize: 100, page })).pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({ next: services => { this.services = services; this.buildOptions(); done(); },
        error: () => { this.error = tr('DENTISTRY.PLANS.CFG_ERR_CARGA'); done(); } });
    this.api.get().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: data => { this.conditions = data.conditions; this.fill(); done(); },
      error: (failure: PlanFailure) => { this.error = failure.message; done(); },
    });
  }

  private newRow(rule: ConditionRule): RuleGroup {
    return new FormGroup({
      condition: new FormControl(rule.condition, { nonNullable: true }),
      default_service_id: new FormControl<string | null>({ value: rule.default_service?.id ?? null, disabled: !rule.treatable }),
      alternative_service_ids: new FormControl<string[]>({ value: rule.alternatives.map(a => a.id), disabled: !rule.treatable },
        { nonNullable: true }),
    });
  }

  private fill(): void {
    this.rows.clear();
    for (const rule of this.conditions) this.rows.push(this.newRow(rule));
    this.rowErrors = [];
    this.buildOptions();
    this.rows.markAsPristine();
  }

  private buildOptions(): void {
    this.rowOptions = this.conditions.map((_, index) => this.options(index));
  }

  /** Clase de la insignia: el catálogo puede traer colores ya «-subtle» (p. ej. fractura). */
  badgeClass(color: string): string {
    const base = (color || 'secondary').replace(/-subtle$/, '');
    return `badge bg-${base}-subtle text-${base}-emphasis`;
  }

  hasUnsavedChanges(): boolean {
    return this.rows.dirty && !this.saving;
  }

  /** Servicios activos del catálogo más los ya asociados que se desactivaron (marcados para cambiarlos). */
  options(index: number): ServiceOption[] {
    const rule = this.conditions[index];
    const stale: ServiceRef[] = [rule.default_service, ...rule.alternatives].filter((s): s is ServiceRef => !!s && !s.active);
    const active = this.services.map(service => ({ id: service.id, label: service.name }));
    return [...active, ...stale.map(s => ({ id: s.id, label: tr('DENTISTRY.PLANS.CFG_INACTIVO', { name: s.name }) }))];
  }

  hasInactive(index: number): boolean {
    const rule = this.conditions[index];
    return [rule.default_service, ...rule.alternatives].some(service => !!service && !service.active);
  }

  save(): void {
    if (this.saving || this.loading) return;
    const items: RuleInput[] = this.rows.getRawValue()
      .map((row, index) => ({ row, rule: this.conditions[index] }))
      .filter(({ rule }) => rule.treatable)
      .map(({ row }) => ({
        condition: row.condition,
        default_service_id: row.default_service_id || null,
        alternative_service_ids: (row.alternative_service_ids ?? []).filter(id => id !== row.default_service_id),
      }));
    this.saving = true;
    this.error = '';
    this.success = '';
    this.rowErrors = [];
    this.api.save(items).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.saving = false)).subscribe({
      next: data => { this.conditions = data.conditions; this.fill(); this.success = tr('DENTISTRY.PLANS.CFG_OK'); },
      error: (failure: PlanFailure) => {
        this.error = failure.message;
        // Los errores vienen por posición en lo enviado (solo condiciones con servicio): se reubican por condición.
        const sent = this.conditions.filter(rule => rule.treatable).map(rule => rule.condition);
        this.rowErrors = [];
        failure.items.forEach((errors, position) => {
          const index = this.conditions.findIndex(rule => rule.condition === sent[position]);
          if (index >= 0) this.rowErrors[index] = errors;
        });
      },
    });
  }
}
