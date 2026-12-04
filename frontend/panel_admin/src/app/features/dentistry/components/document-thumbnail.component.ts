import { Component, DestroyRef, Input, OnChanges, OnDestroy, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { TranslatePipe } from '@ngx-translate/core';
import { Subscription } from 'rxjs';
import { ClinicalDocument, formatLabel, isImage } from '../models/clinical-document';
import { ClinicalDocumentsApiService } from '../services/clinical-documents-api.service';

/** Miniatura autenticada: la imagen se pide como Blob a la API; un PDF (o un fallo) muestra el ícono del formato. */
@Component({
  selector: 'app-document-thumbnail',
  imports: [TranslatePipe],
  styles: [`
    :host { display: block; }
    .thumb { aspect-ratio: 4 / 3; overflow: hidden; }
    .thumb img { width: 100%; height: 100%; object-fit: cover; }
    .thumb i { font-size: 2.5rem; }
  `],
  template: `
    <div class="thumb bg-body-tertiary d-flex align-items-center justify-content-center rounded-top" [class.placeholder-glow]="loading">
      @if (url) {
        <img [src]="url" [alt]="document.current.title">
      } @else if (loading) {
        <span class="placeholder w-100 h-100" [attr.aria-label]="'COMMON.CARGANDO' | translate"></span>
      } @else {
        <span class="text-muted d-flex flex-column align-items-center">
          <i [class]="pdf ? 'far fa-file-pdf' : 'far fa-image'" aria-hidden="true"></i>
          <small>{{ format }}</small>
        </span>
      }
    </div>`,
})
export class DocumentThumbnailComponent implements OnChanges, OnDestroy {
  private api = inject(ClinicalDocumentsApiService);
  private destroyRef = inject(DestroyRef);
  private request: Subscription | null = null;

  @Input({ required: true }) document!: ClinicalDocument;
  url = '';
  loading = false;

  get pdf(): boolean {
    return !isImage(this.document.current.content_type);
  }

  get format(): string {
    return formatLabel(this.document.current.content_type);
  }

  ngOnChanges(): void {
    this.release();
    if (this.pdf) return;
    this.loading = true;
    this.request = this.api.file(this.document.id, this.document.current.id).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: blob => { this.url = URL.createObjectURL(blob); this.loading = false; },
      error: () => this.loading = false,
    });
  }

  ngOnDestroy(): void {
    this.release();
  }

  private release(): void {
    this.request?.unsubscribe();
    if (this.url) URL.revokeObjectURL(this.url);
    this.url = '';
  }
}
