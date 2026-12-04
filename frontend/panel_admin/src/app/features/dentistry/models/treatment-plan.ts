import { tr } from '../../../core/i18n/translate';
import { conditionName } from '../services/odontogram-utils';

export type PlanStatus = 'draft' | 'confirmed' | 'superseded' | 'cancelled';
export type ClinicalStatus = 'planned' | 'in_progress' | 'completed' | 'cancelled';
export type AcceptanceState = 'accepted' | 'pending' | 'rejected';
export type AcceptanceReason = 'no_proforma' | 'line_missing' | 'proforma_not_presented' | 'pending' | 'rejected';
export type PlanAction = 'edit' | 'confirm' | 'cancel' | 'revision' | 'generate-proforma';
export type ItemAction = 'complete' | 'cancel';
export type ItemSource = 'manual' | 'suggested';
export type UnplannedReason = 'no_default' | 'service_inactive' | 'state_only';
export type SyncDecision = 'keep' | 'remove';

export const PLAN_STATUSES: PlanStatus[] = ['draft', 'confirmed', 'superseded', 'cancelled'];
export const NOTES_MAX = 2000;
export const OBSERVATIONS_MAX = 500;
export const REASON_MAX = 500;
export const MAX_PHASE = 20;
export const MAX_SESSIONS = 99;

/** Piezas FDI del catálogo del odontograma: permanentes 11-48 y temporales 51-85. */
export const PERMANENT_PIECES = [11, 12, 13, 14, 15, 16, 17, 18, 21, 22, 23, 24, 25, 26, 27, 28,
  31, 32, 33, 34, 35, 36, 37, 38, 41, 42, 43, 44, 45, 46, 47, 48];
export const TEMPORARY_PIECES = [51, 52, 53, 54, 55, 61, 62, 63, 64, 65, 71, 72, 73, 74, 75, 81, 82, 83, 84, 85];
export const SURFACE_CODES = ['M', 'D', 'V', 'O', 'I', 'P', 'L'];

/** Superficies que admite la pieza: M, D, V, I (anteriores) u O (posteriores) y P (superior) o L (inferior). */
export function validSurfaces(piece: number | null): string[] {
  if (piece === null) return [];
  const anterior = piece % 10 <= 3;
  const upper = [1, 2, 5, 6].includes(Math.floor(piece / 10));
  return ['M', 'D', 'V', anterior ? 'I' : 'O', upper ? 'P' : 'L'];
}

export function surfaceLabel(code: string): string {
  return tr(`DENTISTRY.PLANS.SUPERFICIE_${code}`);
}

/** Etiquetas y tonos: Bootstrap «subtle» con texto de énfasis (contraste AA, siempre con texto). */
export function planStatusLabel(status: PlanStatus): string {
  return tr(`DENTISTRY.PLANS.ESTADO_${status.toUpperCase()}`);
}

export function planTone(status: PlanStatus): string {
  const tone = { draft: 'warning', confirmed: 'primary', superseded: 'secondary', cancelled: 'danger' }[status];
  return `bg-${tone}-subtle text-${tone}-emphasis`;
}

export function clinicalLabel(status: ClinicalStatus): string {
  return tr(`DENTISTRY.PLANS.AVANCE_${status.toUpperCase()}`);
}

export function clinicalTone(status: ClinicalStatus): string {
  const tone = { planned: 'secondary', in_progress: 'primary', completed: 'success', cancelled: 'danger' }[status];
  return `bg-${tone}-subtle text-${tone}-emphasis`;
}

export function acceptanceLabel(state: AcceptanceState): string {
  return tr(`DENTISTRY.PLANS.ACEPT_${state.toUpperCase()}`);
}

export function acceptanceTone(state: AcceptanceState): string {
  const tone = { accepted: 'success', pending: 'warning', rejected: 'danger' }[state];
  return `bg-${tone}-subtle text-${tone}-emphasis`;
}

export function reasonLabel(reason: AcceptanceReason | null): string {
  return reason ? tr(`DENTISTRY.PLANS.MOTIVO_${reason.toUpperCase()}`) : '';
}

export interface Acceptance {
  state: AcceptanceState;
  reason: AcceptanceReason | null;
  proforma_id: string | null;
}

export interface ItemFinding {
  id: string | null;
  key: string;
  condition: string;
}

export interface PlanSession {
  id: string;
  encounter_id: string;
  appointment_id: string;
  performed_on: string;
  notes: string;
  created_by_name: string;
}

