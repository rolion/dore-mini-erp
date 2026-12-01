import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { PlanItem, TreatmentPlan } from '../models/treatment-plan';
import { TreatmentPlanDetailComponent } from './treatment-plan-detail.component';

function item(over: Partial<PlanItem>): PlanItem {
  return {
    id: 'i1', lineage_id: 'i1', service_id: 's1', description: 'Resina', quantity: '1.00', unit_price: '120.00', piece: 16, surfaces: ['D', 'O'],
    piece_label: '16-DO', phase: 1, planned_sessions: 1, observations: '', inherited: false,
    acceptance: { state: 'accepted', reason: null, proforma_id: 'f1' }, clinical_status: 'planned', closure_reason: '', sessions_done: 0,
    sessions: [], payment: { collected: false }, allowed_actions: ['cancel'], ...over,
  };
}

function plan(over: Partial<TreatmentPlan> = {}): TreatmentPlan {
  return {
    id: 'p1', number: 'PT-000001', version: 1, status: 'confirmed', customer_id: 'c1', patient_name: 'Rosa Pérez', date: '2026-12-01',
    professional: { id: 'd1', name: 'Dra. Paz' }, evaluation_id: null, notes: '', cancellation_reason: '',
    proforma: { number: 'ODO-000001', id: 'f1', status: 'presented' },
    items: [
      item({ id: 'i1', phase: 1 }),
      item({ id: 'i2', phase: 2, description: 'Endodoncia', piece: 26, piece_label: '26', planned_sessions: 3, sessions_done: 2, clinical_status: 'in_progress',
        acceptance: { state: 'pending', reason: 'pending', proforma_id: 'f1' }, payment: { collected: true }, allowed_actions: ['cancel', 'complete'],
        sessions: [{ id: 's1', encounter_id: 'e1', appointment_id: 'a1', performed_on: '2026-12-02', notes: 'Conducto', created_by_name: 'x' }] }),
    ],
    versions: [{ id: 'p1', version: 1, status: 'confirmed' }], allowed_actions: ['cancel', 'revision'], ...over,
  };
}

