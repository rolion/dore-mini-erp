import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, OperatorFunction, catchError, throwError } from 'rxjs';
import { environment } from '../../../../environments/environment';
import { tr } from '../../../core/i18n/translate';
import { Page } from '../../../shared/models/page';
import {
  AcceptanceReason, EncounterPlanItem, ItemAction, PlanAction, PlanFailure, PlanFilters, PlanInput, PlanSummary,
  Suggestions, SyncDecision, SyncPreview, TreatmentPlan,
} from '../models/treatment-plan';

function firstMessage(value: unknown): string {
  return Array.isArray(value) ? String(value[0] ?? '') : typeof value === 'string' ? value : '';
}

const FIELD_ERRORS = ['piece', 'surfaces', 'service_id', 'phase', 'quantity', 'planned_sessions', 'professional_id',
  'evaluation_id', 'id', 'observations', 'notes', 'items', 'reason', 'date', 'detail', 'finding_id', 'resolutions',
  'condition', 'default_service_id', 'alternative_service_ids', 'diagnosis'];

function fieldMessage(field: string, value: unknown): string {
  if (!FIELD_ERRORS.includes(field)) return firstMessage(value);
  const key = `DENTISTRY.PLANS.E_${field.toUpperCase()}`;
  const text = tr(key);
  return text === key ? firstMessage(value) : text;
}

/** Traduce un código estable del servidor; si el catálogo no lo conoce, conserva el mensaje que llegó. */
function byCode(code: string, fallback: string): string {
  if (!code) return fallback;
  const key = `DENTISTRY.PLANS.VAL_${code.toUpperCase()}`;
  const text = tr(key);
  return text === key ? fallback : text;
}

function isFailure(error: unknown): error is PlanFailure {
  return typeof error === 'object' && error !== null && 'fields' in error && 'proformaId' in error;
}

export function planFailure(error: unknown): PlanFailure {
  if (isFailure(error)) return error;
  const none = { code: '', reason: null, proformaId: null, fields: {}, items: [] };
  if (!(error instanceof HttpErrorResponse)) return { ...none, message: tr('DENTISTRY.PLANS.ERR_GENERICO'), status: 0 };
  const body = (error.error ?? {}) as Record<string, unknown>;
  const code = typeof body['code'] === 'string' ? body['code'] : '';
  if (error.status === 409) {
    const detail = typeof body['detail'] === 'string' ? body['detail'] : tr('DENTISTRY.PLANS.ERR_ESTADO');
    return {
      ...none, code, status: 409, message: byCode(code, detail),
      reason: (typeof body['reason'] === 'string' ? body['reason'] : null) as AcceptanceReason | null,
      proformaId: typeof body['proforma_id'] === 'string' ? body['proforma_id'] : null,
    };
  }
  if (error.status === 400) {
    const fields: Record<string, string> = {};
    let items: Record<string, string>[] = [];
    for (const [key, value] of Object.entries(body)) {
      if (key === 'items' && Array.isArray(value) && value.some(row => typeof row === 'object' && row !== null && !Array.isArray(row))) {
        items = (value as Record<string, unknown>[]).map(row => {
          const out: Record<string, string> = {};
          for (const [field, message] of Object.entries(row ?? {})) out[field] = fieldMessage(field, message);
          return out;
        });
      } else fields[key] = fieldMessage(key, value);
    }
    return { ...none, message: tr('DENTISTRY.PLANS.ERR_REVISA'), status: 400, fields, items };
  }
  if (error.status === 403) return { ...none, message: tr('DENTISTRY.PLANS.ERR_PERMISO'), status: 403, code };
  if (error.status === 404) return { ...none, message: tr('DENTISTRY.PLANS.ERR_NO_ENCONTRADO'), status: 404 };
  return { ...none, message: tr('DENTISTRY.PLANS.ERR_GENERICO'), status: error.status };
}

