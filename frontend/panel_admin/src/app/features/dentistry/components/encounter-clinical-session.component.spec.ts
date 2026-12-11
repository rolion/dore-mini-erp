import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { ClinicalSession, SessionView } from '../models/clinical-session';
import { EncounterPlanItem } from '../models/treatment-plan';
import { EncounterClinicalSessionComponent } from './encounter-clinical-session.component';

const ACCEPTED: EncounterPlanItem = { plan_id: 'p1', plan_number: 'PT-000001', item_id: 'i1', description: 'Resina',
  piece_label: '11-V', phase: 1, planned_sessions: 3, sessions_done: 0, acceptance: { state: 'accepted', reason: null, proforma_id: 'f1' },
  registered_here: false, in_draft: false, lineage_id: 'l1', piece: 11, surfaces: ['V'], valid_surfaces: ['M', 'D', 'V', 'I', 'P'] };
const STARTED: EncounterPlanItem = { ...ACCEPTED, item_id: 'i3', lineage_id: 'l3', description: 'Corona', piece: 24, piece_label: '24',
  surfaces: [], valid_surfaces: ['M', 'D', 'V', 'O', 'P'], sessions_done: 1 };
const PENDING: EncounterPlanItem = { ...ACCEPTED, item_id: 'i2', lineage_id: 'l2', description: 'Endodoncia', piece: 26, piece_label: '26',
  acceptance: { state: 'pending', reason: 'pending', proforma_id: 'f1' } };

function view(extra: Partial<SessionView> = {}): SessionView {
  return { session: null, can_write: true, write_block_reason: null, practitioner: { id: 'd1', name: 'Dra. Paz' },
    encounter_status: 'in_progress', ...extra };
}

function session(status: 'draft' | 'confirmed'): ClinicalSession {
  return { id: 's1', encounter_id: 'e1', appointment_id: 'a1', status, attended_at: '2026-12-04T10:00:00-04:00',
    professional: status === 'confirmed' ? { id: 'd1', name: 'Dra. Paz' } : null, created_by_name: 'ana', created_at: null,
    confirmed_by_name: '', confirmed_at: null, interventions: [{ id: 'n1', item_id: 'i1', lineage_id: 'l1', piece: 11,
      surfaces: ['V'], procedure: 'Resina', notes: 'Sin dolor', result: '', progress: 'continues', amendments_count: 0,
      description: 'Resina', plan_id: 'p1', plan_number: 'PT-000001' }] };
}

