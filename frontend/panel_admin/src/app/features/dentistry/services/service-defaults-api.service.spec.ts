import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { PlanFailure } from '../models/treatment-plan';
import { ServiceDefaultsApiService } from './service-defaults-api.service';

describe('ServiceDefaultsApiService', () => {
  let service: ServiceDefaultsApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting()] });
    service = TestBed.inject(ServiceDefaultsApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('reads the configuration of the company', () => {
    service.get().subscribe(data => expect(data.conditions).toEqual([]));
    http.expectOne(r => r.method === 'GET' && r.url.endsWith('/dentistry/service-defaults/')).flush({ conditions: [] });
  });

  it('replaces the whole configuration with PUT', () => {
    const items = [{ condition: 'caries', default_service_id: 's1', alternative_service_ids: ['s2'] }];
    service.save(items).subscribe();
    const req = http.expectOne(r => r.method === 'PUT' && r.url.endsWith('/dentistry/service-defaults/'));
    expect(req.request.body).toEqual({ items });
    req.flush({ conditions: [] });
  });

  it('turns validation errors into per-row messages', () => {
    let failure: PlanFailure | undefined;
    service.save([]).subscribe({ error: (error: PlanFailure) => failure = error });
    http.expectOne(r => r.method === 'PUT').flush({ items: [{ condition: ['x'] }, {}, { default_service_id: ['x'] }] },
      new HttpErrorResponse({ status: 400, statusText: 'Bad' }));
    expect(failure?.items[0]['condition']).toContain('condición');
    expect(failure?.items[2]['default_service_id']).toContain('inactivo');
  });
});
