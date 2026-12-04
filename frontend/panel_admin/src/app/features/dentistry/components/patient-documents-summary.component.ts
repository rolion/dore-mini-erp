import { Component, DestroyRef, Input, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { finalize } from 'rxjs';
import { ClinicalDocument, DocumentFailure, docTypeLabel } from '../models/clinical-document';
import { ClinicalDocumentsApiService } from '../services/clinical-documents-api.service';
import { DocumentThumbnailComponent } from './document-thumbnail.component';

/** Tarjeta «Documentos» de la ficha del paciente: últimos 4 vigentes, total y accesos (DDR pantalla 1; UI-04). */
@Component({
  selector: 'app-patient-documents-summary',
  imports: [RouterLink, TranslatePipe, DocumentThumbnailComponent],
  template: `
    <div class="card shadow-sm border-0 mb-4">
      <div class="card-body">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
          <h5 class="card-title mb-0">{{ 'DENTISTRY.DOCUMENTS.TITULO' | translate }}
            @if (count) { <small class="text-muted">({{ count }})</small> }</h5>
          <div class="d-flex flex-wrap gap-2">
            <a class="btn btn-sm btn-light" [routerLink]="['/pocketbiz/dentistry/patients', patientId, 'documents']">{{ 'DENTISTRY.DOCUMENTS.VER_TODOS' | translate }}</a>
            @if (active) {
              <a class="btn btn-sm btn-primary" [routerLink]="['/pocketbiz/dentistry/patients', patientId, 'documents']" [queryParams]="{ upload: 1 }">{{ 'DENTISTRY.DOCUMENTS.ADJUNTAR_DOCUMENTO' | translate }}</a>
            }
          </div>
        </div>
        @if (loading) { <p role="status" class="mb-0">{{ 'COMMON.CARGANDO' | translate }}</p> }
        @if (error) { <p class="alert alert-danger mb-0" role="alert">{{ error }}</p> }
        @if (!loading && !error && !items.length) { <p class="text-muted mb-0">{{ 'DENTISTRY.DOCUMENTS.SIN_DOCUMENTOS' | translate }}</p> }
        @if (items.length) {
          <div class="row row-cols-2 row-cols-md-4 g-2">
            @for (doc of items; track doc.id) {
              <div class="col">
                <a class="card h-100 border text-reset text-decoration-none" [routerLink]="['/pocketbiz/dentistry/documents', doc.id]">
                  <app-document-thumbnail [document]="doc" />
                  <div class="card-body p-2">
                    <small class="d-block fw-semibold text-truncate">{{ doc.current.title }}</small>
                    <small class="text-muted">{{ typeLabel(doc.doc_type) }}</small>
                  </div>
                </a>
              </div>
            }
          </div>
        }
      </div>
    </div>`,
})
export class PatientDocumentsSummaryComponent implements OnInit {
  private api = inject(ClinicalDocumentsApiService);
  private destroyRef = inject(DestroyRef);

  @Input({ required: true }) patientId = '';
  @Input() active = true;

  readonly typeLabel = docTypeLabel;
  items: ClinicalDocument[] = [];
  count = 0;
  loading = true;
  error = '';

  ngOnInit(): void {
    this.api.list(this.patientId, { type: '', studyFrom: '', studyTo: '', linkType: '', linkId: '', page: 1, pageSize: 4 })
      .pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading = false))
      .subscribe({
        next: page => { this.items = page.results; this.count = page.count; },
        error: (failure: DocumentFailure) => this.error = failure.message,
      });
  }
}
