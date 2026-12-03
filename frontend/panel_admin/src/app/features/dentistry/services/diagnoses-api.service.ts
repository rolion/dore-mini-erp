import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, OperatorFunction, catchError, throwError } from 'rxjs';
import { environment } from '../../../../environments/environment';
import { Page } from '../../../shared/models/page';
import { Diagnosis, DiagnosisFilters, DiagnosisImportResult, DiagnosisInput } from '../models/diagnosis';
import { planFailure } from './treatment-plans-api.service';

/** Catálogo de diagnósticos por empresa; todo error sale como `PlanFailure`. */
@Injectable({ providedIn: 'root' })
export class DiagnosesApiService {
  private http = inject(HttpClient);
  private url = `${environment.apiUrl}/dentistry/diagnoses/`;

  private failures<T>(): OperatorFunction<T, T> {
    return catchError(error => throwError(() => planFailure(error)));
  }

  list(filters: DiagnosisFilters): Observable<Page<Diagnosis>> {
    let params = new HttpParams().set('page', filters.page);
    if (filters.piece !== null) params = params.set('piece', filters.piece);
    if (filters.condition) params = params.set('condition', filters.condition);
    if (filters.q.trim()) params = params.set('q', filters.q.trim());
    if (filters.pageSize) params = params.set('page_size', filters.pageSize);
    return this.http.get<Page<Diagnosis>>(this.url, { params }).pipe(this.failures());
  }

  /** Todas las entradas de una pieza (para el odontograma; pocas por pieza). */
  forPiece(piece: number): Observable<Page<Diagnosis>> {
    return this.list({ piece, condition: '', q: '', page: 1, pageSize: 100 });
  }

  create(input: DiagnosisInput): Observable<Diagnosis> {
    return this.http.post<Diagnosis>(this.url, input).pipe(this.failures());
  }

  update(id: string, input: DiagnosisInput): Observable<Diagnosis> {
    return this.http.put<Diagnosis>(`${this.url}${id}/`, input).pipe(this.failures());
  }

  remove(id: string): Observable<void> {
    return this.http.delete<void>(`${this.url}${id}/`).pipe(this.failures());
  }

  importCsv(file: File): Observable<DiagnosisImportResult> {
    const body = new FormData();
    body.append('file', file, file.name);
    return this.http.post<DiagnosisImportResult>(`${this.url}import/`, body).pipe(this.failures());
  }
}
