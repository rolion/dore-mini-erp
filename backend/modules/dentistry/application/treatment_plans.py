"""Casos de uso del plan de tratamiento (PB-ODO-003).

Orden de bloqueos: plan (todas las versiones del número) → proforma → atención. Registrar una sesión bloquea la
atención y luego el plan, y no escribe en la proforma, así que no hay ciclo.
"""
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from modules.dentistry.application.proformas import DentalProformaInput, LineInput
from modules.dentistry.domain.diagnoses import diagnosis_key
from modules.dentistry.domain.proforma import PRESENTED as PROFORMA_PRESENTED
from modules.dentistry.domain.service_defaults import (
    KEEP, REMOVE, SOURCE_MANUAL, SOURCE_SUGGESTED, ServiceRef, Suggestion, Unplanned, compute_sync, resolve, suggest,
)
from modules.dentistry.domain.treatment_plan import (
    CLOSURE_CANCELLED, CLOSURE_COMPLETED, CONFIRMED, DRAFT, IN_PROGRESS, PLANNED, TreatmentItem, TreatmentPlan,
    TreatmentPlanNotFound, TreatmentPlanStateError, TreatmentPlanValidationError, clean_reason, clinical_status,
    normalize_surfaces,
)
from modules.dentistry.services import get_commitments

ZONE = ZoneInfo('America/La_Paz')
NOTES_MAX = 500


@dataclass(frozen=True)
class ItemInput:
    quantity: Decimal | None
    id: UUID | None = None
    service_id: UUID | None = None
    piece: int | None = None
    surfaces: tuple = ()
    phase: int = 1
    planned_sessions: int = 1
    observations: str = ''
    finding_id: UUID | None = None
    source: str = SOURCE_MANUAL


@dataclass(frozen=True)
class PlanInput:
    date: object
    professional_id: UUID | None
    evaluation_id: UUID | None
    notes: str
    items: list[ItemInput]


def acceptance(item: TreatmentItem, snapshot) -> dict:
    """Aceptación comercial derivada de la línea vinculada: nunca se copia al plan."""
    if item.proforma_line_lineage_id is None or snapshot is None:
        return {'state': 'pending', 'reason': 'no_proforma', 'proforma_id': None}
    proforma_id = str(snapshot.proforma_id) if snapshot.proforma_id else None
    line = next((l for l in snapshot.lines if l.lineage_id == item.proforma_line_lineage_id), None)
    if line is None:
        return {'state': 'pending', 'reason': 'line_missing', 'proforma_id': proforma_id}
    if snapshot.status != PROFORMA_PRESENTED:
        return {'state': 'pending', 'reason': 'proforma_not_presented', 'proforma_id': proforma_id}
    if line.decision == 'accepted':
        return {'state': 'accepted', 'reason': None, 'proforma_id': proforma_id}
    return {'state': line.decision, 'reason': 'rejected' if line.decision == 'rejected' else 'pending',
            'proforma_id': proforma_id}


def _line_collected(item: TreatmentItem, snapshot) -> bool:
    if snapshot is None or item.proforma_line_lineage_id is None:
        return False
    return any(l.collected for l in snapshot.lines if l.lineage_id == item.proforma_line_lineage_id)


