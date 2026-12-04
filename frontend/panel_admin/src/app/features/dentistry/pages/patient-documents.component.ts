import { Component, DestroyRef, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { NgbModal } from '@ng-bootstrap/ng-bootstrap';
import { TranslatePipe } from '@ngx-translate/core';
import { finalize, forkJoin } from 'rxjs';
import { tr } from '../../../core/i18n/translate';
import { DocumentThumbnailComponent } from '../components/document-thumbnail.component';
import { DocumentUploadDialogComponent } from '../components/document-upload-dialog.component';
import {
  ClinicalDocument, DOC_TYPES, DocType, DocumentFailure, DocumentFilters, DocumentLink, LINK_TYPES, LinkFilter, LinkType,
  docTypeLabel, formatDate, linkLabel,
} from '../models/clinical-document';
import { Patient } from '../models/patient';
import { ClinicalDocumentsApiService } from '../services/clinical-documents-api.service';
import { DentistryApiService } from '../services/dentistry-api.service';

const PAGE_SIZE = 12;

/** Documentos del paciente: galería con filtros en la URL y carga en diálogo (DDR pantallas 2-3; AC-07, AC-11). */
@Component({
  selector: 'app-patient-documents',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe, DocumentThumbnailComponent],
  templateUrl: './patient-documents.component.html',
})
export class PatientDocumentsComponent implements OnInit {
  private api = inject(ClinicalDocumentsApiService);
  private patients = inject(DentistryApiService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private modal = inject(NgbModal);
  private destroyRef = inject(DestroyRef);

  readonly docTypes = DOC_TYPES;
  readonly linkTypes = LINK_TYPES;
  readonly typeLabel = docTypeLabel;
  readonly linkText = linkLabel;
  readonly date = formatDate;
  readonly filters = inject(FormBuilder).nonNullable.group({
    type: ['' as DocType | ''],
    studyFrom: [''],
    studyTo: [''],
    linkType: ['' as LinkFilter],
  });

  patientId = '';
  patient: Patient | null = null;
  /** Vínculo concreto recibido por contexto (atención, plan o evaluación). */
  contextLink: { type: LinkType; id: string } | null = null;
  links: DocumentLink[] = [];
  rows: ClinicalDocument[] = [];
  count = 0;
  page = 1;
  loading = true;
  error = '';
  success = '';

  get pages(): number {
    return Math.max(1, Math.ceil(this.count / PAGE_SIZE));
  }

  get canWrite(): boolean {
    return !!this.patient?.active;
  }

  get hasFilters(): boolean {
    const value = this.filters.getRawValue();
    return !!(value.type || value.studyFrom || value.studyTo || value.linkType || this.contextLink);
  }

  get contextLabel(): string {
    if (!this.contextLink) return '';
    const known = this.links.find(link => link.type === this.contextLink!.type && link.id === this.contextLink!.id);
    return linkLabel(known ?? { ...this.contextLink, label: '', date: null });
  }

  linkTypeLabel(type: LinkType): string {
    return tr(`DENTISTRY.DOCUMENTS.GRUPO_${type.toUpperCase()}`);
  }

  ngOnInit(): void {
    this.patientId = this.route.snapshot.paramMap.get('id') ?? '';
    forkJoin({ patient: this.patients.get(this.patientId), links: this.api.links(this.patientId) })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: ({ patient, links }) => {
          this.patient = patient;
          this.links = links;
          if (this.route.snapshot.queryParamMap.get('upload') === '1' && this.canWrite) this.openUpload();
        },
        error: () => undefined,  // la lista informa el error; la cabecera queda sin nombre
      });
    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(params => this.load(params));
  }

  private load(params: ParamMap): void {
    const linkType = (params.get('link_type') ?? '') as LinkFilter;
    const linkId = params.get('link_id') ?? '';
    this.contextLink = linkType && linkType !== 'none' && linkId ? { type: linkType, id: linkId } : null;
    this.filters.setValue({
      type: (params.get('type') ?? '') as DocType | '', studyFrom: params.get('study_from') ?? '',
      studyTo: params.get('study_to') ?? '', linkType: this.contextLink ? '' : linkType,
    }, { emitEvent: false });
    this.page = Number(params.get('page')) || 1;
    const value = this.filters.getRawValue();
    const filters: DocumentFilters = {
      ...value, linkType: this.contextLink?.type ?? value.linkType, linkId: this.contextLink?.id ?? '',
      page: this.page, pageSize: PAGE_SIZE,
    };
    this.loading = true;
    this.error = '';
    this.api.list(this.patientId, filters).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading = false))
      .subscribe({
        next: page => { this.rows = page.results; this.count = page.count; },
        error: (failure: DocumentFailure) => { this.rows = []; this.count = 0; this.error = failure.message; },
      });
  }

  /** Los filtros viven en la URL para poder volver desde el detalle. */
  search(page = 1): void {
    const value = this.filters.getRawValue();
    const queryParams: Record<string, string | number | null> = {
      type: value.type || null, study_from: value.studyFrom || null, study_to: value.studyTo || null,
      link_type: this.contextLink?.type ?? (value.linkType || null), link_id: this.contextLink?.id ?? null,
      page: page > 1 ? page : null, upload: null,
    };
    void this.router.navigate([], { relativeTo: this.route, queryParams, replaceUrl: true });
  }

  retry(): void {
    this.load(this.route.snapshot.queryParamMap);
  }

  clearContext(): void {
    this.contextLink = null;
    this.search();
  }

  clear(): void {
    this.contextLink = null;
    this.filters.reset();
    this.search();
  }

  openUpload(): void {
    if (!this.canWrite) return;
    this.api.policy().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: policy => {
        const ref = this.modal.open(DocumentUploadDialogComponent, { centered: true, backdrop: 'static', size: 'lg' });
        (ref.componentInstance as DocumentUploadDialogComponent).setup({
          patientId: this.patientId, policy, links: this.links, presetLink: this.contextLink,
        });
        ref.result.then((document: ClinicalDocument) => {
          this.success = tr('DENTISTRY.DOCUMENTS.ADJUNTADO', { title: document.current.title });
          this.retry();
        }, () => undefined);
      },
      error: (failure: DocumentFailure) => this.error = failure.message,
    });
  }
}
