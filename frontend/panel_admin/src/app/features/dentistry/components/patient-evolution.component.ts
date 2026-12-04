import { Component, DestroyRef, ElementRef, Input, OnChanges, ViewChild, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { finalize } from 'rxjs';
import { tr } from '../../../core/i18n/translate';
import { ModulesService } from '../../../core/service/modules.service';
import { formatDateTime } from '../../agenda/services/appointments-api.service';
import {
  AMEND_REASON_MAX, AmendInput, AmendableContent, ClinicalSession, NOTES_MAX, PROCEDURE_MAX, RESULT_MAX,
  SessionFailure, SessionIntervention, changedFields, fieldLabel, fieldValue, pieceText, progressLabel, progressTone,
} from '../models/clinical-session';
import { validSurfaces } from '../models/treatment-plan';
import { ClinicalSessionsApiService } from '../services/clinical-sessions-api.service';

const LONG_TEXT = 240;

/** Evolución cronológica del paciente: sesiones confirmadas, sus intervenciones y enmiendas (PB-ODO-004, UI-04/05). */
@Component({
  selector: 'app-patient-evolution',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe],
  templateUrl: './patient-evolution.component.html',
  styleUrl: './patient-evolution.component.scss',
})
export class PatientEvolutionComponent implements OnChanges {
  private api = inject(ClinicalSessionsApiService);
  private destroyRef = inject(DestroyRef);
  private fb = inject(FormBuilder).nonNullable;
  private modules = inject(ModulesService);

  @Input({ required: true }) patientId = '';
  /** Cambia para forzar la recarga (p. ej. al confirmar una sesión). */
  @Input() revision = 0;
  /** Muestra el título propio (en la ficha); en la pestaña de la atención el título lo da la pestaña. */
  @Input() standalone = false;

  @ViewChild('amendDialog') amendDialog?: ElementRef<HTMLDialogElement>;

  readonly formatDateTime = formatDateTime;
  readonly pieceText = pieceText;
  readonly progressLabel = progressLabel;
  readonly progressTone = progressTone;
  readonly changedFields = changedFields;
  readonly fieldLabel = fieldLabel;
  readonly fieldValue = fieldValue;
  readonly maxes = { procedure: PROCEDURE_MAX, notes: NOTES_MAX, result: RESULT_MAX, reason: AMEND_REASON_MAX };

  sessions: ClinicalSession[] = [];
  count = 0;
  page = 1;
  hasNext = false;
  canWrite = false;
  loading = true;
  error = '';
  success = '';
  expanded = new Set<string>();

  amending?: { session: ClinicalSession; intervention: SessionIntervention };
  amendSurfaces: string[] = [];
  amendError = '';
  amendFields: Record<string, string> = {};
  saving = false;
  readonly amendForm = this.fb.group({
    procedure: ['', [Validators.required, Validators.maxLength(PROCEDURE_MAX)]],
    notes: ['', Validators.maxLength(NOTES_MAX)],
    result: ['', Validators.maxLength(RESULT_MAX)],
    reason: ['', [Validators.required, Validators.maxLength(AMEND_REASON_MAX)]],
  });

  /** La evolución cuelga de los planes, que parten de Servicios: sin ese módulo se oculta en vez de fallar. */
  get unavailable(): boolean {
    return this.modules.isDisabled('services');
  }

  ngOnChanges(): void {
    this.load(this.page);
  }

  load(page = 1): void {
    if (!this.patientId || this.unavailable) {
      this.loading = false;
      return;
    }
    this.loading = true;
    this.error = '';
    this.api.evolution(this.patientId, page).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading = false))
      .subscribe({
        next: result => {
          this.sessions = result.results;
          this.count = result.count;
          this.page = page;
          this.hasNext = !!result.next;
          this.canWrite = result.can_write;
        },
        error: (failure: SessionFailure) => this.error = failure.message,
      });
  }

  isLong(text: string): boolean {
    return text.length > LONG_TEXT;
  }

  shown(id: string, text: string): string {
    return this.expanded.has(id) || !this.isLong(text) ? text : `${text.slice(0, LONG_TEXT)}…`;
  }

  toggle(id: string): void {
    if (this.expanded.has(id)) this.expanded.delete(id);
    else this.expanded.add(id);
  }

  surfacesOf(intervention: SessionIntervention): string[] {
    return intervention.piece === null ? [] : validSurfaces(intervention.piece);
  }

  // --- enmienda -----------------------------------------------------------------------------------------------
  openAmend(session: ClinicalSession, intervention: SessionIntervention): void {
    this.amending = { session, intervention };
    this.amendSurfaces = [...intervention.surfaces];
    this.amendError = '';
    this.amendFields = {};
    this.success = '';
    this.amendForm.reset({ procedure: intervention.procedure, notes: intervention.notes, result: intervention.result, reason: '' });
    this.amendDialog?.nativeElement.showModal();
  }

  closeAmend(): void {
    if (this.saving) return;
    this.amendDialog?.nativeElement.close();
    this.amending = undefined;
  }

  toggleSurface(code: string): void {
    this.amendSurfaces = this.amendSurfaces.includes(code)
      ? this.amendSurfaces.filter(s => s !== code) : [...this.amendSurfaces, code];
  }

  private changes(): AmendInput | null {
    const current = this.amending?.intervention;
    if (!current) return null;
    const value = this.amendForm.getRawValue();
    const order = this.surfacesOf(current);
    const surfaces = order.filter(code => this.amendSurfaces.includes(code));
    const next: AmendableContent = { surfaces, procedure: value.procedure.trim(), notes: value.notes.trim(), result: value.result.trim() };
    const input: AmendInput = { reason: value.reason.trim() };
    if (surfaces.join('') !== current.surfaces.join('')) input.surfaces = surfaces;
    for (const field of ['procedure', 'notes', 'result'] as const) {
      if (next[field] !== current[field]) input[field] = next[field];
    }
    return input;
  }

  get canSubmitAmend(): boolean {
    const input = this.changes();
    return !this.saving && this.amendForm.valid && !!input?.reason && Object.keys(input).length > 1;
  }

  submitAmend(): void {
    const target = this.amending;
    const input = this.changes();
    if (!target || !input || !this.canSubmitAmend) return;
    this.saving = true;
    this.amendError = '';
    this.api.amend(target.session.id, target.intervention.id, input)
      .pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.saving = false)).subscribe({
        next: () => {
          this.amendDialog?.nativeElement.close();
          this.amending = undefined;
          this.success = tr('DENTISTRY.SESSION.OK_ENMIENDA');
          this.load(this.page);
        },
        error: (failure: SessionFailure) => { this.amendError = failure.message; this.amendFields = failure.fields; },
      });
  }
}
