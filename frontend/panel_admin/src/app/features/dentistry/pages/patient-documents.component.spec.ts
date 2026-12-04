import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { NgbModal } from '@ng-bootstrap/ng-bootstrap';
import { BehaviorSubject } from 'rxjs';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { EMPTY_PAGE, POLICY, clinicalDocument, version } from '../testing/clinical-documents';
import { PatientDocumentsComponent } from './patient-documents.component';

describe('PatientDocumentsComponent', () => {
  let fixture: ComponentFixture<PatientDocumentsComponent>;
  let http: HttpTestingController;
  let query: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let navigate: jasmine.Spy;
  let modal: jasmine.SpyObj<NgbModal>;

  function create(params: Record<string, string> = {}, active = true) {
    query = new BehaviorSubject(convertToParamMap(params));
    modal = jasmine.createSpyObj<NgbModal>('NgbModal', ['open']);
    const route = { snapshot: { paramMap: convertToParamMap({ id: 'c1' }), get queryParamMap() { return query.value; } }, queryParamMap: query };
    TestBed.configureTestingModule({
      providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([]),
        { provide: ActivatedRoute, useValue: route }, { provide: NgbModal, useValue: modal }],
    });
    http = TestBed.inject(HttpTestingController);
    navigate = spyOn(TestBed.inject(Router), 'navigate').and.resolveTo(true);
    fixture = TestBed.createComponent(PatientDocumentsComponent);
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/dentistry/patients/c1/')).flush({ id: 'c1', active, customer: { name: 'Rosa' } });
    http.expectOne(r => r.url.endsWith('/documents/links/')).flush([{ type: 'encounter', id: 'e1', label: '', date: '2026-11-30' }]);
  }

  function listRequest() {
    return http.expectOne(r => r.url.endsWith('/dentistry/patients/c1/documents/'));
  }

  afterEach(() => http.verify());

  it('shows the gallery with uploader and clinical link (AC-11)', () => {
    create();
    listRequest().flush({ count: 1, next: null, previous: null, results: [
      clinicalDocument({ link: { type: 'encounter', id: 'e1', label: '', date: '2026-11-30' } })] });
    fixture.detectChanges();
    http.match(r => r.url.includes('/file/')).forEach(req => req.flush(new Blob()));
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Panorámica');
    expect(text).toContain('Radiografía');
    expect(text).toContain('Atención 30/11/2026');
    expect(text).toContain('Cargado por Dra. Rojas');
    expect((fixture.nativeElement as HTMLElement).querySelector('a[href="/pocketbiz/dentistry/documents/d1"]')).not.toBeNull();
  });

  it('reads filters from the URL and writes them back (AC-07)', () => {
    create({ type: 'CONSENT', study_from: '2026-01-01', link_type: 'none' });
    const req = listRequest();
    expect(req.request.params.get('type')).toBe('CONSENT');
    expect(req.request.params.get('study_from')).toBe('2026-01-01');
    expect(req.request.params.get('link_type')).toBe('none');
    req.flush(EMPTY_PAGE);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Ningún documento coincide');
    fixture.componentInstance.filters.controls.studyTo.setValue('2026-02-01');
    fixture.componentInstance.search();
    const params = navigate.calls.mostRecent().args[1].queryParams;
    expect(params).toEqual(jasmine.objectContaining({ type: 'CONSENT', study_from: '2026-01-01', study_to: '2026-02-01', link_type: 'none' }));
  });

  it('filters by the context link and shows it as a removable chip (AC-11)', () => {
    create({ link_type: 'encounter', link_id: 'e1' });
    const req = listRequest();
    expect(req.request.params.get('link_id')).toBe('e1');
    req.flush(EMPTY_PAGE);
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelector('.badge')?.textContent).toContain('Atención 30/11/2026');
    expect(element.querySelector('#d-link')).toBeNull();
    fixture.componentInstance.clearContext();
    expect(navigate.calls.mostRecent().args[1].queryParams.link_id).toBeNull();
  });

  it('shows the empty state and opens the upload dialog with the context link', () => {
    create({ link_type: 'encounter', link_id: 'e1' });
    listRequest().flush(EMPTY_PAGE);
    fixture.detectChanges();
    const setup = jasmine.createSpy('setup');
    modal.open.and.returnValue({ componentInstance: { setup }, result: Promise.resolve(clinicalDocument({ current: version({ title: 'Nueva' }) })) } as never);
    fixture.componentInstance.openUpload();
    http.expectOne(r => r.url.endsWith('/documents/policy/')).flush(POLICY);
    expect(setup).toHaveBeenCalledWith(jasmine.objectContaining({ patientId: 'c1', presetLink: { type: 'encounter', id: 'e1' } }));
  });

  it('shows the error with «Reintentar»', () => {
    create();
    listRequest().flush({}, { status: 500, statusText: 'x' });
    fixture.detectChanges();
    const button = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('.alert-danger button')!;
    button.click();
    listRequest().flush(EMPTY_PAGE);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('aún no tiene documentos');
  });

  it('disables uploads for an archived patient (AC-12)', () => {
    create({}, false);
    listRequest().flush(EMPTY_PAGE);
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelector<HTMLButtonElement>('.card-header button')!.disabled).toBeTrue();
    expect(element.textContent).toContain('Perfil archivado');
    fixture.componentInstance.openUpload();
    http.expectNone(r => r.url.endsWith('/policy/'));
  });
});
