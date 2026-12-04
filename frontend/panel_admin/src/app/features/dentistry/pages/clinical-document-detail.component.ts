import { Component, DestroyRef, OnDestroy, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { NgbModal } from '@ng-bootstrap/ng-bootstrap';
import { TranslatePipe } from '@ngx-translate/core';
import { Subscription, finalize } from 'rxjs';
import { tr } from '../../../core/i18n/translate';
import { DocumentUploadDialogComponent } from '../components/document-upload-dialog.component';
import {
  ClinicalDocument, DocumentFailure, DocumentLink, DocumentVersion, docTypeLabel, formatDate, formatLabel, formatSize,
  isImage, linkLabel,
} from '../models/clinical-document';
import { ClinicalDocumentsApiService } from '../services/clinical-documents-api.service';

/** Detalle de un documento clínico: vista previa autorizada, metadatos e historial de versiones (DDR pantalla 4). */
@Component({
  selector: 'app-clinical-document-detail',
  imports: [RouterLink, TranslatePipe],
  templateUrl: './clinical-document-detail.component.html',
  styleUrl: './clinical-document-detail.component.scss',
})
export class ClinicalDocumentDetailComponent implements OnInit, OnDestroy {
  private api = inject(ClinicalDocumentsApiService);
  private route = inject(ActivatedRoute);
  private modal = inject(NgbModal);
  private sanitizer = inject(DomSanitizer);
  private destroyRef = inject(DestroyRef);
  private previewRequest: Subscription | null = null;
  private previewBlobUrl = '';

  readonly typeLabel = docTypeLabel;
  readonly linkText = linkLabel;
  readonly date = formatDate;
  readonly size = formatSize;
  readonly format = formatLabel;

  document: ClinicalDocument | null = null;
  /** Versión mostrada en la vista previa (por defecto, la vigente). */
  shown: DocumentVersion | null = null;
  imageUrl = '';
  pdfUrl: SafeResourceUrl | null = null;
  previewLoading = false;
  previewFailed = false;
  loading = true;
  error = '';
  success = '';
  downloadError = '';
  downloading = '';

  get versions(): DocumentVersion[] {
    return this.document?.versions ?? [];
  }

  get canWrite(): boolean {
    return this.document?.patient_active !== false;
  }

  get isCurrentShown(): boolean {
    return !!this.document && this.shown?.id === this.document.current.id;
  }

  ngOnInit(): void {
    this.load();
  }

  ngOnDestroy(): void {
    this.releasePreview();
  }

  load(): void {
    const id = this.route.snapshot.paramMap.get('documentId') ?? '';
    this.loading = true;
    this.error = '';
    this.api.get(id).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading = false)).subscribe({
      next: document => { this.document = document; this.show(document.current); },
      error: (failure: DocumentFailure) => this.error = failure.message,
    });
  }

  linkRoute(link: DocumentLink): unknown[] {
    if (link.type === 'treatment_plan') return ['/pocketbiz/dentistry/treatment-plans', link.id];
    if (link.type === 'evaluation') return ['/pocketbiz/dentistry/patients', this.document!.customer_id, 'odontogram'];
    return ['/pocketbiz/dentistry/patients', this.document!.customer_id, 'documents'];
  }

  linkQuery(link: DocumentLink): Record<string, string> | null {
    return link.type === 'encounter' ? { link_type: 'encounter', link_id: link.id } : null;
  }

  /** Vista previa por la API autenticada (Blob → Object URL); si falla, se ofrece la descarga (AC-10). */
  show(version: DocumentVersion): void {
    if (!this.document) return;
    this.releasePreview();
    this.shown = version;
    this.previewFailed = false;
    this.previewLoading = true;
    this.previewRequest = this.api.file(this.document.id, version.id).pipe(takeUntilDestroyed(this.destroyRef),
      finalize(() => this.previewLoading = false)).subscribe({
      next: blob => {
        this.previewBlobUrl = URL.createObjectURL(new Blob([blob], { type: version.content_type }));
        if (isImage(version.content_type)) this.imageUrl = this.previewBlobUrl;
        else this.pdfUrl = this.sanitizer.bypassSecurityTrustResourceUrl(this.previewBlobUrl);
      },
      error: () => this.previewFailed = true,
    });
  }

  previewError(): void {
    this.previewFailed = true;
    this.imageUrl = '';
  }

  download(version: DocumentVersion): void {
    if (!this.document || this.downloading) return;
    this.downloading = version.id;
    this.downloadError = '';
    this.api.file(this.document.id, version.id, 'attachment').pipe(takeUntilDestroyed(this.destroyRef),
      finalize(() => this.downloading = '')).subscribe({
      next: blob => {
        const url = URL.createObjectURL(blob);
        const anchor = window.document.createElement('a');
        anchor.href = url;
        anchor.download = version.original_filename;
        anchor.click();
        setTimeout(() => URL.revokeObjectURL(url));
      },
      error: (failure: DocumentFailure) => this.downloadError = failure.message,
    });
  }

  replace(): void {
    const document = this.document;
    if (!document || !this.canWrite) return;
    this.api.policy().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: policy => {
        const ref = this.modal.open(DocumentUploadDialogComponent, { centered: true, backdrop: 'static', size: 'lg' });
        (ref.componentInstance as DocumentUploadDialogComponent).setup({ patientId: document.customer_id, policy, replacing: document });
        ref.result.then((updated: ClinicalDocument) => {
          this.document = updated;
          this.success = tr('DENTISTRY.DOCUMENTS.REEMPLAZADO', { version: updated.current.version });
          this.show(updated.current);
        }, () => undefined);
      },
      error: (failure: DocumentFailure) => this.error = failure.message,
    });
  }

  private releasePreview(): void {
    this.previewRequest?.unsubscribe();
    if (this.previewBlobUrl) URL.revokeObjectURL(this.previewBlobUrl);
    this.previewBlobUrl = '';
    this.imageUrl = '';
    this.pdfUrl = null;
  }
}
