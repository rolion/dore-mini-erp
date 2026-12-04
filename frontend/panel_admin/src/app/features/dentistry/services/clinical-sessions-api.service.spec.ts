import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { ClinicalSessionsApiService, sessionFailure } from './clinical-sessions-api.service';

describe('ClinicalSessionsApiService', () => {
  let service: ClinicalSessionsApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting()] });
    service = TestBed.inject(ClinicalSessionsApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('uses the session, confirm, amend and evolution routes (API-01..06)', () => {
    service.get('e1').subscribe();
    http.expectOne(r => r.method === 'GET' && r.url.endsWith('/dentistry/encounters/e1/clinical-session/')).flush({});
    const input = { attended_at: '2026-12-04T10:00:00-04:00', interventions: [] };
    service.saveDraft('e1', input).subscribe();
    expect(http.expectOne(r => r.method === 'PUT' && r.url.endsWith('/encounters/e1/clinical-session/')).request.body).toEqual(input);
    service.discard('e1').subscribe();
    http.expectOne(r => r.method === 'DELETE' && r.url.endsWith('/encounters/e1/clinical-session/')).flush(null);
    service.confirm('e1').subscribe();
    http.expectOne(r => r.method === 'POST' && r.url.endsWith('/encounters/e1/clinical-session/confirm/')).flush({});
    service.amend('s1', 'i1', { reason: 'Error', notes: 'x' }).subscribe();
    expect(http.expectOne(r => r.url.endsWith('/clinical-sessions/s1/interventions/i1/amend/')).request.body)
      .toEqual({ reason: 'Error', notes: 'x' });
    service.evolution('c1', 2).subscribe();
    expect(http.expectOne(r => r.url.endsWith('/patients/c1/evolution/')).request.params.get('page')).toBe('2');
  });

  it('translates conflicts, permission and field errors', () => {
    const conflict = sessionFailure(new HttpErrorResponse({ status: 409, error: {
      code: 'item_not_eligible', detail: 'x', items: [{ item_id: 'i2', reason: 'pending', proforma_id: 'f1' }] } }));
    expect(conflict.message).toBe('Hay tratamientos que no se pueden registrar en esta sesión:');
    expect(conflict.ineligible[0].reason).toBe('pending');
    const forbidden = sessionFailure(new HttpErrorResponse({ status: 403, error: { code: 'not_practitioner', detail: 'x' } }));
    expect(forbidden.message).toContain('profesional activo con especialidad');
    const invalid = sessionFailure(new HttpErrorResponse({ status: 400, error: {
      attended_at: ['futura'], interventions: [{}, { procedure: ['Indica el procedimiento realizado.'] }] } }));
    expect(invalid.fields['attended_at']).toBe('futura');
    expect(invalid.interventions[1]['procedure']).toBe('Indica el procedimiento realizado.');
  });
});
