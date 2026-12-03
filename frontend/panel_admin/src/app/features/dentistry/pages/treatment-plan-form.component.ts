import { Component, DestroyRef, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormArray, FormBuilder, FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { NgSelectComponent } from '@ng-select/ng-select';
import { TranslatePipe } from '@ngx-translate/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { HasUnsavedChanges } from '../../../core/guard/unsaved-changes.guard';
import { tr } from '../../../core/i18n/translate';
import { fetchAll } from '../../agenda/services/fetch-all';
import { Profile } from '../../personnel/models/profile';
import { PersonnelApiService } from '../../personnel/services/personnel-api.service';
import { CatalogService } from '../../services/models/service';
import { ServicesApiService } from '../../services/services/services-api.service';
import { Evaluation } from '../models/odontogram';
import {
  MAX_PHASE, MAX_SESSIONS, NOTES_MAX, OBSERVATIONS_MAX, PERMANENT_PIECES, PlanFailure, PlanInput, PlanItem, PlanItemInput,
  TEMPORARY_PIECES, TreatmentPlan, surfaceLabel, validSurfaces,
} from '../models/treatment-plan';
import { DentistryApiService } from '../services/dentistry-api.service';
import { OdontogramApiService } from '../services/odontogram-api.service';
import { TreatmentPlansApiService } from '../services/treatment-plans-api.service';

interface ItemValues {
  id?: string; inherited?: boolean; description?: string; service_id?: string; quantity?: string; piece?: number | null;
  surfaces?: string[]; phase?: number; planned_sessions?: number; observations?: string;
}

/** Alta y edición de un plan en borrador (o de su revisión): cabecera y tabla de ítems por pieza y fase. */
@Component({
  selector: 'app-treatment-plan-form',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe, NgSelectComponent],
  templateUrl: './treatment-plan-form.component.html',
})
export class TreatmentPlanFormComponent implements OnInit, HasUnsavedChanges {
  private api = inject(TreatmentPlansApiService);
  private patientsApi = inject(DentistryApiService);
  private odontograms = inject(OdontogramApiService);
  private servicesApi = inject(ServicesApiService);
  private personnel = inject(PersonnelApiService);
  private router = inject(Router);
  private route = inject(ActivatedRoute);
  private destroyRef = inject(DestroyRef);
  private fb = inject(FormBuilder).nonNullable;

  readonly notesMax = NOTES_MAX;
  readonly observationsMax = OBSERVATIONS_MAX;
  readonly maxPhase = MAX_PHASE;
  readonly maxSessions = MAX_SESSIONS;
  readonly permanent = PERMANENT_PIECES;
  readonly temporary = TEMPORARY_PIECES;
  readonly surfaceLabel = surfaceLabel;
  readonly form = this.fb.group({
    date: [this.today(), Validators.required],
    professional_id: ['', Validators.required],
    evaluation_id: '',
    notes: ['', Validators.maxLength(NOTES_MAX)],
    items: this.fb.array([this.newItem()]),
  });

  planId: string | null = null;
  patientId = '';
  patientName = '';
  header = '';
  services: CatalogService[] = [];
  doctors: Profile[] = [];
  evaluations: Evaluation[] = [];
  saving = false;
  readOnly = false;
  loading = true;
  error = '';
  fields: Record<string, string> = {};
  itemErrors: Record<string, string>[] = [];

  get items(): FormArray {
    return this.form.controls.items;
  }

