import { Component, DestroyRef, ElementRef, OnInit, ViewChild, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { tr } from '../../../core/i18n/translate';
import {
  PlanAction, PlanFailure, PlanItem, REASON_MAX, TreatmentPlan, acceptanceLabel, acceptanceTone, clinicalLabel, clinicalTone,
  groupByPhase, planStatusLabel, planTone, reasonLabel,
} from '../models/treatment-plan';
import { TreatmentPlansApiService } from '../services/treatment-plans-api.service';

type DialogKind = 'confirm' | 'cancel-plan' | 'complete-item' | 'cancel-item';

/** Detalle del plan: ítems agrupados por fase con aceptación, avance clínico y cobro en columnas separadas. */
@Component({
  selector: 'app-treatment-plan-detail',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe],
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

  readonly statusLabel = planStatusLabel;
  readonly tone = planTone;
  readonly clinicalLabel = clinicalLabel;
  readonly clinicalTone = clinicalTone;
  readonly acceptanceLabel = acceptanceLabel;
  readonly acceptanceTone = acceptanceTone;
  readonly reasonLabel = reasonLabel;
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

  ngOnInit(): void {
    this.load();
  }

  get planId(): string {
    return this.route.snapshot.paramMap.get('planId') ?? '';
  }

  get groups() {
    return this.plan ? groupByPhase(this.plan.items) : [];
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
    request.pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.saving = false)).subscribe({
      next: plan => {
        this.closeDialog();
        this.apply(plan, tr(`DENTISTRY.PLANS.OK_${this.dialogKind.replace('-', '_').toUpperCase()}`));
      },
      error: (failure: PlanFailure) => { this.dialogError = failure.message; this.load(); },
    });
  }
}
