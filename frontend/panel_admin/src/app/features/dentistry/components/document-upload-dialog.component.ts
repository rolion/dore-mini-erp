import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { NgbActiveModal } from '@ng-bootstrap/ng-bootstrap';
import { TranslatePipe } from '@ngx-translate/core';
import { Observable, Subscription } from 'rxjs';
import { tr } from '../../../core/i18n/translate';
import {
  ClinicalDocument, DOC_TYPES, DocType, DocumentFailure, DocumentLink, FilePolicy, LINK_TYPES, LinkType, UploadEvent,
  docTypeLabel, formatSize, linkLabel,
} from '../models/clinical-document';
import { ClinicalDocumentsApiService } from '../services/clinical-documents-api.service';

export const TITLE_MAX = 120;
export const DESCRIPTION_MAX = 1000;

function today(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}

export interface UploadDialogSetup {
  patientId: string;
  policy: FilePolicy;
  links?: DocumentLink[];
  /** Vínculo precargado cuando se llega desde una atención, un plan o una evaluación. */
  presetLink?: { type: LinkType; id: string } | null;
  /** Reemplazo: documento cuya versión vigente se sustituye (tipo y vínculo no cambian). */
  replacing?: ClinicalDocument | null;
}

/** Adjuntar o reemplazar un documento clínico (DDR §3): política visible, progreso y reintento sin perder datos. */
@Component({
  selector: 'app-document-upload-dialog',
  imports: [ReactiveFormsModule, TranslatePipe],
  templateUrl: './document-upload-dialog.component.html',
})
export class DocumentUploadDialogComponent {
  private api = inject(ClinicalDocumentsApiService);
  private destroyRef = inject(DestroyRef);
  readonly modal = inject(NgbActiveModal);

  readonly titleMax = TITLE_MAX;
  readonly descriptionMax = DESCRIPTION_MAX;
  readonly docTypes = DOC_TYPES;
  readonly typeLabel = docTypeLabel;
  readonly linkText = linkLabel;
  readonly today = today();
  readonly form = inject(FormBuilder).nonNullable.group({
    title: ['', [Validators.required, Validators.maxLength(TITLE_MAX)]],
    doc_type: ['RADIOGRAPH' as DocType, Validators.required],
    study_date: [today(), Validators.required],
    description: ['', Validators.maxLength(DESCRIPTION_MAX)],
    link: [''],
  });

  patientId = '';
  policy: FilePolicy = { formats: [], max_bytes: 0 };
  links: DocumentLink[] = [];
  replacing: ClinicalDocument | null = null;
  file: File | null = null;
  fileError = '';
  error = '';
  fieldErrors: Record<string, string> = {};
  uploading = false;
  percent = 0;
  private request: Subscription | null = null;

  setup(options: UploadDialogSetup): void {
    this.patientId = options.patientId;
    this.policy = options.policy;
    this.links = options.links ?? [];
    this.replacing = options.replacing ?? null;
    if (this.replacing) {
      const current = this.replacing.current;
      this.form.patchValue({ title: current.title, doc_type: this.replacing.doc_type, study_date: current.study_date,
        description: current.description });
      this.form.controls.doc_type.disable();
      this.form.controls.link.disable();
    } else if (options.presetLink) {
      this.form.controls.link.setValue(`${options.presetLink.type}:${options.presetLink.id}`);
    }
  }

  get extensions(): string {
    return [...new Set(this.policy.formats.map(f => f.extension === 'jpeg' ? 'jpg' : f.extension))].map(e => e.toUpperCase()).join(', ');
  }

  get accept(): string {
    return this.policy.formats.map(f => `.${f.extension}`).join(',');
  }

  get maxSize(): string {
    return formatSize(this.policy.max_bytes);
  }

  get dialogTitle(): string {
    return tr(this.replacing ? 'DENTISTRY.DOCUMENTS.REEMPLAZAR_TITULO' : 'DENTISTRY.DOCUMENTS.ADJUNTAR_TITULO');
  }

  get descriptionCount(): string | null {
    const length = this.form.controls.description.value.length;
    return length >= DESCRIPTION_MAX * 0.8 ? `${length} / ${DESCRIPTION_MAX}` : null;
  }

  fileChosen(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.file = input.files?.[0] ?? null;
    this.fileError = this.file ? this.checkFile(this.file) : '';
    this.error = '';
  }

  /** Comodidad para la persona; el servidor vuelve a validar formato y tamaño (AC-08). */
  checkFile(file: File): string {
    const extension = file.name.includes('.') ? file.name.split('.').pop()!.toLowerCase() : '';
    if (!this.policy.formats.some(f => f.extension === extension)) return tr('DENTISTRY.DOCUMENTS.E_FORMATO', { formats: this.extensions });
    if (file.size === 0) return tr('DENTISTRY.DOCUMENTS.E_VACIO');
    if (file.size > this.policy.max_bytes) return tr('DENTISTRY.DOCUMENTS.E_TAMANO', { max: this.maxSize });
    return '';
  }

  linkValue(link: DocumentLink): string {
    return `${link.type}:${link.id}`;
  }

  readonly linkGroups: readonly LinkType[] = LINK_TYPES;

  groupLabel(type: LinkType): string {
    return tr(`DENTISTRY.DOCUMENTS.GRUPO_${type.toUpperCase()}`);
  }

  linksOf(type: LinkType): DocumentLink[] {
    return this.links.filter(link => link.type === type);
  }

  invalid(name: 'title' | 'study_date' | 'description'): boolean {
    const control = this.form.controls[name];
    return (control.invalid && control.touched) || !!this.fieldErrors[name];
  }

  save(): void {
    if (this.uploading) return;  // sin doble envío (AC-09)
    this.form.markAllAsTouched();
    if (!this.file) this.fileError = tr('DENTISTRY.DOCUMENTS.E_FILE_REQUERIDO');
    if (this.form.invalid || !this.file || this.fileError) {
      this.error = tr('DENTISTRY.DOCUMENTS.ERR_REVISA');
      return;
    }
    const value = this.form.getRawValue();
    const metadata = { title: value.title.trim(), study_date: value.study_date, description: value.description.trim() };
    let call: Observable<UploadEvent>;
    if (this.replacing) {
      call = this.api.replace(this.replacing.id, this.file, metadata, this.replacing.current.version);
    } else {
      const [linkType, linkId] = value.link ? value.link.split(':') : ['', ''];
      call = this.api.upload(this.patientId, this.file, { ...metadata, doc_type: value.doc_type, link_type: linkType as LinkType | '', link_id: linkId });
    }
    this.uploading = true;
    this.percent = 0;
    this.error = '';
    this.fieldErrors = {};
    this.request = call.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: event => event.kind === 'progress' ? this.percent = event.percent : this.done(event.document),
      // Archivo y datos se conservan para reintentar (AC-09).
      error: (failure: DocumentFailure) => {
        this.uploading = false;
        this.error = failure.message;
        this.fieldErrors = failure.fields;
      },
    });
  }

  cancel(): void {
    this.request?.unsubscribe();
    this.modal.dismiss();
  }

  private done(document: ClinicalDocument): void {
    this.uploading = false;
    this.modal.close(document);
  }
}
