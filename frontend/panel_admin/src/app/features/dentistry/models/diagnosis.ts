import { SurfaceCode } from './odontogram';

/** Servicio del catálogo tal como lo devuelve la API de diagnósticos. */
export interface ServiceRef {
  id: string;
  name: string;
  price: string;
  active: boolean;
}

/** Entrada del catálogo de diagnósticos: pieza + condición + superficies, con servicio opcional (PB-ODO-003 v2). */
export interface Diagnosis {
  id: string;
  piece: number;
  condition: string;
  surfaces: SurfaceCode[];
  diagnosis: string;
  service: ServiceRef | null;
}

export interface DiagnosisInput {
  piece: number;
  condition: string;
  surfaces: SurfaceCode[];
  diagnosis: string;
  service_id: string | null;
}

export interface DiagnosisFilters {
  piece: number | null;
  condition: string;
  q: string;
  page: number;
  pageSize?: number;
}

export interface DiagnosisImportResult {
  created: number;
  existing: number;
  skipped: { row: number; reason: string }[];
  services_not_found: string[];
  services_created: string[];
  specialties_created: string[];
}

/** Datos fijos de un hallazgo cuando el diálogo se abre desde el odontograma. */
export interface FindingContext {
  piece: number;
  condition: string;
  surfaces: SurfaceCode[];
  diagnosis: string;
}

/** Texto normalizado como en el servidor: espacios simples, sin extremos, minúsculas. */
export function normalizeDiagnosis(text: string): string {
  return text.split(/\s+/).filter(Boolean).join(' ').toLowerCase();
}

const SURFACE_ORDER: SurfaceCode[] = ['M', 'D', 'V', 'O', 'I', 'P', 'L'];

export function sortSurfaces(surfaces: readonly SurfaceCode[]): SurfaceCode[] {
  return [...new Set(surfaces)].sort((a, b) => SURFACE_ORDER.indexOf(a) - SURFACE_ORDER.indexOf(b));
}

/** Entradas de la misma pieza, condición y superficies exactas (INV-11). */
export function diagnosesFor(entries: readonly Diagnosis[], piece: number, condition: string,
  surfaces: readonly SurfaceCode[]): Diagnosis[] {
  const wanted = sortSurfaces(surfaces).join('');
  return entries.filter(entry => entry.piece === piece && entry.condition === condition
    && sortSurfaces(entry.surfaces).join('') === wanted);
}
