import { HttpEventType, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { NgbActiveModal } from '@ng-bootstrap/ng-bootstrap';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { POLICY, clinicalDocument, version } from '../testing/clinical-documents';
import { DocumentUploadDialogComponent } from './document-upload-dialog.component';

describe('DocumentUploadDialogComponent', () => {
  let fixture: ComponentFixture<DocumentUploadDialogComponent>;
  let component: DocumentUploadDialogComponent;
  let http: HttpTestingController;
  let modal: jasmine.SpyObj<NgbActiveModal>;

  function choose(file: File): void {
    const input = (fixture.nativeElement as HTMLElement).querySelector<HTMLInputElement>('#doc-file')!;
    const transfer = new DataTransfer();
    transfer.items.add(file);
    input.files = transfer.files;
    input.dispatchEvent(new Event('change'));
    fixture.detectChanges();
  }

  beforeEach(() => {
    modal = jasmine.createSpyObj<NgbActiveModal>('NgbActiveModal', ['close', 'dismiss']);
    TestBed.configureTestingModule({
      providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), { provide: NgbActiveModal, useValue: modal }],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(DocumentUploadDialogComponent);
    component = fixture.componentInstance;
    component.setup({ patientId: 'c1', policy: POLICY, links: [{ type: 'encounter', id: 'e1', label: '', date: '2026-11-30' }],
      presetLink: { type: 'encounter', id: 'e1' } });
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  it('shows the formats and size limit before uploading (AC-08)', () => {
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('JPG, PNG, PDF');
    expect(text).toContain('10.0 MB');
    expect(component.form.controls.link.value).toBe('encounter:e1');
  });

  it('validates format and size on the client before sending (AC-08)', () => {
    choose(new File(['GIF89a'], 'x.gif'));
    expect(component.fileError).toContain('Formato no admitido');
    expect(component.checkFile(new File([new Uint8Array(POLICY.max_bytes + 1)], 'big.png'))).toContain('máximo');
    expect(component.checkFile(new File([], 'empty.pdf'))).toContain('vacío');
    component.form.controls.title.setValue('Panorámica');
    component.save();
    http.expectNone(() => true);
  });

  it('uploads once with progress and closes with the document (AC-01, AC-09)', () => {
    choose(new File(['%PDF-1.7'], 'informe.pdf'));
    component.form.controls.title.setValue(' Informe ');
    component.save();
    component.save();  // sin doble envío
    const req = http.expectOne(r => r.url.endsWith('/dentistry/patients/c1/documents/'));
    expect((req.request.body as FormData).get('title')).toBe('Informe');
    expect((req.request.body as FormData).get('link_id')).toBe('e1');
    req.event({ type: HttpEventType.UploadProgress, loaded: 1, total: 4 });
    fixture.detectChanges();
    expect(component.percent).toBe(25);
    expect((fixture.nativeElement as HTMLElement).querySelector('.progress-bar')).not.toBeNull();
    expect((fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('button[type="submit"].btn-primary')!.disabled).toBeTrue();
    const document = clinicalDocument();
    req.flush(document);
    expect(modal.close).toHaveBeenCalledWith(document);
  });

  it('keeps the file and data after a failure and offers «Reintentar» (AC-09)', () => {
    choose(new File(['%PDF-1.7'], 'informe.pdf'));
    component.form.controls.title.setValue('Informe');
    component.save();
    http.expectOne(r => r.url.endsWith('/documents/')).flush({}, { status: 413, statusText: 'Too large' });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(component.error).toContain('tamaño');
    expect(component.file?.name).toBe('informe.pdf');
    expect(component.form.controls.title.value).toBe('Informe');
    expect(element.querySelector('.alert-danger button')?.textContent).toContain('Reintentar');
    component.save();
    http.expectOne(r => r.url.endsWith('/documents/')).flush(clinicalDocument());
    expect(modal.close).toHaveBeenCalled();
  });

  it('replaces keeping type and link fixed and sends the expected version (AC-06)', () => {
    const replacing = clinicalDocument({ current: version({ version: 2, title: 'Anterior' }), versions_count: 2 });
    component.setup({ patientId: 'c1', policy: POLICY, replacing });
    fixture.detectChanges();
    expect(component.form.controls.title.value).toBe('Anterior');
    expect(component.form.controls.doc_type.disabled).toBeTrue();
    expect(component.form.controls.link.disabled).toBeTrue();
    choose(new File(['%PDF-1.7'], 'nuevo.pdf'));
    component.save();
    const req = http.expectOne(r => r.url.endsWith('/dentistry/documents/d1/versions/'));
    expect((req.request.body as FormData).get('expected_version')).toBe('2');
    req.flush(clinicalDocument());
  });
});
