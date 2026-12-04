import { of } from 'rxjs';
import { ClinicalDocument, DocumentVersion, FilePolicy } from '../models/clinical-document';
import { ClinicalDocumentsApiService } from '../services/clinical-documents-api.service';

export const POLICY: FilePolicy = {
  formats: [
    { extension: 'jpg', content_type: 'image/jpeg', preview: true },
    { extension: 'jpeg', content_type: 'image/jpeg', preview: true },
    { extension: 'png', content_type: 'image/png', preview: true },
    { extension: 'pdf', content_type: 'application/pdf', preview: true },
  ],
  max_bytes: 10 * 1024 * 1024,
};

export function version(overrides: Partial<DocumentVersion> = {}): DocumentVersion {
  return {
    id: 'v1', version: 1, title: 'Panorámica', study_date: '2026-11-30', description: '', original_filename: 'pano.pdf',
    content_type: 'application/pdf', size_bytes: 2048, uploaded_by_name: 'Dra. Rojas', uploaded_at: '2026-12-01T10:00:00Z',
    replaces_id: null, ...overrides,
  };
}

export function clinicalDocument(overrides: Partial<ClinicalDocument> = {}): ClinicalDocument {
  const current = overrides.current ?? version();
  return {
    id: 'd1', customer_id: 'c1', doc_type: 'RADIOGRAPH', link: null, versions_count: 1, current,
    created_at: '2026-12-01T10:00:00Z', versions: [current], patient_active: true, ...overrides,
  };
}

export const EMPTY_PAGE = { count: 0, next: null, previous: null, results: [] };

/** Para pantallas que solo muestran el acceso a documentos: lista vacía sin peticiones HTTP. */
export function documentsStub(): Pick<ClinicalDocumentsApiService, 'list'> {
  return { list: () => of({ count: 0, next: null, previous: null, results: [] as ClinicalDocument[] }) };
}
