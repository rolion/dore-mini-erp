import { Component, DestroyRef, ElementRef, EventEmitter, Input, OnInit, Output, ViewChild, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormArray, FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { Observable, finalize, forkJoin, of, switchMap } from 'rxjs';
import { tr } from '../../../core/i18n/translate';
import { ModulesService } from '../../../core/service/modules.service';
import { formatDateTime, toLocalInput, toServerDateTime } from '../../agenda/services/appointments-api.service';
import {
  ClinicalSession, IneligibleItem, NOTES_MAX, PROCEDURE_MAX, Progress, RESULT_MAX, SessionFailure, SessionInput,
  SessionView, blockReasonLabel, ineligibleLabel, pieceText, progressLabel, progressTone,
} from '../models/clinical-session';
import {
  EncounterPlanItem, PlanFailure, acceptanceLabel, acceptanceTone, reasonLabel, validSurfaces,
} from '../models/treatment-plan';
import { ClinicalSessionsApiService } from '../services/clinical-sessions-api.service';
import { TreatmentPlansApiService } from '../services/treatment-plans-api.service';
import { PatientEvolutionComponent } from './patient-evolution.component';

type SaveState = 'clean' | 'dirty' | 'saving' | 'saved' | 'error';
type Tab = 'today' | 'evolution';

interface InterventionMeta {
  description: string;
  plan_number: string;
  piece: number | null;
  valid: string[];
}

/** «Ahora» en La Paz (UTC-4 fijo) para el `datetime-local`. */
function nowLocal(): string {
  return new Date(Date.now() - 4 * 3600 * 1000).toISOString().slice(0, 16);
}

/** Sesión clínica de la atención (PB-ODO-004): borrador con intervenciones, confirmación inmutable y evolución. */
@Component({
  selector: 'app-encounter-clinical-session',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe, PatientEvolutionComponent],
  templateUrl: './encounter-clinical-session.component.html',
  styleUrl: './encounter-clinical-session.component.scss',
})
export class EncounterClinicalSessionComponent implements OnInit {
  private api = inject(ClinicalSessionsApiService);
  private plans = inject(TreatmentPlansApiService);
  private modules = inject(ModulesService);
  private destroyRef = inject(DestroyRef);
  private host = inject<ElementRef<HTMLElement>>(ElementRef);
  private fb = inject(FormBuilder).nonNullable;

  @Input({ required: true }) encounterId = '';
  @Input({ required: true }) patientId = '';
  @Input() patientName = '';
  @Input() appointmentCode: string | null = null;
  @Output() changed = new EventEmitter<void>();

  @ViewChild('confirmDialog') confirmDialog?: ElementRef<HTMLDialogElement>;
  @ViewChild('discardDialog') discardDialog?: ElementRef<HTMLDialogElement>;

  readonly maxes = { procedure: PROCEDURE_MAX, notes: NOTES_MAX, result: RESULT_MAX };
  readonly formatDateTime = formatDateTime;
  readonly pieceText = pieceText;
  readonly progressLabel = progressLabel;
  readonly progressTone = progressTone;
  readonly acceptanceLabel = (item: EncounterPlanItem): string => acceptanceLabel(item.acceptance.state);
  readonly acceptanceTone = (item: EncounterPlanItem): string => acceptanceTone(item.acceptance.state);
  readonly reasonLabel = (item: EncounterPlanItem): string => reasonLabel(item.acceptance.reason);

  tab: Tab = 'today';
  view?: SessionView;
  items: EncounterPlanItem[] = [];
  meta: InterventionMeta[] = [];
  loading = true;
  error = '';
  success = '';
  state: SaveState = 'clean';
  busy = false;
  confirmError = '';
  ineligible: IneligibleItem[] = [];
  fieldErrors: Record<string, string>[] = [];
  attendedError = '';
  maxAttended = nowLocal();
  revision = 0;

  readonly form = this.fb.group({
    attended_at: [nowLocal(), Validators.required],
    interventions: this.fb.array<FormGroup>([]),
  });

  get interventions(): FormArray<FormGroup> {
    return this.form.controls.interventions;
  }

  /** Los planes parten de Servicios: sin ese módulo el panel se oculta en vez de fallar. */
  get unavailable(): boolean {
    return this.modules.isDisabled('services');
  }

  get session(): ClinicalSession | null {
    return this.view?.session ?? null;
  }

  get confirmed(): boolean {
    return this.session?.status === 'confirmed';
  }

  get editable(): boolean {
    return !!this.view && this.view.can_write && this.view.encounter_status === 'in_progress' && !this.confirmed;
  }

