import { HttpClient, HttpErrorResponse, HttpEvent, HttpEventType, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, OperatorFunction, catchError, filter, map, shareReplay, throwError } from 'rxjs';
import { environment } from '../../../../environments/environment';
import { tr } from '../../../core/i18n/translate';
import { Page } from '../../../shared/models/page';
import {
  ClinicalDocument, DocumentFailure, DocumentFilters, DocumentLink, DocumentMetadata, FilePolicy, NewDocument,
  UploadEvent,
} from '../models/clinical-document';

const FIELDS = ['file', 'title', 'study_date', 'description', 'doc_type', 'link', 'expected_version'];

function fieldMessage(field: string): string {
  return tr(`DENTISTRY.DOCUMENTS.E_${field.toUpperCase()}`);
}

/** Todo error HTTP de documentos sale traducido; los mensajes del servidor no se muestran sin traducir. */
export function documentFailure(error: unknown): DocumentFailure {
  const none = { code: '', fields: {} as Record<string, string> };
  if (!(error instanceof HttpErrorResponse)) return { ...none, status: 0, message: tr('DENTISTRY.DOCUMENTS.ERR_GENERICO') };
  const body = (error.error && typeof error.error === 'object' && !(error.error instanceof Blob) ? error.error : {}) as Record<string, unknown>;
  const code = typeof body['code'] === 'string' ? body['code'] : '';
  if (error.status === 400) {
    const fields: Record<string, string> = {};
    if ('patient' in body) return { ...none, status: 400, code: 'patient_archived', message: tr('DENTISTRY.DOCUMENTS.ERR_ARCHIVADO') };
    for (const key of Object.keys(body)) fields[key] = FIELDS.includes(key) ? fieldMessage(key) : tr('DENTISTRY.DOCUMENTS.ERR_REVISA');
    return { ...none, status: 400, message: fields['file'] ?? tr('DENTISTRY.DOCUMENTS.ERR_REVISA'), fields };
  }
  if (error.status === 409) {
    const message = code === 'version_conflict' ? tr('DENTISTRY.DOCUMENTS.ERR_VERSION') : tr('DENTISTRY.DOCUMENTS.ERR_GENERICO');
    return { ...none, status: 409, code, message };
  }
  if (error.status === 413) return { ...none, status: 413, message: tr('DENTISTRY.DOCUMENTS.ERR_413') };
  if (error.status === 403) return { ...none, status: 403, code, message: tr('DENTISTRY.DOCUMENTS.ERR_PERMISO') };
  if (error.status === 404) return { ...none, status: 404, code, message: tr('DENTISTRY.DOCUMENTS.ERR_NO_ENCONTRADO') };
  return { ...none, status: error.status, message: tr('DENTISTRY.DOCUMENTS.ERR_GENERICO') };
}

function uploadEvents(): OperatorFunction<HttpEvent<ClinicalDocument>, UploadEvent> {
  return source => source.pipe(
    filter(event => event.type === HttpEventType.UploadProgress || event.type === HttpEventType.Response),
    map(event => {
      if (event.type === HttpEventType.UploadProgress) {
        return { kind: 'progress', percent: event.total ? Math.round((100 * event.loaded) / event.total) : 0 } as UploadEvent;
      }
      return { kind: 'done', document: (event as { body: ClinicalDocument }).body } as UploadEvent;
    }),
  );
}

@Injectable({ providedIn: 'root' })
export class ClinicalDocumentsApiService {
  private http = inject(HttpClient);
  private root = `${environment.apiUrl}/dentistry/`;
  private policy$: Observable<FilePolicy> | null = null;

  private failures<T>(): OperatorFunction<T, T> {
    return catchError(error => throwError(() => documentFailure(error)));
  }

  /** Formatos y tamaño máximo vigentes (se piden una vez por sesión). */
  policy(): Observable<FilePolicy> {
    this.policy$ ??= this.http.get<FilePolicy>(`${this.root}documents/policy/`).pipe(this.failures(), shareReplay({ bufferSize: 1, refCount: false }));
    return this.policy$;
  }

  list(customerId: string, filters: DocumentFilters): Observable<Page<ClinicalDocument>> {
    let params = new HttpParams().set('page', filters.page);
    if (filters.pageSize) params = params.set('page_size', filters.pageSize);
    if (filters.type) params = params.set('type', filters.type);
    if (filters.studyFrom) params = params.set('study_from', filters.studyFrom);
    if (filters.studyTo) params = params.set('study_to', filters.studyTo);
    if (filters.linkType) params = params.set('link_type', filters.linkType);
    if (filters.linkType && filters.linkType !== 'none' && filters.linkId) params = params.set('link_id', filters.linkId);
    return this.http.get<Page<ClinicalDocument>>(`${this.root}patients/${customerId}/documents/`, { params }).pipe(this.failures());
  }

  links(customerId: string): Observable<DocumentLink[]> {
    return this.http.get<DocumentLink[]>(`${this.root}patients/${customerId}/documents/links/`).pipe(this.failures());
  }

  get(documentId: string): Observable<ClinicalDocument> {
    return this.http.get<ClinicalDocument>(`${this.root}documents/${documentId}/`).pipe(this.failures());
  }

  upload(customerId: string, file: File, input: NewDocument): Observable<UploadEvent> {
    const body = this.form(file, input);
    body.append('doc_type', input.doc_type);
    if (input.link_type && input.link_id) {
      body.append('link_type', input.link_type);
      body.append('link_id', input.link_id);
    }
    return this.http.post<ClinicalDocument>(`${this.root}patients/${customerId}/documents/`, body,
      { reportProgress: true, observe: 'events' }).pipe(uploadEvents(), this.failures());
  }

  replace(documentId: string, file: File, input: DocumentMetadata, expectedVersion: number): Observable<UploadEvent> {
    const body = this.form(file, input);
    body.append('expected_version', String(expectedVersion));
    return this.http.post<ClinicalDocument>(`${this.root}documents/${documentId}/versions/`, body,
      { reportProgress: true, observe: 'events' }).pipe(uploadEvents(), this.failures());
  }

  /** Bytes de una versión por la API autenticada (nunca una URL pública). */
  file(documentId: string, versionId: string, disposition: 'inline' | 'attachment' = 'inline'): Observable<Blob> {
    return this.http.get(`${this.root}documents/${documentId}/versions/${versionId}/file/`,
      { params: new HttpParams().set('disposition', disposition), responseType: 'blob' }).pipe(this.failures());
  }

  private form(file: File, input: DocumentMetadata): FormData {
    const body = new FormData();
    body.append('file', file, file.name);
    body.append('title', input.title);
    body.append('study_date', input.study_date);
    body.append('description', input.description);
    return body;
  }
}