export interface PlanItem {
  id: string;
  lineage_id: string;
  service_id: string;
  description: string;
  quantity: string;
  unit_price: string;
  piece: number | null;
  surfaces: string[];
  piece_label: string;
  phase: number;
  planned_sessions: number;
  observations: string;
  inherited: boolean;
  acceptance: Acceptance;
  clinical_status: ClinicalStatus;
  closure_reason: string;
  sessions_done: number;
  sessions: PlanSession[];
  payment: { collected: boolean };
  allowed_actions: ItemAction[];
  /** PB-ODO-003 parte 2: origen del ítem y vínculo con el hallazgo de la evaluación de referencia. */
  source: ItemSource;
  adjusted: boolean;
  finding: ItemFinding | null;
}

export interface PlanSummary {
  id: string;
  number: string;
  version: number;
  status: PlanStatus;
  customer_id: string;
  patient_name: string;
  date: string;
  professional: { id: string; name: string } | null;
  items_count: number;
  accepted_count: number;
  proforma_number: string;
}

export interface TreatmentPlan {
  id: string;
  number: string;
  version: number;
  status: PlanStatus;
  customer_id: string;
  patient_name: string;
  date: string;
  professional: { id: string; name: string } | null;
  evaluation_id: string | null;
  evaluation_sequence: number | null;
  /** Evaluación confirmada más reciente de la cadena de la de referencia (solo en borradores). */
  latest_evaluation: { id: string; sequence: number } | null;
  notes: string;
  cancellation_reason: string;
  proforma: { number: string; id: string | null; status: string | null } | null;
  items: PlanItem[];
  versions: { id: string; version: number; status: PlanStatus }[];
  allowed_actions: PlanAction[];
}

export interface PlanItemInput {
  id?: string;
  service_id?: string;
  quantity: string;
  piece: number | null;
  surfaces: string[];
  phase: number;
  planned_sessions: number;
  observations: string;
  finding_id?: string;
  source?: ItemSource;
}

export interface PlanInput {
  date: string;
  professional_id: string | null;
  evaluation_id: string | null;
  notes: string;
  items: PlanItemInput[];
}

export interface PlanFilters {
  status: PlanStatus | '';
  q: string;
  patient: string;
  page: number;
}

export interface EncounterPlanItem {
  plan_id: string;
  plan_number: string;
  item_id: string;
  description: string;
  piece_label: string;
  phase: number;
  planned_sessions: number;
  sessions_done: number;
  acceptance: Acceptance;
  registered_here: boolean;
}

export interface PlanFailure {
  message: string;
  code: string;
  status: number;
  reason: AcceptanceReason | null;
  proformaId: string | null;
  fields: Record<string, string>;
  items: Record<string, string>[];
}

export interface SuggestedItem {
  finding_id: string;
  finding_key: string;
  piece: number;
  surfaces: string[];
  condition: string;
  service: { id: string; name: string };
  unit_price: string;
  alternatives: { id: string; name: string; price: string }[];
  /** De dónde salió el servicio: el diagnóstico del catálogo o la regla de la condición. */
  basis: 'diagnosis' | 'condition';
}

export interface UnplannedFinding {
  finding_id: string;
  finding_key: string;
  piece: number;
  surfaces: string[];
  condition: string;
  reason: UnplannedReason;
}

export interface Suggestions {
  evaluation: { id: string; sequence: number | null };
  items: SuggestedItem[];
  without_service: UnplannedFinding[];
}

export interface SyncItemBrief {
  item_id: string;
  description: string;
  piece_label: string;
}

export interface SyncPreview {
  changed: boolean;
  evaluation: { id: string; sequence: number | null };
  reference: { id: string; sequence: number | null } | null;
  add: SuggestedItem[];
  remove: SyncItemBrief[];
  review: (SyncItemBrief & { reason: string })[];
  without_service: UnplannedFinding[];
}

export function conditionLabel(code: string): string {
  return conditionName(null, code);
}

export function unplannedLabel(reason: UnplannedReason): string {
  return tr(`DENTISTRY.PLANS.SIN_SERVICIO_${reason.toUpperCase()}`);
}

/** Pieza y superficies de un hallazgo como texto corto (`16-OD`). */
export function findingLabel(piece: number, surfaces: string[]): string {
  return surfaces.length ? `${piece}-${surfaces.join('')}` : String(piece);
}

/** Agrupa los ítems por fase (orden ascendente) conservando el orden de captura dentro de cada fase. */
export function groupByPhase(items: PlanItem[]): { phase: number; items: PlanItem[] }[] {
  const phases = [...new Set(items.map(item => item.phase))].sort((a, b) => a - b);
  return phases.map(phase => ({ phase, items: items.filter(item => item.phase === phase) }));
}
