import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { TreatmentPlansApiService, planFailure } from './treatment-plans-api.service';

describe('TreatmentPlansApiService', () => {
  let service: TreatmentPlansApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting()] });
    service = TestBed.inject(TreatmentPlansApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('lists with only the filters that were set', () => {
    service.list({ status: 'draft', q: ' rosa ', patient: '', page: 2 }).subscribe();
    const req = http.expectOne(r => r.url.endsWith('/dentistry/treatment-plans/'));
    expect(req.request.params.get('status')).toBe('draft');
    expect(req.request.params.get('q')).toBe('rosa');
    expect(req.request.params.has('patient')).toBeFalse();
    expect(req.request.params.get('page')).toBe('2');
    req.flush({ count: 0, next: null, previous: null, results: [] });
  });

  it('posts the cancellation reason only when cancelling', () => {
    service.act('p1', 'cancel', 'Se mudó').subscribe();
    expect(http.expectOne(r => r.url.endsWith('/treatment-plans/p1/cancel/')).request.body).toEqual({ reason: 'Se mudó' });
    service.act('p1', 'confirm').subscribe();
    expect(http.expectOne(r => r.url.endsWith('/treatment-plans/p1/confirm/')).request.body).toEqual({});
    service.act('p1', 'generate-proforma').subscribe();
    http.expectOne(r => r.url.endsWith('/treatment-plans/p1/generate-proforma/')).flush({});
  });

  it('uses the item and encounter routes', () => {
    service.actOnItem('p1', 'i1', 'complete').subscribe();
    http.expectOne(r => r.url.endsWith('/treatment-plans/p1/items/i1/complete/')).flush({});
    service.registerSession('e1', 'i1', 'nota').subscribe();
    expect(http.expectOne(r => r.url.endsWith('/encounters/e1/sessions/')).request.body).toEqual({ item_id: 'i1', notes: 'nota' });
    service.encounterItems('e1').subscribe();
    http.expectOne(r => r.url.endsWith('/encounters/e1/treatment-items/')).flush({ items: [] });
  });

  it('translates stable conflict codes and keeps the acceptance reason and proforma link', () => {
    const failure = planFailure(new HttpErrorResponse({ status: 409, error: { detail: 'x', code: 'item_not_accepted', reason: 'pending', proforma_id: 'f1' } }));
    expect(failure.message).toContain('aceptado');
    expect([failure.reason, failure.proformaId, failure.status]).toEqual(['pending', 'f1', 409]);
  });

  it('maps validation errors per field and per item', () => {
    const failure = planFailure(new HttpErrorResponse({ status: 400, error: { professional_id: ['x'], items: [{}, { piece: ['x'] }] } }));
    expect(failure.fields['professional_id']).toBeTruthy();
    expect(failure.items[1]['piece']).toBeTruthy();
  });

  it('answers 403, 404 and network failures with their own message', () => {
    const messages = [403, 404, 500].map(status => planFailure(new HttpErrorResponse({ status })).message);
    expect(new Set(messages).size).toBe(3);
    expect(planFailure(new Error('x')).status).toBe(0);
  });
});
