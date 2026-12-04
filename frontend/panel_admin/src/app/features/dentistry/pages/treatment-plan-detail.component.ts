import { DatePipe } from '@angular/common';
import { Component, DestroyRef, ElementRef, OnInit, ViewChild, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ContextDocumentsLinkComponent } from '../components/context-documents-link.component';
import { TranslatePipe } from '@ngx-translate/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { tr } from '../../../core/i18n/translate';
import {
  PlanAction, PlanFailure, PlanItem, REASON_MAX, SyncDecision, SyncPreview, TreatmentPlan, acceptanceLabel, acceptanceTone,
  clinicalLabel, clinicalTone, conditionLabel, findingLabel, groupByPhase, planStatusLabel, planTone, reasonLabel,
} from '../models/treatment-plan';
import { TreatmentPlansApiService } from '../services/treatment-plans-api.service';

type DialogKind = 'confirm' | 'cancel-plan' | 'complete-item' | 'cancel-item';

/** Detalle del plan: ítems agrupados por fase con aceptación, avance clínico y cobro en columnas separadas. */
@Component({
  selector: 'app-treatment-plan-detail',
  imports: [DatePipe, ReactiveFormsModule, RouterLink, TranslatePipe, ContextDocumentsLinkComponent],
  templateUrl: './treatment-plan-detail.component.html',
  styleUrl: './treatment-plan-detail.component.scss',
})
export class TreatmentPlanDetailComponent implements OnInit {
  private api = inject(TreatmentPlansApiService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private destroyRef = inject(DestroyRef);
  private fb = inject(FormBuilder).nonNullable;

  @ViewChild('dialog') dialog?: ElementRef<HTMLDialogElement>;
  @ViewChild('syncDialog') syncDialog?: ElementRef<HTMLDialogElement>;

  readonly statusLabel = planStatusLabel;
  readonly tone = planTone;
  readonly clinicalLabel = clinicalLabel;
  readonly clinicalTone = clinicalTone;
  readonly acceptanceLabel = acceptanceLabel;
  readonly acceptanceTone = acceptanceTone;
  readonly reasonLabel = reasonLabel;
  readonly conditionLabel = conditionLabel;
  readonly findingLabel = findingLabel;
  readonly reasonMax = REASON_MAX;
  readonly reason = this.fb.control('', [Validators.required, Validators.maxLength(REASON_MAX)]);

  plan?: TreatmentPlan;
  dialogKind: DialogKind = 'confirm';
  dialogItem?: PlanItem;
  loading = true;
  saving = false;
  error = '';
  dialogError = '';
  success = '';
  evaluationError = '';
  preview?: SyncPreview;
  resolutions: Record<string, SyncDecision> = {};
  syncLoading = false;
  syncError = '';

  ngOnInit(): void {
    this.load();
  }

  get planId(): string {
    return this.route.snapshot.paramMap.get('planId') ?? '';
  }

  get groups() {
    return this.plan ? groupByPhase(this.plan.items) : [];
  }

  /** Hay una evaluación confirmada más reciente que la de referencia: se ofrece revisar los cambios. */
  get staleEvaluation(): boolean {
    const plan = this.plan;
    return !!plan && plan.status === 'draft' && !!plan.latest_evaluation && plan.latest_evaluation.id !== plan.evaluation_id;
  }

  get syncReady(): boolean {
    const preview = this.preview;
    return !!preview && !this.syncLoading && preview.review.every(item => !!this.resolutions[item.item_id]);
  }

  conditionOf(item: PlanItem): string {
    return item.finding ? conditionLabel(item.finding.condition) : '';
  }

  openSync(): void {
    if (this.saving || this.syncLoading || !this.plan) return;
    this.syncDialog?.nativeElement.showModal();
    this.loadPreview();
  }

  private loadPreview(): void {
    if (!this.plan) return;
    this.syncLoading = true;
    this.syncError = '';
    this.resolutions = {};
    this.preview = undefined;
    this.api.syncPreview(this.plan.id).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.syncLoading = false))
      .subscribe({ next: preview => this.preview = preview, error: (failure: PlanFailure) => this.syncError = failure.message });
  }

  closeSync(): void {
    this.syncDialog?.nativeElement.close();
  }

  decide(itemId: string, decision: SyncDecision): void {
    this.resolutions = { ...this.resolutions, [itemId]: decision };
  }

  applySync(): void {
    if (!this.syncReady || !this.plan || this.saving) return;
    this.saving = true;
    this.syncError = '';
    this.api.syncApply(this.plan.id, this.resolutions).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.saving = false))
      .subscribe({
        next: plan => { this.closeSync(); this.apply(plan, tr('DENTISTRY.PLANS.SYNC_OK')); },
        error: (failure: PlanFailure) => {
          if (failure.code === 'review_required') this.loadPreview();
          this.syncError = failure.message;
        },
      });
  }

  can(action: PlanAction): boolean {
    return !!this.plan?.allowed_actions.includes(action);
  }

  get needsReason(): boolean {
    return this.dialogKind === 'cancel-plan' || this.dialogKind === 'cancel-item';
  }

  get canSubmitDialog(): boolean {
    return !this.saving && (!this.needsReason || (this.reason.valid && !!this.reason.value.trim()));
  }

  /** Un ítem sin aceptar no se ejecuta: se muestra el motivo y, si hay proforma, el enlace para resolverlo. */
  isBlocked(item: PlanItem): boolean {
    return this.plan?.status === 'confirmed' && item.acceptance.state !== 'accepted'
      && (item.clinical_status === 'planned' || item.clinical_status === 'in_progress');
  }

  load(): void {
    this.loading = true;
    this.error = '';
    this.api.get(this.planId).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading = false))
      .subscribe({ next: plan => this.plan = plan, error: (failure: PlanFailure) => this.error = failure.message });
  }

  private apply(plan: TreatmentPlan, message: string): void {
    this.plan = plan;
    this.success = message;
  }

  run(action: 'generate-proforma' | 'revision'): void {
    if (this.saving || !this.plan) return;
    this.saving = true;
    this.error = '';
    this.success = '';
    this.api.act(this.plan.id, action).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.saving = false)).subscribe({
      next: plan => {
        if (action === 'revision') void this.router.navigate(['/pocketbiz/dentistry/treatment-plans', plan.id, 'editar']);
        else this.apply(plan, tr('DENTISTRY.PLANS.OK_PROFORMA'));
      },
      error: (failure: PlanFailure) => this.error = failure.message,
    });
  }

  openDialog(kind: DialogKind, item?: PlanItem): void {
    if (this.saving) return;
    this.dialogKind = kind;
    this.dialogItem = item;
    this.dialogError = '';
    this.reason.reset('');
    this.dialog?.nativeElement.showModal();
  }

  closeDialog(): void {
    this.dialog?.nativeElement.close();
  }

  submitDialog(): void {
    if (!this.canSubmitDialog || !this.plan) return;
    const id = this.plan.id;
    const reason = this.reason.value.trim();
    const item = this.dialogItem;
    const request = {
      'confirm': () => this.api.act(id, 'confirm'),
      'cancel-plan': () => this.api.act(id, 'cancel', reason),
      'complete-item': () => this.api.actOnItem(id, item?.id ?? '', 'complete'),
      'cancel-item': () => this.api.actOnItem(id, item?.id ?? '', 'cancel', reason),
    }[this.dialogKind]();
    this.saving = true;
    this.dialogError = '';
    this.success = '';
    this.evaluationError = '';
    request.pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.saving = false)).subscribe({
      next: plan => {
        this.closeDialog();
        this.apply(plan, tr(`DENTISTRY.PLANS.OK_${this.dialogKind.replace('-', '_').toUpperCase()}`));
      },
      error: (failure: PlanFailure) => {
        if (this.dialogKind === 'confirm' && failure.fields['evaluation_id']) {
          // Falta la evaluación de referencia: se explica junto al plan y se lleva a elegirla en el formulario.
          this.closeDialog();
          this.evaluationError = failure.fields['evaluation_id'];
          return;
        }
        this.dialogError = failure.message;
        this.load();
      },
    });
  }
}
