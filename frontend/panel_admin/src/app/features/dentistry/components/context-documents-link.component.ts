import { Component, DestroyRef, Input, OnChanges, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { Subscription } from 'rxjs';
import { LinkType } from '../models/clinical-document';
import { ClinicalDocumentsApiService } from '../services/clinical-documents-api.service';

/** «Documentos (n)» y «Adjuntar» desde una atención, un plan o una evaluación (DDR pantalla 5; AC-11, UI-05). */
@Component({
  selector: 'app-context-documents-link',
  imports: [RouterLink, TranslatePipe],
  template: `
    @if (patientId && linkId) {
    <span class="d-inline-flex flex-wrap align-items-center gap-2">
      <a class="btn btn-sm btn-light" [routerLink]="route" [queryParams]="{ link_type: linkType, link_id: linkId }">
        <i class="far fa-folder-open me-1" aria-hidden="true"></i>{{ 'DENTISTRY.DOCUMENTS.DOCUMENTOS_N' | translate: { count: count ?? '…' } }}</a>
      @if (canAttach) {
      <a class="btn btn-sm btn-light" [routerLink]="route" [queryParams]="{ link_type: linkType, link_id: linkId, upload: 1 }">
        <i class="fas fa-paperclip me-1" aria-hidden="true"></i>{{ 'DENTISTRY.DOCUMENTS.ADJUNTAR' | translate }}</a>
      }
    </span>
    }`,
})
export class ContextDocumentsLinkComponent implements OnChanges {
  private api = inject(ClinicalDocumentsApiService);
  private destroyRef = inject(DestroyRef);
  private request: Subscription | null = null;

  @Input({ required: true }) patientId = '';
  @Input({ required: true }) linkType!: LinkType;
  @Input({ required: true }) linkId = '';
  @Input() canAttach = true;

  count: number | null = null;

  get route(): unknown[] {
    return ['/pocketbiz/dentistry/patients', this.patientId, 'documents'];
  }

  ngOnChanges(): void {
    this.request?.unsubscribe();
    this.count = null;
    if (!this.patientId || !this.linkId) return;
    this.request = this.api.list(this.patientId, { type: '', studyFrom: '', studyTo: '', linkType: this.linkType, linkId: this.linkId, page: 1, pageSize: 1 })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({ next: page => this.count = page.count, error: () => this.count = null });
  }
}
