import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, OperatorFunction, catchError, throwError } from 'rxjs';
import { environment } from '../../../../environments/environment';
import { tr } from '../../../core/i18n/translate';
import {
  AmendInput, ClinicalSession, EvolutionPage, IneligibleItem, SessionFailure, SessionInput, SessionView,
} from '../models/clinical-session';

function firstMessage(value: unknown): string {
  return Array.isArray(value) ? String(value[0] ?? '') : typeof value === 'string' ? value : '';
}

/** Traduce un código estable del servidor; si el catálogo no lo conoce, conserva el mensaje que llegó. */
function byCode(code: string, fallback: string): string {
  if (!code) return fallback;
  const key = `DENTISTRY.SESSION.VAL_${code.toUpperCase()}`;
  const text = tr(key);
  return text === key ? fallback : text;
}

export function sessionFailure(error: unknown): SessionFailure {
  const none = { code: '', fields: {}, interventions: [], ineligible: [] };
  if (!(error instanceof HttpErrorResponse)) return { ...none, status: 0, message: tr('DENTISTRY.SESSION.ERR_GENERICO') };
  const body = (error.error ?? {}) as Record<string, unknown>;
  const code = typeof body['code'] === 'string' ? body['code'] : '';
  const detail = typeof body['detail'] === 'string' ? body['detail'] : '';
  if (error.status === 403 || error.status === 409 || error.status === 404) {
    const ineligible = Array.isArray(body['items']) ? body['items'] as IneligibleItem[] : [];
    const fallback = detail || tr(error.status === 404 ? 'DENTISTRY.SESSION.ERR_NO_ENCONTRADA' : 'DENTISTRY.SESSION.ERR_GENERICO');
    return { ...none, code, ineligible, status: error.status, message: byCode(code, fallback) };
  }
  if (error.status === 400) {
    const fields: Record<string, string> = {};
    let interventions: Record<string, string>[] = [];
    for (const [key, value] of Object.entries(body)) {
      if (key === 'interventions' && Array.isArray(value) && value.some(row => typeof row === 'object' && row !== null)) {
        interventions = (value as Record<string, unknown>[]).map(row => Object.fromEntries(
          Object.entries(row ?? {}).map(([field, message]) => [field, firstMessage(message)])));
      } else {
        fields[key] = firstMessage(value);
      }
    }
    return { ...none, fields, interventions, status: 400, message: tr('DENTISTRY.SESSION.ERR_VALIDACION') };
  }
  return { ...none, status: error.status, message: tr('DENTISTRY.SESSION.ERR_GENERICO') };
}

@Injectable({ providedIn: 'root' })
export class ClinicalSessionsApiService {
  private http = inject(HttpClient);
  private root = `${environment.apiUrl}/dentistry/`;

  private failures<T>(): OperatorFunction<T, T> {
    return catchError((error: unknown) => throwError(() => sessionFailure(error)));
  }

  private url(encounterId: string): string {
    return `${this.root}encounters/${encounterId}/clinical-session/`;
  }

  get(encounterId: string): Observable<SessionView> {
    return this.http.get<SessionView>(this.url(encounterId)).pipe(this.failures());
  }

  saveDraft(encounterId: string, input: SessionInput): Observable<ClinicalSession> {
    return this.http.put<ClinicalSession>(this.url(encounterId), input).pipe(this.failures());
  }

  discard(encounterId: string): Observable<void> {
    return this.http.delete<void>(this.url(encounterId)).pipe(this.failures());
  }

  confirm(encounterId: string): Observable<{ session: ClinicalSession; created: boolean }> {
    return this.http.post<{ session: ClinicalSession; created: boolean }>(`${this.url(encounterId)}confirm/`, {})
      .pipe(this.failures());
  }

  amend(sessionId: string, interventionId: string, input: AmendInput): Observable<ClinicalSession> {
    return this.http.post<ClinicalSession>(
      `${this.root}clinical-sessions/${sessionId}/interventions/${interventionId}/amend/`, input).pipe(this.failures());
  }

  evolution(patientId: string, page = 1): Observable<EvolutionPage> {
    const params = new HttpParams().set('page', page);
    return this.http.get<EvolutionPage>(`${this.root}patients/${patientId}/evolution/`, { params }).pipe(this.failures());
  }
}
