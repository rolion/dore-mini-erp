import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { ContextDocumentsLinkComponent } from './context-documents-link.component';

describe('ContextDocumentsLinkComponent', () => {
  let http: HttpTestingController;

  function create(canAttach = true) {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ContextDocumentsLinkComponent);
    fixture.componentRef.setInput('patientId', 'c1');
    fixture.componentRef.setInput('linkType', 'treatment_plan');
    fixture.componentRef.setInput('linkId', 'p1');
    fixture.componentRef.setInput('canAttach', canAttach);
    fixture.detectChanges();
    return fixture;
  }

  afterEach(() => http.verify());

  it('counts the linked documents and links to the filtered gallery and upload (AC-11)', () => {
    const fixture = create();
    const req = http.expectOne(r => r.url.endsWith('/dentistry/patients/c1/documents/'));
    expect(req.request.params.get('link_type')).toBe('treatment_plan');
    expect(req.request.params.get('link_id')).toBe('p1');
    req.flush({ count: 3, next: null, previous: null, results: [] });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('Documentos (3)');
    expect(element.querySelector('a[href="/pocketbiz/dentistry/patients/c1/documents?link_type=treatment_plan&link_id=p1"]')).not.toBeNull();
    expect(element.querySelector('a[href="/pocketbiz/dentistry/patients/c1/documents?link_type=treatment_plan&link_id=p1&upload=1"]')).not.toBeNull();
  });

  it('hides «Adjuntar» when attaching is not allowed', () => {
    const fixture = create(false);
    http.expectOne(r => r.url.endsWith('/documents/')).flush({ count: 0, next: null, previous: null, results: [] });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelectorAll('a').length).toBe(1);
  });
});
