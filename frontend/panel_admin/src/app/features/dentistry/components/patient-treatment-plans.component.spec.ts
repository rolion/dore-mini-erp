import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { ModulesService } from '../../../core/service/modules.service';
import { PatientTreatmentPlansComponent } from './patient-treatment-plans.component';

describe('PatientTreatmentPlansComponent', () => {
  let http: HttpTestingController;

  function create(active = true) {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(PatientTreatmentPlansComponent);
    fixture.componentRef.setInput('patientId', 'c1');
    fixture.componentRef.setInput('active', active);
    fixture.detectChanges();
    return fixture;
  }

  afterEach(() => http.verify());

  it('lists the plans of the patient and offers «Nuevo plan» for the patient (UI-05)', () => {
    const fixture = create();
    http.expectOne(r => r.url.endsWith('/dentistry/patients/c1/treatment-plans/')).flush({ count: 1, next: null, previous: null, results: [
      { id: 'p1', number: 'PT-000001', version: 1, status: 'confirmed', customer_id: 'c1', patient_name: 'Rosa', date: '2026-12-01', professional: null, items_count: 2, accepted_count: 1, proforma_number: '' }] });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelectorAll('li').length).toBe(1);
    expect(element.querySelector('a[href="/pocketbiz/dentistry/treatment-plans/p1"]')).not.toBeNull();
    expect(element.querySelector('a[href="/pocketbiz/dentistry/treatment-plans/nuevo?patientId=c1"]')).not.toBeNull();
  });

  it('shows an empty state and hides «Nuevo plan» for an archived patient', () => {
    const fixture = create(false);
    http.expectOne(r => r.url.endsWith('/treatment-plans/')).flush({ count: 0, next: null, previous: null, results: [] });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('Este paciente aún no tiene planes');
    expect(element.querySelector('a.btn-primary')).toBeNull();
  });

  it('shows the error and hides the card without Services', () => {
    const fixture = create();
    http.expectOne(r => r.url.endsWith('/treatment-plans/')).flush({}, { status: 500, statusText: 'x' });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('[role="alert"]')).not.toBeNull();
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    http = TestBed.inject(HttpTestingController);
    spyOn(TestBed.inject(ModulesService), 'isDisabled').and.callFake(key => key === 'services');
    const hidden = TestBed.createComponent(PatientTreatmentPlansComponent);
    hidden.componentRef.setInput('patientId', 'c1');
    hidden.detectChanges();
    http.expectNone(r => r.url.includes('/treatment-plans/'));
    expect((hidden.nativeElement as HTMLElement).querySelector('.card')).toBeNull();
  });
});