describe('TreatmentPlanDetailComponent', () => {
  let http: HttpTestingController;

  function create(value: TreatmentPlan = plan()) {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([]), ...provideTestTranslations(),
        { provide: ActivatedRoute, useValue: { snapshot: { paramMap: convertToParamMap({ planId: 'p1' }) } } }],
    });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(TreatmentPlanDetailComponent);
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/treatment-plans/p1/')).flush(value);
    fixture.detectChanges();
    return fixture;
  }

  afterEach(() => http.verify());

  it('groups by phase and shows acceptance, clinical progress and payment in separate columns (AC-04)', () => {
    const fixture = create();
    const element = fixture.nativeElement as HTMLElement;
    expect(Array.from(element.querySelectorAll('th')).map(h => h.textContent?.trim())).toEqual(jasmine.arrayContaining(
      ['Aceptación', 'Avance clínico', 'Cobro', 'Fase 1', 'Fase 2']));
    const rows = element.querySelectorAll('tbody tr:not(.table-light)');
    expect(rows.length).toBe(2);
    expect(rows[0].textContent).toContain('Aceptado');
    expect(rows[1].textContent).toContain('Pendiente');
    expect(rows[1].textContent).toContain('En curso');
    expect(rows[1].textContent).toContain('2 de 3');
    expect(rows[1].textContent).toContain('Con movimiento');
    expect(element.querySelector('a[href="/pocketbiz/dentistry/appointments/a1"]')).not.toBeNull();
    expect(element.querySelector('a[href="/pocketbiz/receivables/dental/ODO-000001"]')).not.toBeNull();
  });

  it('explains a pending item and links to the proforma to resolve it (UI-03)', () => {
    const element = create().nativeElement as HTMLElement;
    const second = element.querySelectorAll('tbody tr:not(.table-light)')[1];
    expect(second.textContent).toContain('Pendiente de aceptación');
    expect(second.querySelector('a[href="/pocketbiz/dentistry/proformas/f1"]')?.textContent).toContain('Resolver aceptación');
    expect(element.querySelectorAll('tbody tr:not(.table-light)')[0].textContent).not.toContain('Resolver aceptación');
  });

  it('offers only the actions the server allows', () => {
    const element = create().nativeElement as HTMLElement;
    const text = element.textContent ?? '';
    expect(text).toContain('Crear revisión');
    expect(text).toContain('Cancelar plan');
    expect(text).not.toContain('Confirmar plan');
    expect(text).not.toContain('Generar proforma');
    expect(text).toContain('Completar');
  });

  it('completes an item when the dialog form is submitted from the DOM, without a native page submit', () => {
    const fixture = create();
    const component = fixture.componentInstance;
    const dialog = fixture.nativeElement.querySelector('dialog') as HTMLDialogElement;
    spyOn(dialog, 'showModal');
    spyOn(dialog, 'close');
    component.openDialog('complete-item', component.plan?.items[1]);
    fixture.detectChanges();
    const event = new Event('submit', { cancelable: true });
    (dialog.querySelector('form') as HTMLFormElement).dispatchEvent(event);
    expect(event.defaultPrevented).toBeTrue();
    const req = http.expectOne(r => r.method === 'POST' && r.url.endsWith('/treatment-plans/p1/items/i2/complete/'));
    req.flush(plan({ items: [item({ id: 'i1' }), item({ id: 'i2', clinical_status: 'completed', allowed_actions: [] })] }));
    expect(component.plan?.items[1].clinical_status).toBe('completed');
  });

  it('cancels an item only with a reason and refreshes the plan from the server response (AC-08)', () => {
    const fixture = create();
    const component = fixture.componentInstance;
    const dialog = fixture.nativeElement.querySelector('dialog') as HTMLDialogElement;
    spyOn(dialog, 'showModal');
    spyOn(dialog, 'close');
    component.openDialog('cancel-item', component.plan?.items[1]);
    expect(component.canSubmitDialog).toBeFalse();
    component.submitDialog();
    http.expectNone(r => r.method === 'POST');
    component.reason.setValue('El paciente desiste');
    component.submitDialog();
    component.submitDialog(); // doble envío
    const req = http.expectOne(r => r.method === 'POST' && r.url.endsWith('/treatment-plans/p1/items/i2/cancel/'));
    expect(req.request.body).toEqual({ reason: 'El paciente desiste' });
    req.flush(plan({ items: [item({ id: 'i1' }), item({ id: 'i2', clinical_status: 'cancelled', allowed_actions: [] })] }));
    fixture.detectChanges();
    expect(component.plan?.items[1].clinical_status).toBe('cancelled');
    expect(component.success).toContain('cancelado');
  });

  it('opens the draft of a revision for editing', () => {
    const fixture = create();
    const navigate = spyOn(TestBed.inject(Router), 'navigate').and.resolveTo(true);
    fixture.componentInstance.run('revision');
    http.expectOne(r => r.url.endsWith('/treatment-plans/p1/revision/')).flush(plan({ id: 'p2', version: 2, status: 'draft' }));
    expect(navigate).toHaveBeenCalledWith(['/pocketbiz/dentistry/treatment-plans', 'p2', 'editar']);
  });

  it('shows the server message and reloads when an action conflicts', () => {
    const fixture = create();
    fixture.componentInstance.run('generate-proforma');
    http.expectOne(r => r.url.endsWith('/generate-proforma/')).flush({ detail: 'x', code: 'nothing_to_generate' }, { status: 409, statusText: 'Conflict' });
    expect(fixture.componentInstance.error).toContain('pendientes');
  });

  it('shows an error with retry when loading fails and a notice for cancelled plans', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([]), ...provideTestTranslations(),
        { provide: ActivatedRoute, useValue: { snapshot: { paramMap: convertToParamMap({ planId: 'p1' }) } } }],
    });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(TreatmentPlanDetailComponent);
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/treatment-plans/p1/')).flush({}, { status: 404, statusText: 'x' });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('[role="alert"]')).not.toBeNull();
    fixture.componentInstance.load();
    http.expectOne(r => r.url.endsWith('/treatment-plans/p1/')).flush(plan({ status: 'cancelled', cancellation_reason: 'Se mudó', allowed_actions: [] }));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Se mudó');
  });
});
