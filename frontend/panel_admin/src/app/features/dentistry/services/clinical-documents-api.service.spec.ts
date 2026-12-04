import { HttpErrorResponse, HttpEventType, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { DocumentFailure, UploadEvent } from '../models/clinical-document';
import { clinicalDocument } from '../testing/clinical-documents';
import { ClinicalDocumentsApiService, documentFailure } from './clinical-documents-api.service';

describe('ClinicalDocumentsApiService', () => {
  let service: ClinicalDocumentsApiService;
  let http: HttpTestingController;
  const file = new File(['%PDF-1.7'], 'informe.pdf', { type: 'application/pdf' });

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting()] });
    service = TestBed.inject(ClinicalDocumentsApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('lists with only the filters that were set (AC-07)', () => {
    service.list('c1', { type: 'CONSENT', studyFrom: '2026-01-01', studyTo: '', linkType: 'encounter', linkId: 'e1', page: 2, pageSize: 12 }).subscribe();
    const req = http.expectOne(r => r.url.endsWith('/dentistry/patients/c1/documents/'));
    expect(req.request.params.get('type')).toBe('CONSENT');
    expect(req.request.params.get('study_from')).toBe('2026-01-01');
    expect(req.request.params.has('study_to')).toBeFalse();
    expect(req.request.params.get('link_type')).toBe('encounter');
    expect(req.request.params.get('link_id')).toBe('e1');
    expect(req.request.params.get('page')).toBe('2');
    expect(req.request.params.get('page_size')).toBe('12');
    req.flush({ count: 0, next: null, previous: null, results: [] });

    service.list('c1', { type: '', studyFrom: '', studyTo: '', linkType: 'none', linkId: 'ignored', page: 1 }).subscribe();
    const none = http.expectOne(r => r.url.endsWith('/documents/'));
    expect(none.request.params.get('link_type')).toBe('none');
    expect(none.request.params.has('link_id')).toBeFalse();
    none.flush({ count: 0, next: null, previous: null, results: [] });
  });

  it('uploads multipart with progress and only sends a complete link (AC-01, AC-08)', () => {
    const events: UploadEvent[] = [];
    service.upload('c1', file, { title: 'Informe', study_date: '2026-11-30', description: '', doc_type: 'REPORT', link_type: 'evaluation', link_id: 'ev1' })
      .subscribe(event => events.push(event));
    const req = http.expectOne(r => r.url.endsWith('/dentistry/patients/c1/documents/'));
    const body = req.request.body as FormData;
    expect(req.request.reportProgress).toBeTrue();
    expect((body.get('file') as File).name).toBe('informe.pdf');
    expect(body.get('doc_type')).toBe('REPORT');
    expect(body.get('link_type')).toBe('evaluation');
    expect(body.get('link_id')).toBe('ev1');
    req.event({ type: HttpEventType.UploadProgress, loaded: 50, total: 100 });
    req.flush(clinicalDocument());
    expect(events[0]).toEqual({ kind: 'progress', percent: 50 });
    expect(events[1].kind).toBe('done');

    service.upload('c1', file, { title: 'x', study_date: '2026-11-30', description: '', doc_type: 'OTHER', link_type: '', link_id: '' }).subscribe();
    const unlinked = http.expectOne(r => r.url.endsWith('/documents/'));
    expect((unlinked.request.body as FormData).has('link_type')).toBeFalse();
    unlinked.flush(clinicalDocument());
  });

  it('replaces with the expected version and downloads as an authorized blob (AC-06, AC-02)', () => {
    service.replace('d1', file, { title: 'x', study_date: '2026-11-30', description: '' }, 3).subscribe();
    const req = http.expectOne(r => r.url.endsWith('/dentistry/documents/d1/versions/'));
    expect((req.request.body as FormData).get('expected_version')).toBe('3');
    req.flush(clinicalDocument());

    service.file('d1', 'v1', 'attachment').subscribe();
    const download = http.expectOne(r => r.url.endsWith('/documents/d1/versions/v1/file/'));
    expect(download.request.responseType).toBe('blob');
    expect(download.request.params.get('disposition')).toBe('attachment');
    download.flush(new Blob(['x']));
  });

  it('asks the policy once per session (AC-08)', () => {
    service.policy().subscribe();
    service.policy().subscribe();
    http.expectOne(r => r.url.endsWith('/dentistry/documents/policy/')).flush({ formats: [], max_bytes: 1 });
  });

  it('translates failures and never shows raw server text', () => {
    const fail = (status: number, error: unknown): DocumentFailure => documentFailure(new HttpErrorResponse({ status, error }));
    const invalid = fail(400, { file: ['El archivo supera el máximo de 10 MB.'], title: ['x'] });
    expect(invalid.fields['file']).toContain('JPG, PNG o PDF');
    expect(invalid.message).toBe(invalid.fields['file']);
    expect(fail(409, { code: 'version_conflict' }).message).toContain('cambió');
    expect(fail(400, { patient: ['Reactiva…'] }).message).toContain('archivado');
    expect(fail(413, null).message).toContain('tamaño');
    expect(fail(404, { code: 'file_missing' }).code).toBe('file_missing');
    expect(fail(403, new Blob()).status).toBe(403);
    expect(documentFailure(new Error('x')).status).toBe(0);
  });
});
