import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { ConditionRule } from '../models/service-defaults';
import { ServiceDefaultsComponent } from './service-defaults.component';

const EMPTY_PAGE = { count: 0, next: null, previous: null, results: [] };
const service = (id: string, name: string) => ({
  id, name, code: '', description: '', base_price: '100.00', duration_minutes: 30, specialty_id: null, specialty_name: null,
  active: true, created_at: '', updated_at: '',
});
const rule = (over: Partial<ConditionRule>): ConditionRule => ({
  condition: 'caries', name: 'Caries', abbr: 'CAR', color: 'danger', treatable: true, default_service: null, alternatives: [], ...over,
});
const DATA = {
  conditions: [
    rule({ default_service: { id: 's1', name: 'Resina', price: '120.00', active: true }, alternatives: [{ id: 's2', name: 'Endodoncia', price: '500.00', active: true }] }),
    rule({ condition: 'crown', name: 'Corona', abbr: 'COR', color: 'warning' }),
    rule({ condition: 'healthy', name: 'Sano', abbr: 'SAN', color: 'success', treatable: false }),
  ],
};

describe('ServiceDefaultsComponent', () => {
  let http: HttpTestingController;

  function create(data: object = DATA) {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([]), ...provideTestTranslations()] });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ServiceDefaultsComponent);
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/services/')).flush({ ...EMPTY_PAGE, count: 2, results: [service('s1', 'Resina'), service('s2', 'Endodoncia')] });
    http.expectOne(r => r.url.endsWith('/dentistry/service-defaults/')).flush(data);
    fixture.detectChanges();
    return fixture;
  }

  afterEach(() => http.verify());

  it('lists one row per condition and explains the ones that are only a status (UI-01)', () => {
    const fixture = create();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(fixture.componentInstance.rows.length).toBe(3);
    expect(text).toContain('Caries');
    expect(text).toContain('Sin servicio: es un estado');
    expect(fixture.componentInstance.rows.at(0).getRawValue()).toEqual({
      condition: 'caries', default_service_id: 's1', alternative_service_ids: ['s2'] });
  });

  it('keeps the same option list between change detections so a click on an option selects it (regression)', () => {
    const fixture = create();
    const before = fixture.componentInstance.rowOptions[1];
    fixture.detectChanges();
    expect(fixture.componentInstance.rowOptions[1]).toBe(before);
    expect(before.map(option => option.label)).toEqual(['Resina', 'Endodoncia']);
  });

  it('saves through the form submit instead of letting the browser reload the page (regression)', () => {
    const fixture = create();
    const form = (fixture.nativeElement as HTMLElement).querySelector('form') as HTMLFormElement;
    const event = new Event('submit', { cancelable: true });
    form.dispatchEvent(event);
    expect(event.defaultPrevented).toBeTrue();
    http.expectOne(r => r.method === 'PUT' && r.url.endsWith('/dentistry/service-defaults/')).flush(DATA);
    expect(fixture.componentInstance.success).toContain('guardada');
  });

  it('shows the badge of a condition whose catalog color is already subtle', () => {
    const fixture = create({ conditions: [rule({ condition: 'fracture', name: 'Fractura', abbr: 'FRA', color: 'danger-subtle' })] });
    const badge = (fixture.nativeElement as HTMLElement).querySelector('th .badge');
    expect(badge?.className).toBe('badge bg-danger-subtle text-danger-emphasis');
    expect(badge?.textContent?.trim()).toBe('FRA');
  });

  it('saves only the treatable conditions, without the default among the alternatives (AC-01)', () => {
    const fixture = create();
    const component = fixture.componentInstance;
    component.rows.at(0).patchValue({ alternative_service_ids: ['s1', 's2'] });
    component.rows.at(1).patchValue({ default_service_id: 's2' });
    component.rows.markAsDirty();
    component.save();
    component.save(); // doble envío
    const req = http.expectOne(r => r.method === 'PUT' && r.url.endsWith('/dentistry/service-defaults/'));
    expect(req.request.body.items).toEqual([
      { condition: 'caries', default_service_id: 's1', alternative_service_ids: ['s2'] },
      { condition: 'crown', default_service_id: 's2', alternative_service_ids: [] },
    ]);
    req.flush(DATA);
    expect(component.success).toContain('guardada');
    expect(component.hasUnsavedChanges()).toBeFalse();
  });

  it('keeps what was typed and shows the error on the right row when the server rejects it (AC-01)', () => {
    const component = create().componentInstance;
    component.rows.at(1).patchValue({ default_service_id: 's2' });
    component.rows.markAsDirty();
    component.save();
    http.expectOne(r => r.method === 'PUT').flush({ items: [{}, { default_service_id: ['x'] }] }, { status: 400, statusText: 'Bad' });
    expect(component.rowErrors[1]['default_service_id']).toBeTruthy();
    expect(component.rows.at(1).get('default_service_id')?.value).toBe('s2');
    expect(component.saving).toBeFalse();
    expect(component.hasUnsavedChanges()).toBeTrue();
  });

  it('marks a configured service that was deactivated so it can be changed (edge case)', () => {
    const fixture = create({ conditions: [rule({ default_service: { id: 's9', name: 'Vieja', price: '10.00', active: false } })] });
    const component = fixture.componentInstance;
    expect(component.hasInactive(0)).toBeTrue();
    expect(component.options(0).map(o => o.label)).toContain('Vieja (inactivo)');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Hay un servicio inactivo');
  });

  it('shows the load error with a retry', () => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([]), ...provideTestTranslations()] });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ServiceDefaultsComponent);
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/services/')).flush(EMPTY_PAGE);
    http.expectOne(r => r.url.endsWith('/dentistry/service-defaults/')).flush({ detail: 'x' }, { status: 403, statusText: 'No' });
    fixture.detectChanges();
    expect(fixture.componentInstance.error).not.toBe('');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Reintentar');
  });
});
