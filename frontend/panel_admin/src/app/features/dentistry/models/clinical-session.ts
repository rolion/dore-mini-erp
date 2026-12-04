import { tr } from '../../../core/i18n/translate';

/** Sesión clínica de una atención (PB-ODO-004): borrador → confirmada (inmutable, solo enmiendas). */
export type SessionStatus = 'draft' | 'confirmed';
export type Progress = 'continues' | 'completes';
export type WriteBlockReason = 'no_practitioner' | 'practitioner_inactive' | 'no_specialty';
export type IneligibleReason = 'not_found' | 'plan_not_confirmed' | 'item_closed' | 'no_proforma' | 'line_missing'
  | 'proforma_not_presented' | 'pending' | 'rejected';

export const PROCEDURE_MAX = 150;
export const NOTES_MAX = 2000;
export const RESULT_MAX = 500;
export const AMEND_REASON_MAX = 500;

export interface AmendableContent {
  surfaces: string[];
  procedure: string;
  notes: string;
  result: string;
}

export interface Amendment {
  id: string;
  reason: string;
  author_name: string;
  created_at: string;
  before: AmendableContent;
  after: AmendableContent;
}

export interface SessionIntervention extends AmendableContent {
  id: string;
  item_id: string | null;
  lineage_id: string;
  piece: number | null;
  progress: Progress;
  amendments_count: number;
  description: string;
  plan_id: string | null;
  plan_number: string;
  original?: AmendableContent;
  amendments?: Amendment[];
}

export interface ClinicalSession {
  id: string;
  encounter_id: string;
  appointment_id: string;
  appointment_code?: string | null;
  status: SessionStatus;
  attended_at: string;
  professional: { id: string; name: string } | null;
  created_by_name: string;
  created_at: string | null;
  confirmed_by_name: string;
  confirmed_at: string | null;
  interventions: SessionIntervention[];
}

export interface SessionView {
  session: ClinicalSession | null;
  can_write: boolean;
  write_block_reason: WriteBlockReason | null;
  practitioner: { id: string; name: string } | null;
  encounter_status: 'in_progress' | 'finished' | 'cancelled';
}

export interface InterventionInput {
  item_id: string;
  surfaces: string[];
  procedure: string;
  notes: string;
  result: string;
  progress: Progress;
}

export interface SessionInput {
  attended_at: string;
  interventions: InterventionInput[];
}

export interface AmendInput {
  reason: string;
  surfaces?: string[];
  procedure?: string;
  notes?: string;
  result?: string;
}

export interface EvolutionPage {
  count: number;
  next: string | null;
  previous: string | null;
  can_write: boolean;
  results: ClinicalSession[];
}

export interface IneligibleItem {
  item_id: string;
  reason: IneligibleReason;
  proforma_id: string | null;
}

export interface SessionFailure {
  message: string;
  code: string;
  status: number;
  fields: Record<string, string>;
  interventions: Record<string, string>[];
  ineligible: IneligibleItem[];
}

export const AMENDABLE_FIELDS: (keyof AmendableContent)[] = ['surfaces', 'procedure', 'notes', 'result'];

export function progressLabel(progress: Progress): string {
  return tr(`DENTISTRY.SESSION.AVANCE_${progress.toUpperCase()}`);
}

export function progressTone(progress: Progress): string {
  return progress === 'completes' ? 'bg-success-subtle text-success-emphasis' : 'bg-primary-subtle text-primary-emphasis';
}

export function blockReasonLabel(reason: WriteBlockReason | null): string {
  return reason ? tr(`DENTISTRY.SESSION.BLOQUEO_${reason.toUpperCase()}`) : '';
}

export function ineligibleLabel(reason: IneligibleReason): string {
  return tr(`DENTISTRY.SESSION.NO_ELEGIBLE_${reason.toUpperCase()}`);
}

/** «16-MO» o «Servicio general». */
export function pieceText(piece: number | null, surfaces: string[]): string {
  if (piece === null) return tr('DENTISTRY.PLANS.SERVICIO_GENERAL');
  return surfaces.length ? `${piece}-${surfaces.join('')}` : String(piece);
}

/** Campos que cambió una enmienda (para mostrar antes / después solo de esos). */
export function changedFields(amendment: Amendment): (keyof AmendableContent)[] {
  return AMENDABLE_FIELDS.filter(field => JSON.stringify(amendment.before[field]) !== JSON.stringify(amendment.after[field]));
}

export function fieldLabel(field: keyof AmendableContent): string {
  return tr(`DENTISTRY.SESSION.CAMPO_${field.toUpperCase()}`);
}

export function fieldValue(content: AmendableContent, field: keyof AmendableContent): string {
  const value = content[field];
  return Array.isArray(value) ? value.join('') : value;
}
