import { Component, DestroyRef, OnInit, TemplateRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { NgbModal } from '@ng-bootstrap/ng-bootstrap';
import { TranslatePipe } from '@ngx-translate/core';
import { finalize } from 'rxjs';
import { tr } from '../../../core/i18n/translate';
import { DiagnosisDialogComponent } from '../components/diagnosis-dialog.component';
import { Diagnosis, DiagnosisImportResult } from '../models/diagnosis';
import { DEFAULT_CATALOG_CONDITION_COLOR, OdontogramCatalog, OdontogramCondition, SurfaceCode } from '../models/odontogram';
import { PlanFailure } from '../models/treatment-plan';
import { DiagnosesApiService } from '../services/diagnoses-api.service';
import { OdontogramApiService } from '../services/odontogram-api.service';
import { conditionName, surfaceName } from '../services/odontogram-utils';

const PAGE_SIZE = 10;
const MAX_FILE_BYTES = 1024 * 1024;

/** Odontología → Diagnóstico: catálogo de diagnósticos por pieza, hallazgo y superficies, con importación CSV (UI-06/07). */
@Component({
  selector: 'app-diagnosis-list',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe],
  templateUrl: './diagnosis-list.component.html',
  styleUrl: './diagnosis-list.component.scss',
})
export class DiagnosisListComponent implements OnInit {
  private api = inject(DiagnosesApiService);
  private odontogramApi = inject(OdontogramApiService);
  private modal = inject(NgbModal);
  private destroyRef = inject(DestroyRef);

  readonly filters = inject(FormBuilder).nonNullable.group({ piece: '', condition: '', q: '' });

  catalog: OdontogramCatalog | null = null;
  rows: Diagnosis[] = [];
  count = 0;
  page = 1;
  loading = false;
  error = '';
  success = '';
  deleting: string | null = null;
  importFile: File | null = null;
  importError = '';
  importing = false;
  importResult: DiagnosisImportResult | null = null;
  private requestId = 0;

  ngOnInit(): void {
    this.odontogramApi.catalog().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: catalog => { this.catalog = catalog; },
      error: () => { this.error = tr('DENTISTRY.DIAGNOSES.ERR_CATALOGO'); },
    });
    this.search();
  }

  get teeth(): number[] {
    return this.catalog ? [...this.catalog.teeth.permanent, ...this.catalog.teeth.temporary] : [];
  }
  get conditions(): OdontogramCondition[] { return this.catalog?.conditions ?? []; }
  get pages(): number { return Math.max(1, Math.ceil(this.count / PAGE_SIZE)); }
  get hasFilters(): boolean {
    const raw = this.filters.getRawValue();
    return !!(raw.piece || raw.condition || raw.q.trim());
  }

  conditionLabel(code: string): string {
    const condition = this.conditions.find(item => item.code === code);
    return condition ? `${condition.abbr} · ${conditionName(this.catalog, code)}` : code;
  }
  conditionBadge(code: string): string {
    const color = this.conditions.find(item => item.code === code)?.color ?? DEFAULT_CATALOG_CONDITION_COLOR;
    const base = color.replace(/-subtle$/, '');
    return `badge bg-${base}-subtle text-${base}-emphasis`;
  }
  surfacesLabel(surfaces: SurfaceCode[]): string {
    return surfaces.length ? surfaces.map(code => `${code} · ${surfaceName(this.catalog, code)}`).join(', ')
      : tr('DENTISTRY.ODONTOGRAM.PIEZA_COMPLETA');
  }

  search(page = 1): void {
    this.page = page;
    const raw = this.filters.getRawValue();
    const requestId = ++this.requestId;
    this.loading = true;
    this.error = '';
    this.api.list({ piece: raw.piece ? Number(raw.piece) : null, condition: raw.condition, q: raw.q, page }).pipe(
      takeUntilDestroyed(this.destroyRef),
      finalize(() => { if (requestId === this.requestId) this.loading = false; }),
    ).subscribe({
      next: result => { if (requestId === this.requestId) { this.rows = result.results; this.count = result.count; } },
      error: (failure: PlanFailure) => {
        if (requestId !== this.requestId) return;
        if (failure.status === 404 && page > 1) this.search(1);
        else this.error = failure.status === 0 || failure.status >= 500 ? tr('DENTISTRY.DIAGNOSES.ERR_CARGAR') : failure.message;
      },
    });
  }

  clear(): void {
    this.filters.reset({ piece: '', condition: '', q: '' });
    this.search();
  }

  openDialog(entry?: Diagnosis): void {
    if (!this.catalog) return;
    const ref = this.modal.open(DiagnosisDialogComponent, { centered: true, backdrop: 'static', size: 'lg' });
    (ref.componentInstance as DiagnosisDialogComponent).setup(this.catalog, entry ? 'edit' : 'create', { entry });
    ref.result.then(() => {
      this.success = tr(entry ? 'DENTISTRY.DIAGNOSES.OK_ACTUALIZADO' : 'DENTISTRY.DIAGNOSES.OK_CREADO');
      this.search(entry ? this.page : 1);
    }, () => undefined);
  }

  confirmDelete(dialog: TemplateRef<unknown>, entry: Diagnosis): void {
    if (this.deleting) return;
    this.modal.open(dialog, { centered: true }).result.then(() => {
      this.deleting = entry.id;
      this.success = '';
      this.api.remove(entry.id).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => { this.deleting = null; })).subscribe({
        next: () => {
          this.success = tr('DENTISTRY.DIAGNOSES.OK_ELIMINADO');
          this.search(this.rows.length === 1 && this.page > 1 ? this.page - 1 : this.page);
        },
        error: (failure: PlanFailure) => { this.error = failure.message; },
      });
    }, () => undefined);
  }

  openImport(dialog: TemplateRef<unknown>): void {
    this.importFile = null;
    this.importError = '';
    this.importResult = null;
    this.modal.open(dialog, { centered: true, backdrop: 'static', size: 'lg' }).result.then(() => undefined, () => undefined);
  }

  fileChosen(files: FileList | null): void {
    const file = files?.item(0) ?? null;
    this.importResult = null;
    this.importError = '';
    this.importFile = null;
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.csv')) { this.importError = tr('DENTISTRY.DIAGNOSES.ERR_SOLO_CSV'); return; }
    if (file.size > MAX_FILE_BYTES) { this.importError = tr('DENTISTRY.DIAGNOSES.ERR_TAMANO'); return; }
    this.importFile = file;
  }

  /** Al terminar vacía el campo de archivo: el botón Importar queda deshabilitado hasta elegir otro archivo. */
  runImport(input?: HTMLInputElement): void {
    if (!this.importFile || this.importing) return;
    this.importing = true;
    this.importError = '';
    this.api.importCsv(this.importFile).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => { this.importing = false; })).subscribe({
      next: result => {
        this.importResult = result;
        this.importFile = null;
        if (input) input.value = '';
        if (result.created) this.search(1);
      },
      error: (failure: PlanFailure) => { this.importError = failure.fields['file'] || failure.message; },
    });
  }
}
