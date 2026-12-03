import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { Diagnosis, diagnosesFor, normalizeDiagnosis, sortSurfaces } from '../models/diagnosis';
import { PlanFailure } from '../models/treatment-plan';
import { DiagnosesApiService } from './diagnoses-api.service';

describe('DiagnosesApiService', () => {
  let service: DiagnosesApiService;
  let http: HttpTestingController;
  const empty = { count: 0, next: null, previous: null, results: [] };

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting()] });
    service = TestBed.inject(DiagnosesApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('sends only the filters in use', () => {
    service.list({ piece: 16, condition: '', q: '  caries ', page: 2 }).subscribe();
    const req = http.expectOne(r => r.url.endsWith('/dentistry/diagnoses/'));
    expect(req.request.params.keys().sort()).toEqual(['page', 'piece', 'q']);
    expect(req.request.params.get('q')).toBe('caries');
    req.flush(empty);
    service.forPiece(11).subscribe();
    const piece = http.expectOne(r => r.url.endsWith('/dentistry/diagnoses/'));
    expect([piece.request.params.get('piece'), piece.request.params.get('page_size')]).toEqual(['11', '100']);
    piece.flush(empty);
  });

  it('uploads the CSV as multipart and maps file errors by field', () => {
    let failure: PlanFailure | null = null;
    service.importCsv(new File(['a'], 'd.csv')).subscribe({ error: error => { failure = error; } });
    const req = http.expectOne(r => r.method === 'POST' && r.url.endsWith('/dentistry/diagnoses/import/'));
    expect(req.request.body instanceof FormData).toBeTrue();
    req.flush({ file: ['Faltan columnas: Pieza.'] }, { status: 400, statusText: 'Bad Request' });
    expect(failure!.fields['file']).toBe('Faltan columnas: Pieza.');
  });

  it('matches entries by piece, condition and exact surfaces, ignoring order and spacing', () => {
    const entry = (surfaces: Diagnosis['surfaces'], piece = 16): Diagnosis =>
      ({ id: `${piece}${surfaces.join('')}`, piece, condition: 'caries', surfaces, diagnosis: 'x', service: null });
    const entries = [entry(['O', 'D']), entry(['O']), entry(['D', 'O'], 17)];
    expect(diagnosesFor(entries, 16, 'caries', ['D', 'O']).map(e => e.id)).toEqual(['16OD']);
    expect(diagnosesFor(entries, 16, 'filling', ['O'])).toEqual([]);
    expect(sortSurfaces(['O', 'M', 'O'])).toEqual(['M', 'O']);
    expect(normalizeDiagnosis('  Caries   DE fosas ')).toBe('caries de fosas');
  });
});
