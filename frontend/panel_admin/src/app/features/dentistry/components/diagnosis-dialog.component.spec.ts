import { ComponentFixture, TestBed } from '@angular/core/testing';
import { NgbActiveModal } from '@ng-bootstrap/ng-bootstrap';
import { of, throwError } from 'rxjs';
import { provideTestTranslations } from '../../../core/i18n/testing';
import { ServicesApiService } from '../../services/services/services-api.service';
import { Diagnosis } from '../models/diagnosis';
import { PlanFailure } from '../models/treatment-plan';
import { DiagnosesApiService } from '../services/diagnoses-api.service';
import { makeCatalog } from '../testing/odontogram-fixtures';
import { DiagnosisDialogComponent } from './diagnosis-dialog.component';

const entry = (extra: Partial<Diagnosis> = {}): Diagnosis => ({
  id: 'dx-1', piece: 16, condition: 'caries', surfaces: ['O'], diagnosis: 'Caries oclusal',
  service: { id: 's-1', name: 'Resina', price: '120.00', active: true }, ...extra,
});

describe('DiagnosisDialogComponent', () => {
  let fixture: ComponentFixture<DiagnosisDialogComponent>;
  let api: jasmine.SpyObj<DiagnosesApiService>;
  let modal: jasmine.SpyObj<NgbActiveModal>;
  const component = () => fixture.componentInstance;
  const root = () => fixture.nativeElement as HTMLElement;
  const submit = () => { root().querySelector('form')?.dispatchEvent(new Event('submit')); fixture.detectChanges(); };

  beforeEach(async () => {
    api = jasmine.createSpyObj<DiagnosesApiService>('api', ['create', 'update']);
    modal = jasmine.createSpyObj<NgbActiveModal>('modal', ['close', 'dismiss']);
    const services = { list: () => of({ count: 1, next: null, previous: null, results: [{ id: 's-1', name: 'Resina' }, { id: 's-2', name: 'Endodoncia' }] }) };
    await TestBed.configureTestingModule({
      imports: [DiagnosisDialogComponent],
      providers: [...provideTestTranslations(), { provide: DiagnosesApiService, useValue: api }, { provide: NgbActiveModal, useValue: modal },
        { provide: ServicesApiService, useValue: services }],
    }).compileComponents();
    fixture = TestBed.createComponent(DiagnosisDialogComponent);
  });

  it('creates an entry with normalized surfaces and closes with it (AC-11)', () => {
    fixture.detectChanges();
    component().setup(makeCatalog(), 'create');
    component().form.patchValue({ piece: 16, condition: 'caries', diagnosis: '  Caries DO ', service_id: 's-2' });
    component().toggleSurface('O', true); component().toggleSurface('D', true);
    fixture.detectChanges();
    api.create.and.returnValue(of(entry()));
    submit();
    expect(api.create).toHaveBeenCalledWith({ piece: 16, condition: 'caries', surfaces: ['D', 'O'], diagnosis: 'Caries DO', service_id: 's-2' });
    expect(modal.close).toHaveBeenCalledWith(entry());
  });

  it('locks the finding data and replaces the chosen option in update mode (AC-15)', () => {
    fixture.detectChanges();
    const existing = entry();
    component().setup(makeCatalog(), 'update', {
      finding: { piece: 16, condition: 'caries', surfaces: ['O'], diagnosis: 'Caries profunda' }, existing: [existing],
    });
    fixture.detectChanges();
    expect(root().querySelector('#dx-piece')).toBeNull();
    expect(root().textContent).toContain('O · Oclusal');
    const replace = root().querySelector<HTMLInputElement>('#dx-target-dx-1') as HTMLInputElement;
    replace.click(); fixture.detectChanges();
    expect(component().form.controls.service_id.value).toBe('s-1');
    api.update.and.returnValue(of(entry({ diagnosis: 'Caries profunda' })));
    submit();
    expect(api.update).toHaveBeenCalledWith('dx-1', { piece: 16, condition: 'caries', surfaces: ['O'], diagnosis: 'Caries profunda', service_id: 's-1' });
  });

  it('shows server field errors and keeps the dialog open', () => {
    fixture.detectChanges();
    component().setup(makeCatalog(), 'add', { finding: { piece: 16, condition: 'caries', surfaces: ['O'], diagnosis: 'Caries oclusal' } });
    const failure: PlanFailure = { message: 'Revisa los datos marcados.', code: '', status: 400, reason: null, proformaId: null,
      fields: { diagnosis: 'Ya existe este diagnóstico.' }, items: [] };
    api.create.and.returnValue(throwError(() => failure));
    submit();
    expect(root().textContent).toContain('Ya existe este diagnóstico.');
    expect(modal.close).not.toHaveBeenCalled();
  });

  it('keeps the current inactive service as a labelled option when editing', () => {
    fixture.detectChanges();
    component().setup(makeCatalog(), 'edit', { entry: entry({ service: { id: 's-9', name: 'Viejo', price: '1.00', active: false } }) });
    expect(component().serviceOptions.map(option => option.label)).toEqual(['Resina', 'Endodoncia', 'Viejo (inactivo)']);
  });
});
