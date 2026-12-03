import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { makePatient } from '../testing/patient-fixtures';
import { TreatmentPlanFormComponent } from './treatment-plan-form.component';

const EMPTY_PAGE = { count: 0, next: null, previous: null, results: [] };
const SERVICE = {
  id: 's1', name: 'Resina', code: '', description: '', base_price: '120.00', duration_minutes: 30,
  specialty_id: null, specialty_name: null, active: true, created_at: '', updated_at: '',
};
const ITEM = {
  id: 'i1', lineage_id: 'i0', service_id: 's1', description: 'Resina', quantity: '1.00', unit_price: '120.00', piece: 16, surfaces: ['D', 'O'],
  piece_label: '16-DO', phase: 1, planned_sessions: 2, observations: '', inherited: true, acceptance: { state: 'accepted', reason: null, proforma_id: 'f1' },
  clinical_status: 'planned', closure_reason: '', sessions_done: 0, sessions: [], payment: { collected: false }, allowed_actions: [],
};
const PLAN = {
  id: 'p2', number: 'PT-000001', version: 2, status: 'draft', customer_id: 'c-1', patient_name: 'Ana', date: '2026-12-01',
  professional: { id: 'd1', name: 'Dra. Paz' }, evaluation_id: null, notes: '', cancellation_reason: '', proforma: null,
  items: [ITEM], versions: [], allowed_actions: ['edit', 'confirm', 'cancel'],
};

describe('TreatmentPlanFormComponent', () => {
  let http: HttpTestingController;

  function create(route: { planId?: string; patientId?: string }) {
    const params = route.planId ? { planId: route.planId } : {};
    const query = route.patientId ? { patientId: route.patientId } : {};
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(), provideHttpClientTesting(), provideRouter([]), ...provideTestTranslations(),
        { provide: ActivatedRoute, useValue: { snapshot: { paramMap: convertToParamMap(params), queryParamMap: convertToParamMap(query) } } },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(TreatmentPlanFormComponent);
    fixture.detectChanges();
    http.expectOne(req => req.url.endsWith('/services/')).flush({ ...EMPTY_PAGE, count: 1, results: [SERVICE] });
    http.expectOne(req => req.url.includes('/professionals/')).flush({ ...EMPTY_PAGE, count: 1, results: [{ id: 'd1', name: 'Dra. Paz' }] });
    return fixture;
  }

  function newPlan(active = true) {
    const fixture = create({ patientId: 'c-1' });
    http.expectOne(req => req.url.endsWith('/patients/c-1/')).flush(makePatient({ active }));
    http.expectOne(req => req.url.endsWith('/patients/c-1/evaluations/')).flush(EMPTY_PAGE);
    fixture.detectChanges();
    return fixture;
  }

  afterEach(() => http.verify());

  it('offers only the surfaces valid for the piece and drops the ones that no longer apply (INV-03)', () => {
    const component = newPlan().componentInstance;
    expect(component.surfacesFor(0)).toEqual([]);
    component.items.at(0).patchValue({ piece: 11 });
    expect(component.surfacesFor(0)).toEqual(['M', 'D', 'V', 'I', 'P']);
    component.toggleSurface(0, 'I');
    component.items.at(0).patchValue({ piece: 36 });
    component.pieceChanged(0);
    expect(component.surfacesFor(0)).toEqual(['M', 'D', 'V', 'O', 'L']);
    expect(component.items.at(0).get('surfaces')?.value).toEqual([]);
  });

  it('sends the plan to the patient endpoint with piece, phase and sessions, and no customer id (AC-01)', () => {
    const fixture = newPlan();
    const component = fixture.componentInstance;
    const navigate = spyOn(TestBed.inject(Router), 'navigate').and.resolveTo(true);
    component.form.patchValue({ professional_id: 'd1' });
    component.items.at(0).patchValue({ service_id: 's1', piece: 16, phase: 2, planned_sessions: 3 });
    component.toggleSurface(0, 'O');
    component.addItem();
    component.items.at(1).patchValue({ service_id: 's1' });
    component.submit();
    component.submit(); // doble envío: la segunda llamada se ignora
    const req = http.expectOne(r => r.method === 'POST' && r.url.endsWith('/patients/c-1/treatment-plans/'));
    expect(req.request.body.professional_id).toBe('d1');
    expect(req.request.body.customer_id).toBeUndefined();
    expect(req.request.body.items[0]).toEqual(jasmine.objectContaining({ piece: 16, surfaces: ['O'], phase: 2, planned_sessions: 3 }));
    expect(req.request.body.items[1].piece).toBeNull();
    req.flush({ ...PLAN, id: 'p9' }, { status: 201, statusText: 'Created' });
    expect(navigate).toHaveBeenCalledWith(['/pocketbiz/dentistry/treatment-plans', 'p9']);
  });

  it('requires the responsible professional and keeps the data when the server rejects it (UI-02)', () => {
    const component = newPlan().componentInstance;
    component.items.at(0).patchValue({ service_id: 's1' });
    component.submit();
    http.expectNone(r => r.method === 'POST');
    component.form.patchValue({ professional_id: 'd1' });
    component.items.at(0).patchValue({ piece: 99 });
    component.form.markAsDirty();
    component.submit();
    http.expectOne(r => r.method === 'POST').flush({ items: [{ piece: ['x'] }] }, { status: 400, statusText: 'Bad' });
    expect(component.itemErrors[0]['piece']).toBeTruthy();
    expect(component.saving).toBeFalse();
    expect(component.items.at(0).get('piece')?.value).toBe(99);
    expect(component.hasUnsavedChanges()).toBeTrue();
  });

  it('blocks an archived patient', () => {
    const component = newPlan(false).componentInstance;
    expect(component.readOnly).toBeTrue();
    component.submit();
    http.expectNone(r => r.method === 'POST');
  });

  it('locks the items inherited from the previous version in a revision and still sends them back (INV-04)', () => {
    const fixture = create({ planId: 'p2' });
    http.expectOne(r => r.url.endsWith('/treatment-plans/p2/')).flush(PLAN);
    http.expectOne(r => r.url.endsWith('/patients/c-1/evaluations/')).flush(EMPTY_PAGE);
    fixture.detectChanges();
    const component = fixture.componentInstance;
    expect(component.isLocked(0)).toBeTrue();
    expect(component.items.at(0).disabled).toBeTrue();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Heredado de la versión anterior');
    component.addItem();
    component.items.at(1).patchValue({ service_id: 's1' });
    component.form.markAsDirty();
    component.submit();
    const req = http.expectOne(r => r.method === 'PUT' && r.url.endsWith('/treatment-plans/p2/'));
    expect(req.request.body.items[0]).toEqual(jasmine.objectContaining({ id: 'i1', piece: 16, surfaces: ['D', 'O'] }));
    expect(req.request.body.items[1].id).toBeUndefined();
    req.flush(PLAN);
  });

  it('refuses to edit a plan that is not a draft', () => {
    const fixture = create({ planId: 'p2' });
    http.expectOne(r => r.url.endsWith('/treatment-plans/p2/')).flush({ ...PLAN, status: 'confirmed', allowed_actions: ['revision'] });
    http.expectOne(r => r.url.endsWith('/patients/c-1/evaluations/')).flush(EMPTY_PAGE);
    fixture.detectChanges();
    expect(fixture.componentInstance.readOnly).toBeTrue();
  });
});
