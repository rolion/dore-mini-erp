import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed, fakeAsync, flushMicrotasks } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { NgbModal } from '@ng-bootstrap/ng-bootstrap';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { POLICY, clinicalDocument, version } from '../testing/clinical-documents';
import { ClinicalDocumentDetailComponent } from './clinical-document-detail.component';

describe('ClinicalDocumentDetailComponent', () => {
  let fixture: ComponentFixture<ClinicalDocumentDetailComponent>;
  let http: HttpTestingController;
  let modal: jasmine.SpyObj<NgbModal>;
  const v1 = version({ id: 'v1', version: 1, title: 'Original', content_type: 'image/png', original_filename: 'rx.png' });
  const v2 = version({ id: 'v2', version: 2, title: 'Corregida', replaces_id: 'v1' });
  const twoVersions = clinicalDocument({ current: v2, versions: [v2, v1], versions_count: 2,
    link: { type: 'treatment_plan', id: 'p1', label: 'PT-0004 v2', date: '2026-11-01' } });

  function create(document = twoVersions) {
    modal = jasmine.createSpyObj<NgbModal>('NgbModal', ['open']);
    TestBed.configureTestingModule({
      providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([]),
        { provide: ActivatedRoute, useValue: { snapshot: { paramMap: convertToParamMap({ documentId: 'd1' }) } } },
        { provide: NgbModal, useValue: modal }],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(ClinicalDocumentDetailComponent);
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/dentistry/documents/d1/')).flush(document);
    fixture.detectChanges();
  }

  afterEach(() => http.verify());

  it('shows metadata, clinical link and the version history (AC-06, AC-11)', () => {
    create();
    http.expectOne(r => r.url.endsWith('/versions/v2/file/')).flush(new Blob(['%PDF']));
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('Versión 2 de 2');
    expect(element.textContent).toContain('Plan PT-0004 v2');
    expect(element.textContent).toContain('Dra. Rojas');
    expect(element.querySelectorAll('tbody tr').length).toBe(2);
    expect(element.querySelector('tbody .badge')?.textContent).toContain('Vigente');
    expect(element.querySelector('iframe')).not.toBeNull();
  });

  it('previews a previous version and offers to go back to the current one', () => {
    create();
    http.expectOne(r => r.url.endsWith('/versions/v2/file/')).flush(new Blob(['%PDF']));
    fixture.componentInstance.show(v1);
    http.expectOne(r => r.url.endsWith('/versions/v1/file/')).flush(new Blob(['png']));
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelector('img')).not.toBeNull();
    expect(element.textContent).toContain('versión anterior');
  });

  it('falls back to an authorized download when the preview fails (AC-10)', () => {
    create();
    http.expectOne(r => r.url.endsWith('/versions/v2/file/')).flush(new Blob(), { status: 404, statusText: 'x' });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('No se puede mostrar la vista previa');
    const click = spyOn(HTMLAnchorElement.prototype, 'click');
    element.querySelector<HTMLButtonElement>('.alert-info button')!.click();
    const download = http.expectOne(r => r.url.endsWith('/versions/v2/file/'));
    expect(download.request.params.get('disposition')).toBe('attachment');
    download.flush(new Blob(['%PDF']));
    expect(click).toHaveBeenCalled();
  });

  it('replaces the document and shows the new current version', fakeAsync(() => {
    create();
    http.expectOne(r => r.url.endsWith('/versions/v2/file/')).flush(new Blob(['%PDF']));
    const v3 = version({ id: 'v3', version: 3, title: 'Tercera' });
    const setup = jasmine.createSpy('setup');
    modal.open.and.returnValue({ componentInstance: { setup }, result: Promise.resolve({ ...twoVersions, current: v3, versions: [v3, v2, v1], versions_count: 3 }) } as never);
    fixture.componentInstance.replace();
    http.expectOne(r => r.url.endsWith('/documents/policy/')).flush(POLICY);
    expect(setup).toHaveBeenCalledWith(jasmine.objectContaining({ replacing: twoVersions }));
    flushMicrotasks();
    http.expectOne(r => r.url.endsWith('/versions/v3/file/')).flush(new Blob(['%PDF']));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('versión 3');
  }));

  it('blocks replacing for an archived patient (AC-12)', () => {
    create(clinicalDocument({ patient_active: false }));
    http.expectOne(r => r.url.endsWith('/file/')).flush(new Blob(['%PDF']));
    fixture.detectChanges();
    const replace = Array.from((fixture.nativeElement as HTMLElement).querySelectorAll<HTMLButtonElement>('.card-header button'))
      .find(button => button.textContent?.includes('Reemplazar'))!;
    expect(replace.disabled).toBeTrue();
  });

  it('shows not found with «Reintentar»', () => {
    modal = jasmine.createSpyObj<NgbModal>('NgbModal', ['open']);
    TestBed.configureTestingModule({
      providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([]),
        { provide: ActivatedRoute, useValue: { snapshot: { paramMap: convertToParamMap({ documentId: 'd1' }) } } },
        { provide: NgbModal, useValue: modal }],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(ClinicalDocumentDetailComponent);
    fixture.detectChanges();
    http.expectOne(r => r.url.endsWith('/documents/d1/')).flush({}, { status: 404, statusText: 'x' });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('.alert-danger')?.textContent).toContain('No encontramos');
  });
});
