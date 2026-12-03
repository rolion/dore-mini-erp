import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { ModulesService } from '../../../core/service/modules.service';
import { EncounterPlanItem } from '../models/treatment-plan';
import { EncounterTreatmentSessionsComponent } from './encounter-treatment-sessions.component';

const ACCEPTED: EncounterPlanItem = { plan_id: 'p1', plan_number: 'PT-000001', item_id: 'i1', description: 'Resina', piece_label: '16-DO', phase: 1,
  planned_sessions: 3, sessions_done: 1, acceptance: { state: 'accepted', reason: null, proforma_id: 'f1' }, registered_here: false };
const PENDING: EncounterPlanItem = { ...ACCEPTED, item_id: 'i2', description: 'Endodoncia', piece_label: '26', sessions_done: 0,
  acceptance: { state: 'pending', reason: 'pending', proforma_id: 'f1' } };

describe('EncounterTreatmentSessionsComponent', () => {
  let http: HttpTestingController;

  function create() {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(EncounterTreatmentSessionsComponent);
    fixture.componentRef.setInput('encounterId', 'e1');
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/encounters/e1/treatment-items/')).flush({ items: [ACCEPTED, PENDING] });
    fixture.detectChanges();
    return fixture;
  }

  afterEach(() => http.verify());

  it('lets register a session only on the accepted item and explains the other with a link (AC-05, UI-04)', () => {
    const element = create().nativeElement as HTMLElement;
    const buttons = Array.from(element.querySelectorAll('button')).map(b => b.textContent?.trim());
    expect(buttons).toEqual(['Registrar sesión']);
    expect(element.textContent).toContain('Pendiente de aceptación');
    expect(element.querySelector('a[href="/pocketbiz/dentistry/proformas/f1"]')).not.toBeNull();
    expect(element.textContent).toContain('1 de 3');
  });

  it('registers the session with its note once, then reloads the items (AC-06)', () => {
    const fixture = create();
    fixture.componentInstance.select(ACCEPTED);
    fixture.componentInstance.notes.setValue(' Sesión 2 ');
    fixture.componentInstance.register();
    fixture.componentInstance.register(); // doble envío
    const req = http.expectOne(r => r.method === 'POST' && r.url.endsWith('/encounters/e1/sessions/'));
    expect(req.request.body).toEqual({ item_id: 'i1', notes: 'Sesión 2' });
    req.flush({ id: 's1', created: true }, { status: 201, statusText: 'Created' });
    http.expectOne(r => r.url.endsWith('/treatment-items/')).flush({ items: [{ ...ACCEPTED, sessions_done: 2, registered_here: true }] });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('Sesión registrada');
    expect(element.querySelector('button')).toBeNull();
  });

  it('registers the session when the form is submitted from the DOM, without a native page submit', () => {
    const fixture = create();
    fixture.componentInstance.select(ACCEPTED);
    fixture.detectChanges();
    const event = new Event('submit', { cancelable: true });
    (fixture.nativeElement.querySelector('form') as HTMLFormElement).dispatchEvent(event);
    expect(event.defaultPrevented).toBeTrue();
    http.expectOne(r => r.method === 'POST' && r.url.endsWith('/encounters/e1/sessions/'));
  });

  it('shows the conflict message and refreshes when the item is no longer accepted', () => {
    const fixture = create();
    fixture.componentInstance.select(ACCEPTED);
    fixture.componentInstance.register();
    http.expectOne(r => r.method === 'POST').flush({ detail: 'x', code: 'item_not_accepted', reason: 'rejected' }, { status: 409, statusText: 'Conflict' });
    http.expectOne(r => r.url.endsWith('/treatment-items/')).flush({ items: [PENDING] });
    expect(fixture.componentInstance.error).toContain('aceptado');
    expect(fixture.componentInstance.saving).toBeFalse();
  });

  it('shows an empty state and hides itself without Services', () => {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(EncounterTreatmentSessionsComponent);
    fixture.componentRef.setInput('encounterId', 'e1');
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/treatment-items/')).flush({ items: [] });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('no tiene tratamientos');
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    http = TestBed.inject(HttpTestingController);
    spyOn(TestBed.inject(ModulesService), 'isDisabled').and.callFake(key => key === 'services');
    const hidden = TestBed.createComponent(EncounterTreatmentSessionsComponent);
    hidden.componentRef.setInput('encounterId', 'e1');
    hidden.detectChanges();
    http.expectNone(r => r.url.includes('/treatment-items/'));
    expect((hidden.nativeElement as HTMLElement).querySelector('.border')).toBeNull();
  });
});
