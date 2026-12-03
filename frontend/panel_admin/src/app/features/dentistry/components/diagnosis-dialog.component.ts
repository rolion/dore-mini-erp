import { Component, DestroyRef, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { NgSelectComponent } from '@ng-select/ng-select';
import { NgbActiveModal } from '@ng-bootstrap/ng-bootstrap';
import { TranslatePipe } from '@ngx-translate/core';
import { Observable, finalize } from 'rxjs';
import { tr } from '../../../core/i18n/translate';
import { fetchAll } from '../../agenda/services/fetch-all';
import { ServicesApiService } from '../../services/services/services-api.service';
import { Diagnosis, DiagnosisInput, FindingContext, sortSurfaces } from '../models/diagnosis';
import { DIAGNOSIS_MAX, OdontogramCatalog, OdontogramCondition, SurfaceCode } from '../models/odontogram';
import { PlanFailure } from '../models/treatment-plan';
import { DiagnosesApiService } from '../services/diagnoses-api.service';
import { conditionName, surfaceName, validSurfaces } from '../services/odontogram-utils';

interface ServiceOption { id: string; label: string; }

/** `create`/`edit` desde la sección; `add`/`update` desde un hallazgo del odontograma (pieza, condición y superficies fijas). */
export type DiagnosisDialogMode = 'create' | 'edit' | 'add' | 'update';

/** Alta y edición de un diagnóstico del catálogo; se cierra devolviendo la entrada guardada (DDR catálogo §1-2). */
@Component({
  selector: 'app-diagnosis-dialog',
  imports: [ReactiveFormsModule, TranslatePipe, NgSelectComponent],
  templateUrl: './diagnosis-dialog.component.html',
})
export class DiagnosisDialogComponent implements OnInit {
  private api = inject(DiagnosesApiService);
  private servicesApi = inject(ServicesApiService);
  private destroyRef = inject(DestroyRef);
  readonly modal = inject(NgbActiveModal);

  readonly diagnosisMax = DIAGNOSIS_MAX;
  readonly form = inject(FormBuilder).nonNullable.group({
    piece: [0, [Validators.required, Validators.min(11)]],
    condition: ['', Validators.required],
    surfaces: [[] as SurfaceCode[]],
    diagnosis: ['', [Validators.required, Validators.maxLength(DIAGNOSIS_MAX)]],
    service_id: [null as string | null],
    target: ['new'],
  });

  catalog: OdontogramCatalog | null = null;
  mode: DiagnosisDialogMode = 'create';
  editing: Diagnosis | null = null;
  /** Opciones existentes para la combinación del hallazgo (modo `update`). */
  existing: Diagnosis[] = [];
  serviceOptions: ServiceOption[] = [];
  private activeServices: ServiceOption[] = [];
  saving = false;
  error = '';
  fieldErrors: Record<string, string> = {};

  ngOnInit(): void {
    fetchAll(page => this.servicesApi.list({ active: true, pageSize: 100, page })).pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: services => { this.activeServices = services.map(s => ({ id: s.id, label: s.name })); this.buildOptions(); },
        error: () => this.buildOptions(),
      });
  }

  /** Configura el diálogo antes de mostrarlo. */
  setup(catalog: OdontogramCatalog, mode: DiagnosisDialogMode, options: { entry?: Diagnosis; finding?: FindingContext; existing?: Diagnosis[] } = {}): void {
    this.catalog = catalog;
    this.mode = mode;
    this.editing = options.entry ?? null;
    this.existing = options.existing ?? [];
    const source = options.entry ?? options.finding;
    this.form.reset({
      piece: source?.piece ?? 0, condition: source?.condition ?? '', surfaces: sortSurfaces(source?.surfaces ?? []),
      diagnosis: source?.diagnosis ?? '', service_id: options.entry?.service?.id ?? null, target: 'new',
    });
    if (this.locked) {
      this.form.controls.piece.disable();
      this.form.controls.condition.disable();
    }
    this.buildOptions();
  }

  get locked(): boolean { return this.mode === 'add' || this.mode === 'update'; }
  get title(): string {
    const keys: Record<DiagnosisDialogMode, string> = {
      create: 'DENTISTRY.DIAGNOSES.NUEVO', edit: 'DENTISTRY.DIAGNOSES.EDITAR_TITULO',
      add: 'DENTISTRY.DIAGNOSES.AGREGAR_TITULO', update: 'DENTISTRY.DIAGNOSES.ACTUALIZAR_TITULO',
    };
    return tr(keys[this.mode]);
  }
  get teeth(): number[] {
    return this.catalog ? [...this.catalog.teeth.permanent, ...this.catalog.teeth.temporary] : [];
  }
  get conditions(): OdontogramCondition[] { return this.catalog?.conditions ?? []; }
  get selectedCondition(): OdontogramCondition | undefined {
    return this.conditions.find(condition => condition.code === this.form.controls.condition.value);
  }
  get pieceSurfaces(): SurfaceCode[] {
    const piece = this.form.controls.piece.value;
    return piece ? validSurfaces(piece) : [];
  }
  get surfacesDisabled(): boolean { return this.locked || this.selectedCondition?.scope === 'whole'; }
  get surfacesText(): string {
    const surfaces = this.form.controls.surfaces.value;
    return surfaces.length ? surfaces.map(code => this.surfaceLabel(code)).join(', ') : tr('DENTISTRY.ODONTOGRAM.PIEZA_COMPLETA');
  }

  conditionLabel(condition: OdontogramCondition): string { return `${condition.abbr} · ${conditionName(this.catalog, condition.code)}`; }
  surfaceLabel(code: SurfaceCode): string { return `${code} · ${surfaceName(this.catalog, code)}`; }
  surfaceChecked(code: SurfaceCode): boolean { return this.form.controls.surfaces.value.includes(code); }

  toggleSurface(code: SurfaceCode, checked: boolean): void {
    const current = this.form.controls.surfaces.value.filter(item => item !== code);
    this.form.controls.surfaces.setValue(sortSurfaces(checked ? [...current, code] : current));
  }

  /** Al cambiar de pieza o a una condición de pieza completa, se descartan superficies que ya no aplican. */
  pieceOrConditionChanged(): void {
    const valid = this.pieceSurfaces;
    const keep = this.selectedCondition?.scope === 'whole' ? [] : this.form.controls.surfaces.value.filter(code => valid.includes(code));
    this.form.controls.surfaces.setValue(keep);
  }

  targetChanged(): void {
    const target = this.existing.find(entry => entry.id === this.form.controls.target.value);
    if (target) this.form.controls.service_id.setValue(target.service?.id ?? null);
  }

  /** Lista estable para ng-select: activos más el servicio inactivo actual, si lo hay. */
  private buildOptions(): void {
    const active = this.activeServices;
    const current = this.editing?.service;
    const stale = current && !current.active && !active.some(option => option.id === current.id)
      ? [{ id: current.id, label: tr('DENTISTRY.PLANS.CFG_INACTIVO', { name: current.name }) }] : [];
    this.serviceOptions = [...active, ...stale];
  }

  save(): void {
    if (this.saving) return;
    this.form.markAllAsTouched();
    if (this.form.invalid || !this.form.controls.diagnosis.value.trim()) {
      this.error = tr('DENTISTRY.PLANS.ERR_REVISA');
      return;
    }
    const raw = this.form.getRawValue();
    const input: DiagnosisInput = {
      piece: raw.piece, condition: raw.condition, surfaces: sortSurfaces(raw.surfaces),
      diagnosis: raw.diagnosis.trim(), service_id: raw.service_id || null,
    };
    const targetId = this.mode === 'edit' ? this.editing?.id : this.mode === 'update' && raw.target !== 'new' ? raw.target : null;
    const request: Observable<Diagnosis> = targetId ? this.api.update(targetId, input) : this.api.create(input);
    this.saving = true;
    this.error = '';
    this.fieldErrors = {};
    request.pipe(takeUntilDestroyed(this.destroyRef), finalize(() => { this.saving = false; })).subscribe({
      next: saved => this.modal.close(saved),
      error: (failure: PlanFailure) => { this.error = failure.message; this.fieldErrors = failure.fields; },
    });
  }
}