describe('EncounterClinicalSessionComponent', () => {
  let http: HttpTestingController;

  function create(initial: SessionView = view()): ComponentFixture<EncounterClinicalSessionComponent> {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(EncounterClinicalSessionComponent);
    fixture.componentRef.setInput('encounterId', 'e1');
    fixture.componentRef.setInput('patientId', 'c1');
    fixture.componentRef.setInput('patientName', 'Rosa Pérez');
    fixture.componentRef.setInput('appointmentCode', 'C-000007');
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/encounters/e1/clinical-session/')).flush(initial);
    http.expectOne(r => r.url.endsWith('/encounters/e1/treatment-items/')).flush({ items: [ACCEPTED, STARTED, PENDING] });
    fixture.detectChanges();
    return fixture;
  }

  const element = (fixture: ComponentFixture<unknown>) => fixture.nativeElement as HTMLElement;
  const button = (fixture: ComponentFixture<unknown>, label: string) =>
    Array.from(element(fixture).querySelectorAll('button')).find(b => b.textContent?.trim() === label) as HTMLButtonElement;

  afterEach(() => http.verify());

  it('offers start/add only for accepted items and explains the pending one with a link (AC-01, UI-02)', () => {
    const fixture = create();
    expect(button(fixture, 'Iniciar tratamiento')).toBeTruthy();
    expect(button(fixture, 'Agregar a la sesión')).toBeTruthy();
    expect(element(fixture).textContent).toContain('Pendiente de aceptación');
    expect(element(fixture).querySelector('a[href="/pocketbiz/dentistry/proformas/f1"]')).not.toBeNull();
  });

  it('saves the draft with the interventions through the real submit (UI-02)', () => {
    const fixture = create();
    button(fixture, 'Iniciar tratamiento').click();
    button(fixture, 'Agregar a la sesión').click();
    fixture.detectChanges();
    const notes = element(fixture).querySelector('#notes-0') as HTMLTextAreaElement;
    notes.value = 'Pieza 11';
    notes.dispatchEvent(new Event('input'));
    (element(fixture).querySelector('#pf-1') as HTMLInputElement).click();
    fixture.detectChanges();
    expect(element(fixture).textContent).toContain('Cambios sin guardar');
    element(fixture).querySelector('form')!.dispatchEvent(new Event('submit'));
    const request = http.expectOne(r => r.method === 'PUT' && r.url.endsWith('/encounters/e1/clinical-session/'));
    const body = request.request.body as { attended_at: string; interventions: { item_id: string; notes: string; progress: string; surfaces: string[] }[] };
    expect(body.attended_at).toMatch(/-04:00$/);
    expect(body.interventions.map(i => [i.item_id, i.notes, i.progress, i.surfaces.join('')]))
      .toEqual([['i1', 'Pieza 11', 'continues', 'V'], ['i3', '', 'completes', '']]);
    request.flush(session('draft'));
    fixture.detectChanges();
    expect(element(fixture).textContent).toContain('Borrador guardado ✓');
  });

  it('shows the summary with the immutable warning and confirms once (UI-03, AC-06)', () => {
    const fixture = create(view({ session: session('draft') }));
    button(fixture, 'Confirmar sesión').click();
    fixture.detectChanges();
    const dialog = element(fixture).querySelector('dialog[aria-labelledby="confirm-session-title"]') as HTMLElement;
    expect(dialog.textContent).toContain('Dra. Paz');
    expect(dialog.textContent).toContain('Rosa Pérez');
    expect(dialog.textContent).toContain('C-000007');
    expect(element(fixture).querySelector('h5 .badge')!.textContent).toContain('Borrador');
    expect(dialog.textContent).toContain('no se puede editar');
    const confirm = Array.from(dialog.querySelectorAll('button')).find(b => b.textContent?.trim() === 'Confirmar') as HTMLButtonElement;
    confirm.click();
    confirm.click();
    fixture.detectChanges();
    http.expectOne(r => r.method === 'POST' && r.url.endsWith('/clinical-session/confirm/')).flush({ session: session('confirmed'), created: true });
    http.expectOne(r => r.method === 'GET' && r.url.endsWith('/clinical-session/')).flush(view({ session: session('confirmed') }));
    http.expectOne(r => r.url.endsWith('/treatment-items/')).flush({ items: [] });
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/patients/c1/evolution/')).flush({ count: 0, next: null, previous: null, can_write: true, results: [] });
    fixture.detectChanges();
    expect(element(fixture).textContent).toContain('Sesión confirmada');
    expect(button(fixture, 'Guardar borrador')).toBeUndefined();
  });

  it('lists the ineligible items when the server rejects the draft (AC-01)', () => {
    const fixture = create();
    button(fixture, 'Iniciar tratamiento').click();
    fixture.detectChanges();
    element(fixture).querySelector('form')!.dispatchEvent(new Event('submit'));
    http.expectOne(r => r.method === 'PUT').flush({ code: 'item_not_eligible', detail: 'x',
      items: [{ item_id: 'i1', reason: 'item_closed', proforma_id: null }] }, { status: 409, statusText: 'Conflict' });
    fixture.detectChanges();
    expect(element(fixture).textContent).toContain('Resina: el tratamiento ya está cerrado');
    expect(element(fixture).textContent).toContain('No se pudo guardar. Tus cambios siguen aquí.');
  });

  it('shows the server error for the date under the field (INV-07)', () => {
    const fixture = create();
    button(fixture, 'Iniciar tratamiento').click();
    fixture.detectChanges();
    const input = element(fixture).querySelector('#attended-at') as HTMLInputElement;
    expect(input.max).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/);
    element(fixture).querySelector('form')!.dispatchEvent(new Event('submit'));
    http.expectOne(r => r.method === 'PUT').flush({ attended_at: ['La fecha no puede ser futura.'] }, { status: 400, statusText: 'Bad Request' });
    fixture.detectChanges();
    expect(element(fixture).querySelector('#attended-at-error')!.textContent).toContain('La fecha no puede ser futura.');
    expect(input.getAttribute('aria-invalid')).toBe('true');
  });

  it('discards the draft after confirming in the dialog', () => {
    const fixture = create(view({ session: session('draft') }));
    const changed = jasmine.createSpy('changed');
    fixture.componentInstance.changed.subscribe(changed);
    button(fixture, 'Descartar borrador').click();
    fixture.detectChanges();
    const dialog = element(fixture).querySelector('dialog[aria-labelledby="discard-session-title"]') as HTMLElement;
    (Array.from(dialog.querySelectorAll('button')).find(b => b.textContent?.trim() === 'Descartar borrador') as HTMLButtonElement).click();
    http.expectOne(r => r.method === 'DELETE' && r.url.endsWith('/encounters/e1/clinical-session/')).flush(null);
    http.expectOne(r => r.method === 'GET' && r.url.endsWith('/clinical-session/')).flush(view());
    http.expectOne(r => r.url.endsWith('/treatment-items/')).flush({ items: [ACCEPTED] });
    fixture.detectChanges();
    expect(changed).toHaveBeenCalled();
    expect(element(fixture).querySelector('h5 .badge')).toBeNull();
    expect(element(fixture).querySelector('#notes-0')).toBeNull();
  });

  it('moves between tabs with the arrow keys and focuses the selected one (UI-08)', () => {
    const fixture = create();
    const tablist = element(fixture).querySelector('[role="tablist"]') as HTMLElement;
    tablist.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }));
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/patients/c1/evolution/')).flush({ count: 0, next: null, previous: null, can_write: true, results: [] });
    fixture.detectChanges();
    const evolution = element(fixture).querySelector('#tab-evolution') as HTMLElement;
    expect(evolution.getAttribute('aria-selected')).toBe('true');
    expect(evolution.getAttribute('tabindex')).toBe('0');
    expect(document.activeElement).toBe(evolution);
    tablist.dispatchEvent(new KeyboardEvent('keydown', { key: 'Home' }));
    fixture.detectChanges();
    expect(fixture.componentInstance.tab).toBe('today');
    expect((element(fixture).querySelector('#tab-evolution') as HTMLElement).getAttribute('tabindex')).toBe('-1');
  });

  it('is read-only with the reason when the user is not a practitioner (AC-03, UI-06)', () => {
    const fixture = create(view({ can_write: false, write_block_reason: 'no_specialty', session: session('draft') }));
    expect(element(fixture).textContent).toContain('no tiene una especialidad activa');
    expect(button(fixture, 'Iniciar tratamiento')).toBeUndefined();
    expect(button(fixture, 'Confirmar sesión')).toBeUndefined();
    expect((element(fixture).querySelector('#notes-0') as HTMLTextAreaElement).closest('fieldset')!.disabled).toBeTrue();
  });
});
