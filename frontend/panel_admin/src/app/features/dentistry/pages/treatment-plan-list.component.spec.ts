import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { TreatmentPlanListComponent } from './treatment-plan-list.component';

const row = { id: 'p1', number: 'PT-000001', version: 2, status: 'confirmed', customer_id: 'c1', patient_name: 'Rosa Pérez', date: '2026-12-01',
  professional: { id: 'd1', name: 'Dra. Paz' }, items_count: 3, accepted_count: 1, proforma_number: 'ODO-000001' };

describe('TreatmentPlanListComponent', () => {
  let http: HttpTestingController;

  function create() {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(TreatmentPlanListComponent);
    fixture.detectChanges();
    return fixture;
  }

  afterEach(() => http.verify());

  it('lists plans with state and accepted items, linking to the detail (UI-01)', () => {
    const fixture = create();
    http.expectOne(r => r.url.endsWith('/dentistry/treatment-plans/')).flush({ count: 1, next: null, previous: null, results: [row] });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('PT-000001');
    expect(element.textContent).toContain('1 de 3 aceptados');
    expect(element.querySelector('a[href="/pocketbiz/dentistry/treatment-plans/p1"]')).not.toBeNull();
  });

  it('shows the empty state, and a different one when filters are set', () => {
    const fixture = create();
    http.expectOne(r => r.url.endsWith('/dentistry/treatment-plans/')).flush({ count: 0, next: null, previous: null, results: [] });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Aún no hay planes');
    fixture.componentInstance.filters.patchValue({ q: 'zzz' });
    expect(fixture.componentInstance.hasFilters).toBeTrue();
  });

  it('filters by status and text, and can retry after an error', () => {
    const fixture = create();
    http.expectOne(r => r.url.endsWith('/dentistry/treatment-plans/')).flush('x', { status: 500, statusText: 'err' });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelector('[role="alert"]')).not.toBeNull();
    fixture.componentInstance.filters.patchValue({ status: 'draft', q: 'rosa' });
    fixture.componentInstance.search();
    const req = http.expectOne(r => r.url.endsWith('/dentistry/treatment-plans/'));
    expect([req.request.params.get('status'), req.request.params.get('q')]).toEqual(['draft', 'rosa']);
    req.flush({ count: 0, next: null, previous: null, results: [] });
  });
});
