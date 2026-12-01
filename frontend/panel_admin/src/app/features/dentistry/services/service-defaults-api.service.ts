import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError, throwError } from 'rxjs';
import { environment } from '../../../../environments/environment';
import { PlanFailure } from '../models/treatment-plan';
import { RuleInput, ServiceDefaults } from '../models/service-defaults';
import { planFailure } from './treatment-plans-api.service';

/** Servicio predeterminado y alternativas por condición del odontograma (una configuración por empresa). */
@Injectable({ providedIn: 'root' })
export class ServiceDefaultsApiService {
  private http = inject(HttpClient);
  private url = `${environment.apiUrl}/dentistry/service-defaults/`;

  get(): Observable<ServiceDefaults> {
    return this.http.get<ServiceDefaults>(this.url).pipe(this.failures());
  }

  /** Reemplazo completo e idempotente: lo que no viene se elimina. */
  save(items: RuleInput[]): Observable<ServiceDefaults> {
    return this.http.put<ServiceDefaults>(this.url, { items }).pipe(this.failures());
  }

  private failures<T>() {
    return catchError<T, Observable<never>>(error => throwError(() => planFailure(error) as PlanFailure));
  }
}
