import { tr } from '../../../core/i18n/translate';

/** Documentos clínicos del expediente (PB-ODO-005). */
export const DOC_TYPES = ['RADIOGRAPH', 'CLINICAL_PHOTO', 'CONSENT', 'REPORT', 'PRESCRIPTION', 'OTHER'] as const;
export type DocType = typeof DOC_TYPES[number];

export const LINK_TYPES = ['encounter', 'treatment_plan', 'evaluation'] as const;
export type LinkType = typeof LINK_TYPES[number];
export type LinkFilter = LinkType | 'none' | '';

export interface DocumentLink {
  type: LinkType;
  id: string;
  label: string;
  date: string | null;
}

export interface DocumentVersion {
  id: string;
  version: number;
  title: string;
  study_date: string;
  description: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  uploaded_by_name: string;
  uploaded_at: string;
  replaces_id: string | null;
}

export interface ClinicalDocument {
  id: string;
  customer_id: string;
  doc_type: DocType;
  link: DocumentLink | null;
  versions_count: number;
  current: DocumentVersion;
  created_at: string;
  versions?: DocumentVersion[];
  patient_active?: boolean;
}

export interface FilePolicy {
  formats: { extension: string; content_type: string; preview: boolean }[];
  max_bytes: number;
}

export interface DocumentFilters {
  type: DocType | '';
  studyFrom: string;
  studyTo: string;
  linkType: LinkFilter;
  linkId: string;
  page: number;
  pageSize?: number;
}

export interface DocumentMetadata {
  title: string;
  study_date: string;
  description: string;
}

export interface NewDocument extends DocumentMetadata {
  doc_type: DocType;
  link_type: LinkType | '';
  link_id: string;
}

export interface DocumentFailure {
  status: number;
  code: string;
  message: string;
  fields: Record<string, string>;
}

/** Progreso de una subida: `progress` (0-100) mientras sube; `done` con el documento al terminar. */
export type UploadEvent = { kind: 'progress'; percent: number } | { kind: 'done'; document: ClinicalDocument };

export function docTypeLabel(type: string): string {
  return tr(`DENTISTRY.DOCUMENTS.TYPE_${type}`);
}

/** «Atención 12/11/2026», «Plan PT-0004 v2», «Evaluación #3». */
export function linkLabel(link: DocumentLink | null): string {
  if (!link) return tr('DENTISTRY.DOCUMENTS.SIN_VINCULO');
  const kind = tr(`DENTISTRY.DOCUMENTS.LINK_${link.type.toUpperCase()}`);
  return [kind, link.label, link.date ? formatDate(link.date) : ''].filter(Boolean).join(' ');
}

export function formatDate(iso: string): string {
  const [year, month, day] = iso.slice(0, 10).split('-');
  return year && month && day ? `${day}/${month}/${year}` : iso;
}

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function isImage(contentType: string): boolean {
  return contentType === 'image/jpeg' || contentType === 'image/png';
}

export function formatLabel(contentType: string): string {
  return contentType === 'application/pdf' ? 'PDF' : contentType === 'image/png' ? 'PNG' : 'JPG';
}
