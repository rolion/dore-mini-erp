import { Component, DestroyRef, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { tr } from '../../../core/i18n/translate';
import { PLAN_STATUSES, PlanStatus, PlanSummary, planStatusLabel, planTone } from '../models/treatment-plan';
import { TreatmentPlansApiService, planFailure } from '../services/treatment-plans-api.service';

const PAGE_SIZE = 10;

/** Odontología → Planes de tratamiento: listado de solo lectura con filtros (un renglón por plan, su versión más reciente). */
@Component({
  selector: 'app-treatment-plan-list',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe],
  templateUrl: './treatment-plan-list.component.html',
  styleUrl: './treatment-plan-list.component.scss',
})
export class TreatmentPlanListComponent implements OnInit {
  private api = inject(TreatmentPlansApiService);
  private destroyRef = inject(DestroyRef);
  private fb = inject(FormBuilder).nonNullable;
  private router = inject(Router);
  private route = inject(ActivatedRoute);

  readonly statuses = PLAN_STATUSES;
  readonly statusLabel = planStatusLabel;
  readonly tone = planTone;
  readonly filters = this.fb.group({ status: '', q: '' });

  rows: PlanSummary[] = [];
  count = 0;
  page = 1;
  loading = false;
  error = '';
  private requestId = 0;

  ngOnInit(): void {
    const query = this.route.snapshot.queryParamMap;
    this.filters.patchValue({ status: query.get('status') ?? '', q: query.get('q') ?? '' });
    this.search(Math.max(1, Number(query.get('page')) || 1));
  }

  get hasFilters(): boolean {
    const raw = this.filters.getRawValue();
    return !!(raw.status || raw.q.trim());
  }

  get pages(): number {
    return Math.max(1, Math.ceil(this.count / PAGE_SIZE));
  }

  search(page = 1): void {
    this.page = page;
    const raw = this.filters.getRawValue();
    void this.router.navigate([], {
      relativeTo: this.route, replaceUrl: true,
      queryParams: { page: page > 1 ? page : null, status: raw.status || null, q: raw.q.trim() || null },
    });
    const requestId = ++this.requestId;
    this.loading = true;
    this.error = '';
    this.api.list({ status: raw.status as PlanStatus | '', q: raw.q, patient: '', page }).pipe(
      takeUntilDestroyed(this.destroyRef),
      finalize(() => { if (requestId === this.requestId) this.loading = false; }),
    ).subscribe({
      next: result => { if (requestId === this.requestId) { this.rows = result.results; this.count = result.count; } },
      error: failure => {
        if (requestId !== this.requestId) return;
        const parsed = planFailure(failure);
        if (parsed.status === 404 && page > 1) this.search(1);
        else this.error = parsed.status === 0 || parsed.status >= 500 ? tr('DENTISTRY.PLANS.ERR_CARGAR_LISTA') : parsed.message;
      },
    });
  }

  clear(): void {
    this.filters.reset({ status: '', q: '' });
    this.search();
  }
}