  ngOnInit(): void {
    const params = this.route.snapshot.paramMap;
    this.planId = params.get('planId');
    this.patientId = this.route.snapshot.queryParamMap.get('patientId') ?? '';
    let pending = 2;
    const done = () => { if (--pending === 0) this.loading = false; };
    fetchAll(page => this.servicesApi.list({ active: true, pageSize: 100, page })).pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({ next: services => { this.services = services; done(); }, error: () => { this.error = tr('DENTISTRY.PLANS.ERR_CARGA_FORM'); done(); } });
    fetchAll(page => this.personnel.list('professionals', { page, page_size: 100 })).pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({ next: people => this.doctors = people, error: () => this.error = tr('DENTISTRY.PLANS.ERR_DOCTORES') });
    if (this.planId) {
      this.api.get(this.planId).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
        next: plan => { this.load(plan); done(); },
        error: (failure: unknown) => { this.fail(failure); done(); },
      });
    } else {
      this.patientsApi.get(this.patientId).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
        next: patient => {
          this.patientName = patient.customer.name;
          if (!patient.active) { this.error = tr('DENTISTRY.PLANS.ARCHIVADO'); this.readOnly = true; }
          this.loadEvaluations();
          done();
        },
        error: () => { this.error = tr('DENTISTRY.PLANS.ERR_PACIENTE'); this.readOnly = true; done(); },
      });
    }
  }

  private fail(failure: unknown): void {
    this.error = (failure as PlanFailure | undefined)?.message ?? tr('DENTISTRY.PLANS.ERR_GENERICO');
    this.readOnly = true;
  }

  private today(): string {
    return new Intl.DateTimeFormat('en-CA', {
      timeZone: 'America/La_Paz', year: 'numeric', month: '2-digit', day: '2-digit',
    }).format(new Date());
  }

  private loadEvaluations(): void {
    this.odontograms.list(this.patientId).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: page => this.evaluations = page.results.filter(evaluation => evaluation.status === 'confirmed'),
      error: () => this.evaluations = [],
    });
  }

  private newItem(values: ItemValues = {}) {
    const group = this.fb.group({
      id: values.id ?? '',
      inherited: values.inherited ?? false,
      description: values.description ?? '',
      service_id: [values.service_id ?? '', Validators.required],
      quantity: [values.quantity ?? '1', [Validators.required, Validators.min(0.01), Validators.max(9999.99)]],
      piece: new FormControl<number | null>(values.piece ?? null),
      surfaces: new FormControl<string[]>(values.surfaces ?? [], { nonNullable: true }),
      phase: [values.phase ?? 1, [Validators.required, Validators.min(1), Validators.max(MAX_PHASE)]],
      planned_sessions: [values.planned_sessions ?? 1, [Validators.required, Validators.min(1), Validators.max(MAX_SESSIONS)]],
      observations: [values.observations ?? '', Validators.maxLength(OBSERVATIONS_MAX)],
    });
    if (values.inherited) group.disable({ emitEvent: false });
    return group;
  }

  private load(plan: TreatmentPlan): void {
    this.patientId = plan.customer_id;
    this.patientName = plan.patient_name;
    this.header = `${plan.number} · v${plan.version}`;
    if (!plan.allowed_actions.includes('edit')) {
      this.error = tr('DENTISTRY.PLANS.ERR_SOLO_BORRADOR');
      this.readOnly = true;
    }
    this.form.patchValue({ date: plan.date, professional_id: plan.professional?.id ?? '',
      evaluation_id: plan.evaluation_id ?? '', notes: plan.notes });
    this.items.clear();
    for (const item of plan.items) this.items.push(this.newItem(this.valuesOf(item)));
    this.loadEvaluations();
    this.form.markAsPristine();
  }

  private valuesOf(item: PlanItem): ItemValues {
    return { id: item.id, inherited: item.inherited, description: item.description, service_id: item.service_id,
      quantity: item.quantity, piece: item.piece, surfaces: item.surfaces, phase: item.phase,
      planned_sessions: item.planned_sessions, observations: item.observations };
  }

  hasUnsavedChanges(): boolean {
    return this.form.dirty && !this.saving;
  }

  isLocked(index: number): boolean {
    return !!this.items.at(index).get('inherited')?.value;
  }

  addItem(): void {
    this.items.push(this.newItem());
    this.form.markAsDirty();
  }

  removeItem(index: number): void {
    this.items.removeAt(index);
    this.itemErrors = [];
    this.form.markAsDirty();
  }

  /** Superficies que admite la pieza elegida (ninguna si el servicio es general). */
  surfacesFor(index: number): string[] {
    return validSurfaces(this.items.at(index).get('piece')?.value ?? null);
  }

  hasSurface(index: number, code: string): boolean {
    return ((this.items.at(index).get('surfaces')?.value ?? []) as string[]).includes(code);
  }

  toggleSurface(index: number, code: string): void {
    const control = this.items.at(index).get('surfaces') as FormControl<string[]>;
    const current = control.value;
    control.setValue(current.includes(code) ? current.filter(item => item !== code) : [...current, code]);
    control.markAsDirty();
  }

  /** Al cambiar de pieza se descartan las superficies que ya no corresponden. */
  pieceChanged(index: number): void {
    const control = this.items.at(index).get('surfaces') as FormControl<string[]>;
    const allowed = this.surfacesFor(index);
    control.setValue(control.value.filter(code => allowed.includes(code)));
  }

  submit(): void {
    this.form.markAllAsTouched();
    if (this.form.invalid || this.saving || this.readOnly) return;
    const value = this.form.getRawValue();
    const input: PlanInput = {
      date: value.date,
      professional_id: value.professional_id || null,
      evaluation_id: value.evaluation_id || null,
      notes: value.notes,
      items: (this.items.getRawValue() as (ItemValues & { quantity: string })[]).map((item): PlanItemInput => ({
        ...(item.id ? { id: item.id } : {}),
        service_id: item.service_id,
        quantity: String(item.quantity),
        piece: item.piece ?? null,
        surfaces: item.surfaces ?? [],
        phase: Number(item.phase),
        planned_sessions: Number(item.planned_sessions),
        observations: item.observations ?? '',
      })),
    };
    this.saving = true;
    this.error = '';
    this.fields = {};
    this.itemErrors = [];
    const request = this.planId ? this.api.update(this.planId, input) : this.api.create(this.patientId, input);
    request.pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.saving = false)).subscribe({
      next: plan => {
        this.form.markAsPristine();
        void this.router.navigate(['/pocketbiz/dentistry/treatment-plans', plan.id]);
      },
      error: (failure: unknown) => {
        const parsed = failure as PlanFailure;
        this.error = parsed.message;
        this.fields = parsed.fields ?? {};
        this.itemErrors = parsed.items ?? [];
      },
    });
  }
}
