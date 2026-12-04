import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { ClinicalSession, EvolutionPage } from '../models/clinical-session';
import { PatientEvolutionComponent } from './patient-evolution.component';

const SESSION: ClinicalSession = {
  id: 's1', encounter_id: 'e1', appointment_id: 'a1', appointment_code: 'C-000007', status: 'confirmed',
  attended_at: '2026-12-04T10:30:00-04:00', professional: { id: 'd1', name: 'Dra. Paz' }, created_by_name: 'ana',
  created_at: null, confirmed_by_name: 'ana', confirmed_at: '2026-12-04T10:45:00-04:00',
  interventions: [{
    id: 'n1', item_id: 'i1', lineage_id: 'l1', piece: 11, surfaces: ['V'], procedure: 'Resina', notes: 'Corregida',
    result: '', progress: 'completes', amendments_count: 1, description: 'Resina', plan_id: 'p1', plan_number: 'PT-000001',
    original: { surfaces: ['V'], procedure: 'Resina', notes: 'Original', result: '' },
    amendments: [{ id: 'm1', reason: 'Error de dictado', author_name: 'Dr. Luis', created_at: '2026-12-04T11:00:00-04:00',
      before: { surfaces: ['V'], procedure: 'Resina', notes: 'Original', result: '' },
      after: { surfaces: ['V'], procedure: 'Resina', notes: 'Corregida', result: '' } }],
  }],
};

function page(canWrite = true): EvolutionPage {
  return { count: 1, next: null, previous: null, can_write: canWrite, results: [SESSION] };
}

describe('PatientEvolutionComponent', () => {
  let http: HttpTestingController;

  function create(canWrite = true): ComponentFixture<PatientEvolutionComponent> {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(PatientEvolutionComponent);
    fixture.componentRef.setInput('patientId', 'c1');
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/patients/c1/evolution/')).flush(page(canWrite));
    fixture.detectChanges();
    return fixture;
  }

  const element = (fixture: ComponentFixture<unknown>) => fixture.nativeElement as HTMLElement;
  afterEach(() => http.verify());

  it('shows each session with executor, appointment, progress and the amendment history (AC-05, AC-10)', () => {
    const text = element(create()).textContent ?? '';
    expect(text).toContain('04/12/2026 10:30');
    expect(text).toContain('Dra. Paz');
    expect(text).toContain('C-000007');
    expect(text).toContain('Completa el tratamiento');
    expect(text).toContain('Enmendada');
    expect(text).toContain('Ver correcciones (1)');
    expect(text).toContain('Motivo: Error de dictado');
    expect(text).toContain('Antes: Original');
  });

  it('records an amendment with a reason and only the changed fields (UI-05)', () => {
    const fixture = create();
    const amend = Array.from(element(fixture).querySelectorAll('button')).find(b => b.textContent?.trim() === 'Enmendar') as HTMLButtonElement;
    amend.click();
    fixture.detectChanges();
    const component = fixture.componentInstance;
    component.amendForm.controls.notes.setValue('Corregida otra vez');
    expect(component.canSubmitAmend).toBeFalse();  // falta el motivo
    component.amendForm.controls.reason.setValue('Faltaba detalle');
    fixture.detectChanges();
    expect(component.canSubmitAmend).toBeTrue();
    element(fixture).querySelector('dialog form')!.dispatchEvent(new Event('submit'));
    const request = http.expectOne(r => r.url.endsWith('/clinical-sessions/s1/interventions/n1/amend/'));
    expect(request.request.body).toEqual({ reason: 'Faltaba detalle', notes: 'Corregida otra vez' });
    request.flush(SESSION);
    http.expectOne(r => r.url.endsWith('/patients/c1/evolution/')).flush(page());
    fixture.detectChanges();
    expect(element(fixture).textContent).toContain('Enmienda registrada');
  });

  it('pages, retries after an error and expands long notes', () => {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(PatientEvolutionComponent);
    fixture.componentRef.setInput('patientId', 'c1');
    fixture.componentRef.setInput('standalone', true);
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/patients/c1/evolution/')).flush({ detail: 'x' }, { status: 500, statusText: 'Error' });
    fixture.detectChanges();
    const retry = Array.from(element(fixture).querySelectorAll('button')).find(b => b.textContent?.trim() === 'Reintentar') as HTMLButtonElement;
    retry.click();
    const long = { ...SESSION, interventions: [{ ...SESSION.interventions[0], notes: 'n'.repeat(300), amendments: [], amendments_count: 0 }] };
    http.expectOne(r => r.url.endsWith('/patients/c1/evolution/')).flush({ count: 12, next: 'p2', previous: null, can_write: true, results: [long] });
    fixture.detectChanges();
    expect(element(fixture).querySelector('.card .card-title')!.textContent).toContain('Evolución clínica');
    expect(element(fixture).textContent).toContain('n'.repeat(240) + '…');
    (Array.from(element(fixture).querySelectorAll('button')).find(b => b.textContent?.trim() === 'Mostrar texto completo') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(element(fixture).textContent).toContain('n'.repeat(300));
    (Array.from(element(fixture).querySelectorAll('button')).find(b => b.textContent?.trim() === 'Siguiente') as HTMLButtonElement).click();
    const next = http.expectOne(r => r.url.endsWith('/patients/c1/evolution/'));
    expect(next.request.params.get('page')).toBe('2');
    next.flush({ count: 12, next: null, previous: 'p1', can_write: true, results: [SESSION] });
  });

  it('hides the amend action without permission', () => {
    const buttons = Array.from(element(create(false)).querySelectorAll('button')).map(b => b.textContent?.trim());
    expect(buttons).not.toContain('Enmendar');
  });
});