class TreatmentPlanService:
    def __init__(self, repository, services, patients, professionals, proformas, encounters, *, user_id=None,
                 user_name='', clock=None, defaults=None, diagnoses=None):
        self.repository, self.services, self.patients = repository, services, patients
        self.defaults = defaults
        self.diagnoses = diagnoses  # catálogo de diagnósticos (PB-ODO-003 v2); None = solo reglas por condición
        self.professionals, self.proformas, self.encounters = professionals, proformas, encounters
        self.user_id, self.user_name = user_id, user_name
        self.clock = clock or (lambda: datetime.now(ZONE))
        self.company_id = repository.company_id

    # --- lectura -----------------------------------------------------------------------------------------
    def get(self, plan_id: UUID) -> TreatmentPlan:
        plan = self.repository.get(plan_id)
        if plan is None:
            raise TreatmentPlanNotFound()
        return plan

    def _snapshots(self, plans) -> dict:
        numbers = {p.proforma_number for p in plans if p.proforma_number}
        return get_commitments(self.company_id, numbers) if numbers else {}

    def _names(self, plans) -> dict:
        ids = {p.professional_id for p in plans if p.professional_id}
        return self.professionals.names(ids) if ids else {}

    def _professional(self, plan, names):
        if plan.professional_id is None:
            return None
        return {'id': str(plan.professional_id), 'name': names.get(plan.professional_id, '')}

    def summaries(self, plans) -> list[dict]:
        snapshots, names = self._snapshots(plans), self._names(plans)
        rows = []
        for plan in plans:
            snapshot = snapshots.get(plan.proforma_number)
            accepted = sum(1 for i in plan.items if acceptance(i, snapshot)['state'] == 'accepted')
            rows.append({'id': str(plan.id), 'number': plan.number, 'version': plan.version, 'status': plan.status,
                         'customer_id': str(plan.customer_id), 'patient_name': plan.patient_name,
                         'date': plan.date.isoformat(), 'professional': self._professional(plan, names),
                         'items_count': len(plan.items), 'accepted_count': accepted,
                         'proforma_number': plan.proforma_number})
        return rows

    def detail(self, plan: TreatmentPlan) -> dict:
        versions = self.repository.versions(plan.number)
        snapshot = self._snapshots([plan]).get(plan.proforma_number)
        names = self._names([plan])
        lineages = [i.lineage_id for i in plan.items]
        sessions: dict[UUID, list] = {}
        for row in self.repository.sessions(lineages):
            sessions.setdefault(row.lineage_id, []).append({
                'id': str(row.id), 'encounter_id': str(row.encounter_id),
                'appointment_id': str(row.encounter.appointment_id), 'performed_on': row.performed_on.isoformat(),
                'notes': row.notes, 'created_by_name': row.created_by_name})
        closures = self.repository.closures(lineages)
        items = []
        for item in plan.items:
            done = sessions.get(item.lineage_id, [])
            closure = closures.get(item.lineage_id)
            status = clinical_status(len(done), closure.kind if closure else None, plan.status)
            actions = []
            if plan.status == CONFIRMED and status in (PLANNED, IN_PROGRESS):
                actions = ['cancel'] + (['complete'] if status == IN_PROGRESS else [])
            items.append({
                'id': str(item.id), 'lineage_id': str(item.lineage_id), 'service_id': str(item.service_id),
                'description': item.description, 'quantity': f'{item.quantity:.2f}',
                'unit_price': f'{item.unit_price:.2f}', 'piece': item.piece,
                'surfaces': list(item.surfaces), 'piece_label': item.piece_label, 'phase': item.phase,
                'planned_sessions': item.planned_sessions, 'observations': item.observations,
                'inherited': item.inherited, 'source': item.source, 'adjusted': item.adjusted,
                'finding': ({'id': str(item.finding_id) if item.finding_id else None, 'key': item.finding_key,
                             'condition': item.finding_key.split('|')[1]} if item.finding_key else None),
                'acceptance': acceptance(item, snapshot),
                'clinical_status': status, 'closure_reason': closure.reason if closure else '',
                'sessions_done': len(done), 'sessions': done,
                'payment': {'collected': _line_collected(item, snapshot)}, 'allowed_actions': actions})
        proforma = ({'number': plan.proforma_number, 'id': str(snapshot.proforma_id) if snapshot and
                     snapshot.proforma_id else None, 'status': snapshot.status if snapshot else None}
                    if plan.proforma_number else None)
        return {'id': str(plan.id), 'number': plan.number, 'version': plan.version, 'status': plan.status,
                'customer_id': str(plan.customer_id), 'patient_name': plan.patient_name,
                'date': plan.date.isoformat(), 'professional': self._professional(plan, names),
                'evaluation_id': str(plan.evaluation_id) if plan.evaluation_id else None,
                'evaluation_sequence': (self.repository.evaluation_sequence(plan.evaluation_id)
                                        if plan.evaluation_id else None),
                'latest_evaluation': self._latest_evaluation(plan), 'notes': plan.notes,
                'cancellation_reason': plan.cancellation_reason, 'proforma': proforma, 'items': items,
                'versions': [{'id': str(v.id), 'version': v.version, 'status': v.status} for v in versions],
                'allowed_actions': self._allowed_actions(plan, items)}

    def _allowed_actions(self, plan, items) -> list[str]:
        if plan.status == DRAFT:
            return ['edit', 'confirm', 'cancel']
        if plan.status != CONFIRMED:
            return []
        open_items = [i for i in items if i['clinical_status'] in (PLANNED, IN_PROGRESS)]
        actions = []
        if not self.repository.draft_exists(plan.number):
            actions += ['revision', 'cancel']
        unlinked = {str(i.id) for i in plan.items if i.proforma_line_lineage_id is None}
        if any(i['id'] in unlinked for i in open_items):
            actions.append('generate-proforma')
        return actions

    # --- escritura del plan ------------------------------------------------------------------------------
    def create(self, customer_id: UUID, data: PlanInput) -> TreatmentPlan:
        name = self.patients.require_active(customer_id)
        self._check_references(customer_id, data)
        items = self._items(data.items, existing={}, evaluation_id=data.evaluation_id)
        plan = TreatmentPlan.create(number='', customer_id=customer_id, patient_name=name, date=data.date,
                                    professional_id=data.professional_id, evaluation_id=data.evaluation_id,
                                    notes=data.notes, items=items, created_by=self.user_id)
        plan.number = self.repository.next_number()  # al final: un rechazo no consume número
        self.repository.save(plan)
        return plan

    def update(self, plan_id: UUID, data: PlanInput) -> TreatmentPlan:
        plan = self._locked(plan_id)
        if plan.status != DRAFT:
            raise TreatmentPlanStateError('Solo se puede editar un plan en borrador.', 'plan_not_draft')
        name = self.patients.require_active(plan.customer_id)
        self._check_references(plan.customer_id, data)
        items = self._items(data.items, existing={i.id: i for i in plan.items}, evaluation_id=data.evaluation_id)
        plan.replace_content(patient_name=name, date=data.date, professional_id=data.professional_id,
                             evaluation_id=data.evaluation_id, notes=data.notes, items=items)
        self.repository.save(plan)
        return plan

    def confirm(self, plan_id: UUID) -> TreatmentPlan:
        plan = self._locked(plan_id)
        self.patients.require_active(plan.customer_id)
        plan.confirm()
        for previous in self.repository.versions(plan.number):
            if previous.id != plan.id and previous.status == CONFIRMED:
                previous.supersede()
                self.repository.save(previous)
        self.repository.save(plan)
        return plan

    def cancel(self, plan_id: UUID, reason) -> TreatmentPlan:
        plan = self._locked(plan_id)
        if plan.status == CONFIRMED and self.repository.draft_exists(plan.number):
            raise TreatmentPlanStateError('Hay una revisión en borrador; confírmala o cancélala primero.',
                                          'revision_open')
        plan.cancel(reason)
        self.repository.save(plan)
        return plan

    def revision(self, plan_id: UUID) -> TreatmentPlan:
        plan = self._locked(plan_id)
        self.patients.require_active(plan.customer_id)
        if self.repository.draft_exists(plan.number):
            raise TreatmentPlanStateError('Ya existe una revisión en borrador de este plan.', 'revision_open')
        draft = plan.new_revision()
        self.repository.save(draft)
        return draft

    # --- proforma ----------------------------------------------------------------------------------------
    def generate_proforma(self, plan_id: UUID) -> TreatmentPlan:
        plan = self._locked(plan_id)
        self.patients.require_active(plan.customer_id)
        if plan.status != CONFIRMED:
            raise TreatmentPlanStateError('Solo un plan confirmado genera proforma.', 'plan_not_confirmed')
        closures = self.repository.closures([i.lineage_id for i in plan.items])
        pending = [i for i in plan.items if i.proforma_line_lineage_id is None and i.lineage_id not in closures]
        if not pending:
            raise TreatmentPlanStateError('No hay ítems pendientes de incluir en una proforma.',
                                          'nothing_to_generate')
        new_lines = [LineInput(quantity=i.quantity, service_id=i.service_id, dental_piece=i.piece_label)
                     for i in pending]
        if plan.proforma_number:
            latest = self.proformas.repository.versions(plan.proforma_number)[-1]
            draft = self.proformas.new_version(latest.id) if latest.status == PROFORMA_PRESENTED else latest
            kept = [LineInput(quantity=l.quantity, id=l.id) for l in draft.lines]
            result = self.proformas.update(draft.id, DentalProformaInput(
                draft.date, draft.valid_until, draft.notes, kept + new_lines))
        else:
            result = self.proformas.create(plan.customer_id, DentalProformaInput(
                plan.date, None, f'Plan de tratamiento {plan.number}', new_lines, plan.professional_id))
        created = result.lines[-len(pending):]
        plan.link_items({item.id: line.id for item, line in zip(pending, created)}, result.number)
        self.repository.save(plan)
        return plan

    # --- cierres de ítem -----------------------------------------------------------------------------------
    def complete_item(self, plan_id: UUID, item_id: UUID) -> TreatmentPlan:
        plan, item = self._item_of_confirmed(plan_id, item_id)
        if self.repository.closures([item.lineage_id]):
            raise TreatmentPlanStateError('El ítem ya está cerrado.', 'item_closed')
        if not self.repository.sessions([item.lineage_id]):
            raise TreatmentPlanStateError('Registra al menos una sesión antes de completar el ítem.',
                                          'no_sessions')
        self.repository.add_closure(lineage_id=item.lineage_id, kind=CLOSURE_COMPLETED, reason='',
                                    created_by=self.user_id, created_by_name=self.user_name)
        return plan

    def cancel_item(self, plan_id: UUID, item_id: UUID, reason) -> TreatmentPlan:
        clean = clean_reason(reason)
        plan, item = self._item_of_confirmed(plan_id, item_id)
        if self.repository.closures([item.lineage_id]):
            raise TreatmentPlanStateError('El ítem ya está cerrado.', 'item_closed')
        self.repository.add_closure(lineage_id=item.lineage_id, kind=CLOSURE_CANCELLED, reason=clean,
                                    created_by=self.user_id, created_by_name=self.user_name)
        return plan

    def _item_of_confirmed(self, plan_id, item_id):
        plan = self._locked(plan_id)
        if plan.status != CONFIRMED:
            raise TreatmentPlanStateError('El plan no está confirmado vigente.', 'plan_not_confirmed')
        item = next((i for i in plan.items if i.id == item_id), None)
        if item is None:
            raise TreatmentPlanNotFound()
        return plan, item

    # --- sesiones (desde la atención) --------------------------------------------------------------------
    def register_session(self, encounter_id: UUID, item_id: UUID, notes: str = ''):
        """Devuelve (sesión, creada). Idempotente por (atención, ítem)."""
        notes = (notes or '').strip()
        if len(notes) > NOTES_MAX:
            raise TreatmentPlanValidationError({'notes': [f'Máximo {NOTES_MAX} caracteres.']})
        encounter = self.encounters.get(encounter_id, locked=True)
        if encounter.status != 'in_progress':
            raise TreatmentPlanStateError('La atención no está en progreso.', f'encounter_{encounter.status}')
        found = self.repository.item_plan(item_id)
        if found is None or found[0].customer_id != encounter.customer_id:
            raise TreatmentPlanNotFound()
        plan, item = found
        self.repository.lock_number(plan.number)
        plan = self.repository.get(plan.id)
        if plan.status != CONFIRMED:
            raise TreatmentPlanStateError('El plan no está confirmado vigente.', 'plan_not_confirmed')
        self.patients.require_active(plan.customer_id)
        existing = self.repository.session_of(encounter.id, item.lineage_id)
        if existing is not None:
            return existing, False
        if self.repository.closures([item.lineage_id]):
            raise TreatmentPlanStateError('El ítem ya está cerrado.', 'item_closed')
        verdict = acceptance(item, self._snapshots([plan]).get(plan.proforma_number))
        if verdict['state'] != 'accepted':
            raise TreatmentPlanStateError('El ítem aún no está aceptado comercialmente.', 'item_not_accepted',
                                          {'reason': verdict['reason'], 'proforma_id': verdict['proforma_id']})
        row = self.repository.add_session(
            lineage_id=item.lineage_id, customer_id=encounter.customer_id, encounter=encounter,
            performed_on=self.clock().date(), notes=notes, created_by=self.user_id, created_by_name=self.user_name)
        return row, True

    def encounter_items(self, encounter_id: UUID) -> list[dict]:
        """Ítems abiertos de los planes confirmados del paciente de la atención, con su aceptación."""
        encounter = self.encounters.get(encounter_id)
        plans = self.repository.confirmed_for_patient(encounter.customer_id)
        snapshots = self._snapshots(plans)
        lineages = [i.lineage_id for p in plans for i in p.items]
        closures = self.repository.closures(lineages)
        counts: dict[UUID, int] = {}
        here: set[UUID] = set()
        for row in self.repository.sessions(lineages):
            counts[row.lineage_id] = counts.get(row.lineage_id, 0) + 1
            if row.encounter_id == encounter.id:
                here.add(row.lineage_id)
        result = []
        for plan in plans:
            for item in plan.items:
                if item.lineage_id in closures:
                    continue
                result.append({
                    'plan_id': str(plan.id), 'plan_number': plan.number, 'item_id': str(item.id),
                    'description': item.description, 'piece_label': item.piece_label, 'phase': item.phase,
                    'planned_sessions': item.planned_sessions, 'sessions_done': counts.get(item.lineage_id, 0),
                    'acceptance': acceptance(item, snapshots.get(plan.proforma_number)),
                    'registered_here': item.lineage_id in here})
        return sorted(result, key=lambda r: (r['plan_number'], r['phase'], r['description']))

    # --- apoyo ---------------------------------------------------------------------------------------------
    def _locked(self, plan_id: UUID) -> TreatmentPlan:
        plan = self.repository.get(plan_id, for_update=True)
        if plan is None:
            raise TreatmentPlanNotFound()
        self.repository.lock_number(plan.number)
        return self.repository.get(plan_id)

    def _check_references(self, customer_id, data: PlanInput) -> None:
        errors = {}
        if data.professional_id is None:
            errors['professional_id'] = ['Elige al profesional responsable.']
        elif not self.professionals.exists(data.professional_id):
            errors['professional_id'] = ['El profesional no existe en esta empresa.']
        if data.evaluation_id is not None and not self.repository.evaluation_usable(customer_id, data.evaluation_id):
            errors['evaluation_id'] = ['Elige una evaluación confirmada de este paciente.']
        if errors:
            raise TreatmentPlanValidationError(errors)

    def _refs(self, rules, extra=()) -> dict[UUID, ServiceRef]:
        ids = {r.default_service_id for r in rules.values() if r.default_service_id}
        ids |= {a for r in rules.values() for a in r.alternative_ids}
        ids |= {i for i in extra if i}
        refs = {}
        for service_id in ids:
            snapshot = self.services.get(service_id)
            if snapshot is not None:
                refs[service_id] = ServiceRef(snapshot.id, snapshot.name, snapshot.base_price, snapshot.active)
        return refs

    def _diagnosis_map(self, findings) -> dict[str, UUID]:
        """Clave de diagnóstico → servicio, solo para las piezas de los hallazgos con diagnóstico escrito."""
        pieces = {f.piece for f in findings if f.diagnosis}
        if self.diagnoses is None or not pieces:
            return {}
        return {diagnosis_key(r.piece, r.condition, r.surfaces, r.diagnosis_key): r.service_id
                for r in self.diagnoses.for_pieces(pieces) if r.service_id}

    def _resolution(self, findings):
        """Reglas, servicios y catálogo de diagnósticos para resolver el servicio de estos hallazgos (INV-13)."""
        findings = list(findings)
        rules = self.defaults.rules() if self.defaults is not None else {}
        diagnoses = self._diagnosis_map(findings)
        return findings, rules, self._refs(rules, diagnoses.values()), diagnoses

    def _latest_evaluation(self, plan: TreatmentPlan) -> dict | None:
        if plan.status != DRAFT or plan.evaluation_id is None:
            return None
        head = self.repository.evaluation_head(plan.evaluation_id)
        return {'id': str(head[0]), 'sequence': head[1]} if head else None

    def _items(self, inputs: list[ItemInput], *, existing: dict,
               evaluation_id: UUID | None = None) -> list[TreatmentItem]:
        result: list[TreatmentItem] = []
        errors: list[dict] = []
        seen: set[UUID] = set()
        context: dict = {}

        def findings() -> dict:
            if 'findings' not in context:
                context['findings'] = ({f.id: f for f in self.repository.findings_of(evaluation_id)}
                                       if evaluation_id else {})
            return context['findings']

        def adjusted(finding_id, service_id: UUID) -> bool:
            """Ajuste manual: el servicio difiere del resuelto para el hallazgo (INV-04 con INV-13). Un solo lote."""
            if 'resolved' not in context:
                base_ids = [existing[d.id].finding_id for d in inputs
                            if d.id in existing and existing[d.id].finding_id]
                pool = list(findings().values())
                pool += list(self.repository.findings_by_ids(base_ids).values()) if base_ids else []
                pool, rules, refs, diagnoses = self._resolution(pool)
                context['resolved'] = {f.id: resolve(f, rules, refs, diagnoses)[0] for f in pool}
            resolved = context['resolved'].get(finding_id)
            return resolved is None or resolved.id != service_id

        for data in inputs:
            problems: dict = {}
            base = existing.get(data.id) if data.id else None
            if data.id is not None and data.id in seen:
                errors.append({'id': ['Ítem repetido.']})
                continue
            if data.id is not None:
                seen.add(data.id)
            try:
                surfaces = normalize_surfaces(data.piece, data.surfaces)
            except ValueError:
                surfaces = ''
                problems['surfaces'] = ['Las superficies no corresponden a la pieza elegida.']
            service = None
            if base is not None and (data.service_id is None or data.service_id == base.service_id):
                service = None  # se conserva el servicio congelado
            else:
                service = self.services.for_new_use(data.service_id) if data.service_id else None
                if service is None:
                    problems['service_id'] = ['El servicio no existe o está inactivo.']
            link: dict = {}
            if base is None and (data.finding_id is not None or data.source == SOURCE_SUGGESTED):
                finding = findings().get(data.finding_id) if data.finding_id else None
                if finding is None:
                    problems['finding_id'] = ['El hallazgo no pertenece a la evaluación de referencia del plan.']
                else:
                    link = {'finding_id': finding.id, 'finding_key': finding.key,
                            'source': SOURCE_SUGGESTED if data.source == SOURCE_SUGGESTED else SOURCE_MANUAL}
            if problems:
                errors.append(problems)
                continue
            fields = dict(quantity=data.quantity, piece=data.piece, surfaces=surfaces, phase=data.phase,
                          planned_sessions=data.planned_sessions, observations=(data.observations or '').strip())
            if base is not None and service is None:
                result.append(replace(base, **fields))
            elif base is not None:
                flag = (adjusted(base.finding_id, service.id)
                        if base.source == SOURCE_SUGGESTED and not base.inherited and base.finding_key
                        else base.adjusted)
                result.append(replace(base, service_id=service.id, description=service.name,
                                      unit_price=service.base_price, proforma_line_lineage_id=None, adjusted=flag,
                                      **fields))
            else:
                flag = bool(link) and link['source'] == SOURCE_SUGGESTED and adjusted(
                    link['finding_id'], service.id)
                result.append(TreatmentItem.new(service_id=service.id, description=service.name,
                                                unit_price=service.base_price, adjusted=flag, **link, **fields))
            errors.append({})
        if any(errors):
            raise TreatmentPlanValidationError({'items': errors})
        return result

    # --- sugerencias desde la evaluación (PB-ODO-003, parte 2) ---------------------------------------------
    @staticmethod
    def _suggestion_dict(s: Suggestion) -> dict:
        f = s.finding
        return {'finding_id': str(f.id), 'finding_key': f.key, 'piece': f.piece, 'surfaces': list(f.surfaces),
                'condition': f.condition, 'service': {'id': str(s.service.id), 'name': s.service.name},
                'unit_price': f'{s.service.price:.2f}', 'basis': s.basis,
                'alternatives': [{'id': str(a.id), 'name': a.name, 'price': f'{a.price:.2f}'}
                                 for a in s.alternatives]}

    @staticmethod
    def _unplanned_dict(u: Unplanned) -> dict:
        f = u.finding
        return {'finding_id': str(f.id), 'finding_key': f.key, 'piece': f.piece, 'surfaces': list(f.surfaces),
                'condition': f.condition, 'reason': u.reason}

    def _require_usable_evaluation(self, customer_id: UUID, evaluation_id: UUID) -> None:
        if not self.repository.evaluation_usable(customer_id, evaluation_id):
            raise TreatmentPlanValidationError({'evaluation_id': ['Elige una evaluación confirmada de este paciente.']})

    def suggestions(self, customer_id: UUID, evaluation_id: UUID) -> dict:
        self._require_usable_evaluation(customer_id, evaluation_id)
        found, unplanned = suggest(*self._resolution(self.repository.findings_of(evaluation_id)))
        return {'evaluation': {'id': str(evaluation_id),
                               'sequence': self.repository.evaluation_sequence(evaluation_id)},
                'items': [self._suggestion_dict(s) for s in found],
                'without_service': [self._unplanned_dict(u) for u in unplanned]}

    def _sync_target(self, plan: TreatmentPlan, evaluation_id: UUID | None) -> UUID:
        errors = {'evaluation_id': ['Elige una evaluación confirmada de este paciente o de su misma cadena.']}
        if plan.evaluation_id is None:
            if evaluation_id is None or not self.repository.evaluation_usable(plan.customer_id, evaluation_id):
                raise TreatmentPlanValidationError(errors)
            return evaluation_id
        if evaluation_id is None:
            head = self.repository.evaluation_head(plan.evaluation_id)
            return head[0] if head else plan.evaluation_id
        if (not self.repository.evaluation_usable(plan.customer_id, evaluation_id)
                or not self.repository.evaluation_in_chain(plan.evaluation_id, evaluation_id)):
            raise TreatmentPlanValidationError(errors)
        return evaluation_id

    def _sync(self, plan: TreatmentPlan, evaluation_id: UUID | None):
        target = self._sync_target(plan, evaluation_id)
        findings, rules, refs, diagnoses = self._resolution(self.repository.findings_of(target))
        outcome = compute_sync(plan.items, findings, rules, refs, plan.dismissed_finding_keys, diagnoses)
        return target, outcome

    @staticmethod
    def _brief(item: TreatmentItem) -> dict:
        return {'item_id': str(item.id), 'description': item.description, 'piece_label': item.piece_label}

    def sync_preview(self, plan_id: UUID, evaluation_id: UUID | None = None) -> dict:
        plan = self.get(plan_id)
        if plan.status != DRAFT:
            raise TreatmentPlanStateError('Solo se puede sincronizar un plan en borrador.', 'plan_not_draft')
        target, outcome = self._sync(plan, evaluation_id)
        return {'changed': outcome.changed or target != plan.evaluation_id,
                'evaluation': {'id': str(target), 'sequence': self.repository.evaluation_sequence(target)},
                'reference': ({'id': str(plan.evaluation_id),
                               'sequence': self.repository.evaluation_sequence(plan.evaluation_id)}
                              if plan.evaluation_id else None),
                'add': [self._suggestion_dict(s) for s in outcome.add],
                'remove': [self._brief(i) for i in outcome.remove],
                'review': [{**self._brief(i), 'reason': reason} for i, reason in outcome.review],
                'without_service': [self._unplanned_dict(u) for u in outcome.unplanned]}

    def sync_apply(self, plan_id: UUID, evaluation_id: UUID | None, resolutions: dict) -> TreatmentPlan:
        plan = self._locked(plan_id)
        self.patients.require_active(plan.customer_id)
        if plan.status != DRAFT:
            raise TreatmentPlanStateError('Solo se puede sincronizar un plan en borrador.', 'plan_not_draft')
        target, outcome = self._sync(plan, evaluation_id)
        pending = {i.id: reason for i, reason in outcome.review}
        bad = {str(k): ['Decisión inválida.'] for k, v in resolutions.items()
               if k not in pending or v not in (KEEP, REMOVE)}
        if bad:
            raise TreatmentPlanValidationError({'resolutions': bad})
        missing = [i for i, _ in outcome.review if i.id not in resolutions]
        if missing:
            raise TreatmentPlanStateError(
                'Decide qué hacer con los ítems ajustados a mano antes de aplicar.', 'review_required',
                {'review': [{**self._brief(i), 'reason': pending[i.id]} for i in missing]})
        add = [TreatmentItem.new(service_id=s.service.id, description=s.service.name, unit_price=s.service.price,
                                 quantity=Decimal('1.00'), piece=s.finding.piece, surfaces=s.finding.surfaces,
                                 finding_id=s.finding.id, finding_key=s.finding.key, source=SOURCE_SUGGESTED)
               for s in outcome.add]
        plan.apply_sync(evaluation_id=target, add=add, remove_ids=[i.id for i in outcome.remove],
                        resolutions=resolutions)
        self.repository.save(plan)
        return plan