@Injectable({ providedIn: 'root' })
export class TreatmentPlansApiService {
  private http = inject(HttpClient);
  private root = `${environment.apiUrl}/dentistry/`;

  /** Todo error HTTP sale ya traducido a `PlanFailure`. */
  private failures<T>(): OperatorFunction<T, T> {
    return catchError(error => throwError(() => planFailure(error)));
  }

  list(filters: PlanFilters): Observable<Page<PlanSummary>> {
    let params = new HttpParams().set('page', filters.page);
    if (filters.status) params = params.set('status', filters.status);
    if (filters.q.trim()) params = params.set('q', filters.q.trim());
    if (filters.patient) params = params.set('patient', filters.patient);
    return this.http.get<Page<PlanSummary>>(`${this.root}treatment-plans/`, { params }).pipe(this.failures());
  }

  forPatient(customerId: string): Observable<Page<PlanSummary>> {
    return this.http.get<Page<PlanSummary>>(`${this.root}patients/${customerId}/treatment-plans/`,
      { params: new HttpParams().set('page_size', 100) }).pipe(this.failures());
  }

  get(id: string): Observable<TreatmentPlan> {
    return this.http.get<TreatmentPlan>(`${this.root}treatment-plans/${id}/`).pipe(this.failures());
  }

  create(customerId: string, input: PlanInput): Observable<TreatmentPlan> {
    return this.http.post<TreatmentPlan>(`${this.root}patients/${customerId}/treatment-plans/`, input).pipe(this.failures());
  }

  update(id: string, input: PlanInput): Observable<TreatmentPlan> {
    return this.http.put<TreatmentPlan>(`${this.root}treatment-plans/${id}/`, input).pipe(this.failures());
  }

  act(id: string, action: Exclude<PlanAction, 'edit'>, reason = ''): Observable<TreatmentPlan> {
    return this.http.post<TreatmentPlan>(`${this.root}treatment-plans/${id}/${action}/`, action === 'cancel' ? { reason } : {}).pipe(this.failures());
  }

  actOnItem(planId: string, itemId: string, action: ItemAction, reason = ''): Observable<TreatmentPlan> {
    return this.http.post<TreatmentPlan>(`${this.root}treatment-plans/${planId}/items/${itemId}/${action}/`,
      action === 'cancel' ? { reason } : {}).pipe(this.failures());
  }

  /** Sugerencias de ítems desde una evaluación confirmada (solo lectura; el servidor revalida al guardar). */
  suggestions(customerId: string, evaluationId: string): Observable<Suggestions> {
    return this.http.get<Suggestions>(`${this.root}patients/${customerId}/treatment-plans/suggestions/`,
      { params: new HttpParams().set('evaluation_id', evaluationId) }).pipe(this.failures());
  }

  syncPreview(planId: string, evaluationId = ''): Observable<SyncPreview> {
    const params = evaluationId ? new HttpParams().set('evaluation_id', evaluationId) : new HttpParams();
    return this.http.get<SyncPreview>(`${this.root}treatment-plans/${planId}/evaluation-sync/`, { params }).pipe(this.failures());
  }

  syncApply(planId: string, resolutions: Record<string, SyncDecision>, evaluationId = ''): Observable<TreatmentPlan> {
    return this.http.post<TreatmentPlan>(`${this.root}treatment-plans/${planId}/evaluation-sync/`,
      { evaluation_id: evaluationId || null, resolutions }).pipe(this.failures());
  }

  encounterItems(encounterId: string): Observable<{ items: EncounterPlanItem[] }> {
    return this.http.get<{ items: EncounterPlanItem[] }>(`${this.root}encounters/${encounterId}/treatment-items/`).pipe(this.failures());
  }

  registerSession(encounterId: string, itemId: string, notes: string): Observable<{ id: string; created: boolean }> {
    return this.http.post<{ id: string; created: boolean }>(`${this.root}encounters/${encounterId}/sessions/`,
      { item_id: itemId, notes }).pipe(this.failures());
  }
}