  get blockReason(): string {
    return this.view && !this.view.can_write ? blockReasonLabel(this.view.write_block_reason) : '';
  }

  get selectedItemIds(): Set<string> {
    return new Set(this.interventions.controls.map(group => group.value['item_id'] as string));
  }

  ngOnInit(): void {
    if (this.unavailable) {
      this.loading = false;
      return;
    }
    this.form.valueChanges.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      if (this.form.dirty && this.state !== 'saving') this.state = 'dirty';
    });
    this.load();
  }

  load(): void {
    this.loading = true;
    this.error = '';
    forkJoin({ view: this.api.get(this.encounterId), items: this.plans.encounterItems(this.encounterId) })
      .pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading = false)).subscribe({
        next: ({ view, items }) => {
          this.view = view;
          this.items = items.items;
          this.fill(view.session);
        },
        error: (failure: SessionFailure | PlanFailure) => this.error = failure.message,
      });
  }

  /** Carga el borrador (o la sesión confirmada) en el formulario. */
  private fill(session: ClinicalSession | null): void {
    this.maxAttended = nowLocal();
    this.attendedError = '';
    this.interventions.clear({ emitEvent: false });
    this.meta = [];
    this.form.controls.attended_at.setValue(session ? toLocalInput(session.attended_at) : nowLocal(), { emitEvent: false });
    for (const row of session?.interventions ?? []) {
      this.push(row.item_id ?? '', { description: row.description || row.procedure, plan_number: row.plan_number,
        piece: row.piece, valid: validSurfaces(row.piece) },
      { surfaces: row.surfaces, procedure: row.procedure, notes: row.notes, result: row.result, progress: row.progress });
    }
    this.form.markAsPristine();
    this.state = 'clean';
  }

  private push(itemId: string, meta: InterventionMeta, value: { surfaces: string[]; procedure: string; notes: string;
    result: string; progress: Progress }): void {
    this.meta.push(meta);
    this.interventions.push(this.fb.group({
      item_id: [itemId],
      surfaces: [value.surfaces],
      procedure: [value.procedure, [Validators.required, Validators.maxLength(PROCEDURE_MAX)]],
      notes: [value.notes, Validators.maxLength(NOTES_MAX)],
      result: [value.result, Validators.maxLength(RESULT_MAX)],
      progress: [value.progress],
    }), { emitEvent: false });
  }

  get isDraft(): boolean {
    return this.session?.status === 'draft';
  }

  /** Muestra «Sesión de hoy» y lleva el foco a su pestaña (p. ej. desde el aviso de borrador al finalizar). */
  showToday(): void {
    this.tab = 'today';
    setTimeout(() => {
      const tab = this.host.nativeElement.querySelector<HTMLElement>('#tab-today');
      tab?.scrollIntoView({ block: 'start', behavior: 'smooth' });
      tab?.focus();
    });
  }

  /** Pestañas accesibles: flechas, Inicio y Fin cambian de pestaña y mueven el foco (patrón WAI-ARIA). */
  onTabKey(event: KeyboardEvent): void {
    const order: Tab[] = ['today', 'evolution'];
    const index = order.indexOf(this.tab);
    const targets: Partial<Record<string, number>> = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: order.length - 1 };
    const next = targets[event.key];
    if (next === undefined) return;
    event.preventDefault();
    this.tab = order[(next + order.length) % order.length];
    this.host.nativeElement.querySelector<HTMLElement>(`#tab-${this.tab}`)?.focus();
  }

  canAdd(item: EncounterPlanItem): boolean {
    return this.editable && item.acceptance.state === 'accepted' && !this.selectedItemIds.has(item.item_id);
  }

  add(item: EncounterPlanItem): void {
    this.success = '';
    this.push(item.item_id, { description: item.description, plan_number: item.plan_number, piece: item.piece,
      valid: item.valid_surfaces }, { surfaces: [...item.surfaces], procedure: item.description, notes: '', result: '',
      progress: 'continues' });
    this.form.markAsDirty();
    this.state = 'dirty';
  }

  remove(index: number): void {
    this.interventions.removeAt(index);
    this.meta.splice(index, 1);
    this.form.markAsDirty();
    this.state = 'dirty';
  }

  hasSurface(index: number, code: string): boolean {
    return (this.interventions.at(index).value['surfaces'] as string[]).includes(code);
  }

  toggleSurface(index: number, code: string): void {
    const control = this.interventions.at(index).controls['surfaces'];
    const current = control.value as string[];
    const next = current.includes(code) ? current.filter(s => s !== code) : [...current, code];
    control.setValue(this.meta[index].valid.filter(s => next.includes(s)));
    this.form.markAsDirty();
  }

  private input(): SessionInput {
    const value = this.form.getRawValue();
    return {
      attended_at: toServerDateTime(value.attended_at),
      interventions: this.interventions.controls.map(group => {
        const row = group.getRawValue();
        return { item_id: row['item_id'], surfaces: row['surfaces'], procedure: (row['procedure'] as string).trim(),
          notes: (row['notes'] as string).trim(), result: (row['result'] as string).trim(), progress: row['progress'] };
      }),
    };
  }

  private persist(): Observable<ClinicalSession> {
    this.state = 'saving';
    this.ineligible = [];
    this.fieldErrors = [];
    this.attendedError = '';
    return this.api.saveDraft(this.encounterId, this.input());
  }

  private onSaveError(failure: SessionFailure): void {
    this.state = 'error';
    this.error = failure.message;
    this.ineligible = failure.ineligible;
    this.fieldErrors = failure.interventions;
    this.attendedError = failure.fields['attended_at'] ?? '';
  }

  save(): void {
    if (this.busy || this.form.invalid) return;
    this.busy = true;
    this.error = '';
    this.persist().pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.busy = false)).subscribe({
      next: session => this.afterSave(session),
      error: (failure: SessionFailure) => this.onSaveError(failure),
    });
  }

  private afterSave(session: ClinicalSession): void {
    this.view = { ...this.view!, session };
    this.form.markAsPristine();
    this.state = 'saved';
  }

  /** Guarda lo pendiente y abre el resumen con el aviso de registro inmutable. */
  openConfirm(): void {
    if (this.busy || this.form.invalid || !this.interventions.length) return;
    this.error = '';
    this.confirmError = '';
    const pending$ = this.form.dirty || !this.session ? this.persist() : of(this.session);
    this.busy = true;
    pending$.pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.busy = false)).subscribe({
      next: session => { this.afterSave(session); this.confirmDialog?.nativeElement.showModal(); },
      error: (failure: SessionFailure) => this.onSaveError(failure),
    });
  }

  closeConfirm(): void {
    if (!this.busy) this.confirmDialog?.nativeElement.close();
  }

  confirm(): void {
    if (this.busy) return;
    this.busy = true;
    this.confirmError = '';
    this.api.confirm(this.encounterId).pipe(
      takeUntilDestroyed(this.destroyRef),
      switchMap(() => forkJoin({ view: this.api.get(this.encounterId), items: this.plans.encounterItems(this.encounterId) })),
      finalize(() => this.busy = false),
    ).subscribe({
      next: ({ view, items }) => {
        this.confirmDialog?.nativeElement.close();
        this.view = view;
        this.items = items.items;
        this.fill(view.session);
        this.success = tr('DENTISTRY.SESSION.OK_CONFIRMADA');
        this.revision++;
        this.changed.emit();
      },
      error: (failure: SessionFailure) => { this.confirmError = failure.message; this.ineligible = failure.ineligible; },
    });
  }

  openDiscard(): void {
    this.discardDialog?.nativeElement.showModal();
  }

  closeDiscard(): void {
    if (!this.busy) this.discardDialog?.nativeElement.close();
  }

  discard(): void {
    if (this.busy) return;
    this.busy = true;
    const request$ = this.session ? this.api.discard(this.encounterId) : of(undefined);
    request$.pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.busy = false)).subscribe({
      next: () => {
        this.discardDialog?.nativeElement.close();
        this.view = { ...this.view!, session: null };
        this.fill(null);
        this.success = tr('DENTISTRY.SESSION.OK_DESCARTADA');
        this.changed.emit();
        this.load();
      },
      error: (failure: SessionFailure) => { this.discardDialog?.nativeElement.close(); this.error = failure.message; },
    });
  }

  ineligibleText(entry: IneligibleItem): string {
    const index = this.interventions.controls.findIndex(group => group.value['item_id'] === entry.item_id);
    const name = index >= 0 ? this.meta[index].description : '';
    return `${name ? `${name}: ` : ''}${ineligibleLabel(entry.reason)}`;
  }

  fieldError(index: number, field: string): string {
    return this.fieldErrors[index]?.[field] ?? '';
  }

  progressOf(index: number): Progress {
    return this.interventions.at(index).value['progress'] as Progress;
  }

  surfacesOf(index: number): string[] {
    return this.interventions.at(index).value['surfaces'] as string[];
  }
}
