import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { NgbModal } from '@ng-bootstrap/ng-bootstrap';
import { of } from 'rxjs';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { ServicesApiService } from '../../services/services/services-api.service';
import { Diagnosis } from '../models/diagnosis';
import { DiagnosesApiService } from '../services/diagnoses-api.service';
import { OdontogramApiService } from '../services/odontogram-api.service';
import { makeCatalog } from '../testing/odontogram-fixtures';
import { DiagnosisListComponent } from './diagnosis-list.component';

const rows: Diagnosis[] = [
  { id: 'dx-1', piece: 16, condition: 'caries', surfaces: ['D', 'O'], diagnosis: 'Caries DO', service: { id: 's-1', name: 'Resina', price: '120.00', active: true } },
  { id: 'dx-2', piece: 11, condition: 'crown', surfaces: [], diagnosis: 'Corona', service: { id: 's-9', name: 'Viejo', price: '1.00', active: false } },
  { id: 'dx-3', piece: 21, condition: 'healthy', surfaces: [], diagnosis: 'Sano', service: null },
];

describe('DiagnosisListComponent', () => {
  let fixture: ComponentFixture<DiagnosisListComponent>;
  let api: jasmine.SpyObj<DiagnosesApiService>;
  const root = () => fixture.nativeElement as HTMLElement;
  const text = () => root().textContent ?? '';
  const button = (label: string) => Array.from(document.querySelectorAll('button')).find(b => b.textContent?.trim() === label) as HTMLButtonElement;

  beforeEach(async () => {
    api = jasmine.createSpyObj<DiagnosesApiService>('api', ['list', 'remove', 'importCsv', 'create', 'update']);
    api.list.and.returnValue(of({ count: 3, next: null, previous: null, results: rows }));
    const odontogram = jasmine.createSpyObj<OdontogramApiService>('odontogram', ['catalog']);
    odontogram.catalog.and.returnValue(of(makeCatalog()));
    await TestBed.configureTestingModule({
      imports: [DiagnosisListComponent],
      providers: [...provideTestTranslations(), provideRouter([]), { provide: DiagnosesApiService, useValue: api },
        { provide: OdontogramApiService, useValue: odontogram },
        { provide: ServicesApiService, useValue: { list: () => of({ count: 0, next: null, previous: null, results: [] }) } }],
    }).compileComponents();
    fixture = TestBed.createComponent(DiagnosisListComponent);
    fixture.detectChanges();
  });
  afterEach(() => TestBed.inject(NgbModal).dismissAll());

  it('lists entries with finding, surfaces and service labels, and filters (UI-06)', () => {
    expect(text()).toContain('CAR · Caries');
    expect(text()).toContain('D · Distal, O · Oclusal');
    expect(text()).toContain('Pieza completa');
    expect(text()).toContain('Viejo (inactivo)');
    expect(text()).toContain('Sin servicio');
    fixture.componentInstance.filters.setValue({ piece: '16', condition: 'caries', q: ' DO ' });
    root().querySelector('form')?.dispatchEvent(new Event('submit'));
    expect(api.list).toHaveBeenCalledWith({ piece: 16, condition: 'caries', q: ' DO ', page: 1 });
  });

  it('deletes an entry after confirming', async () => {
    api.remove.and.returnValue(of(undefined));
    root().querySelector<HTMLButtonElement>('.btn-tbl-toggle')?.click(); fixture.detectChanges();
    button('Eliminar').click(); await fixture.whenStable(); fixture.detectChanges();
    expect(api.remove).toHaveBeenCalledWith('dx-1');
    expect(text()).toContain('Diagnóstico eliminado.');
  });

  it('imports a CSV and shows the summary; rejects other files locally (UI-07, AC-12)', async () => {
    button('Importar CSV').click(); fixture.detectChanges();
    const component = fixture.componentInstance;
    component.fileChosen({ item: () => new File(['x'], 'datos.txt') } as unknown as FileList);
    expect(component.importError).toBe('Elige un archivo .csv.');
    component.fileChosen({ item: () => new File(['x'], 'diagnosticos.csv') } as unknown as FileList);
    api.importCsv.and.returnValue(of({ created: 5, existing: 1, skipped: [{ row: 7, reason: 'Hallazgo «S/E» no existe.' }], services_not_found: ['Infiltración'], services_created: ['Sellado'], specialties_created: ['Odontología general'] }));
    component.runImport(); fixture.detectChanges(); await fixture.whenStable();
    expect(api.importCsv).toHaveBeenCalled();
    const modalText = document.querySelector('.modal')?.textContent ?? '';
    expect(modalText).toContain('Diagnósticos nuevos: 5');
    expect(modalText).toContain('Infiltración');
    expect(modalText).toContain('Servicios creados en el catálogo');
    expect(modalText).toContain('Odontología general');
    expect(api.list).toHaveBeenCalledTimes(2);
  });

  it('lists created specialties even when no service was created', async () => {
    button('Importar CSV').click(); fixture.detectChanges();
    const component = fixture.componentInstance;
    component.fileChosen({ item: () => new File(['x'], 'diagnosticos.csv') } as unknown as FileList);
    api.importCsv.and.returnValue(of({ created: 0, existing: 3, skipped: [], services_not_found: [], services_created: [],
      specialties_created: ['Endodoncia'] }));
    component.runImport(); fixture.detectChanges(); await fixture.whenStable();
    const modalText = document.querySelector('.modal')?.textContent ?? '';
    expect(modalText).toContain('Especialidades creadas en Personal');
    expect(modalText).not.toContain('Servicios creados en el catálogo');
    expect(document.querySelector('.modal .alert-success')?.classList).toContain('bg-success-subtle');
  });

  it('clears the file field after importing and tells how to import again', async () => {
    button('Importar CSV').click(); fixture.detectChanges();
    const component = fixture.componentInstance;
    const input = document.querySelector<HTMLInputElement>('#dx-file')!;
    component.fileChosen({ item: () => new File(['x'], 'diagnosticos.csv') } as unknown as FileList); fixture.detectChanges();
    api.importCsv.and.returnValue(of({ created: 1, existing: 0, skipped: [], services_not_found: [], services_created: [], specialties_created: [] }));
    const clear = spyOnProperty(input, 'value', 'set');
    button('Importar').click(); fixture.detectChanges(); await fixture.whenStable();
    expect(clear).toHaveBeenCalledWith('');
    expect(component.importFile).toBeNull();
    expect(document.querySelector('.modal')?.textContent).toContain('Importación terminada. Para importar otro archivo, elígelo arriba.');
  });
});
