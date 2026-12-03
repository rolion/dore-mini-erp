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
from modules.dentistry.domain.proforma import PRESENTED as PROFORMA_PRESENTED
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
                 user_name='', clock=None):
        self.repository, self.services, self.patients = repository, services, patients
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
                'inherited': item.inherited, 'acceptance': acceptance(item, snapshot),
                'clinical_status': status, 'closure_reason': closure.reason if closure else '',
                'sessions_done': len(done), 'sessions': done,
                'payment': {'collected': _line_collected(item, snapshot)}, 'allowed_actions': actions})
        proforma = ({'number': plan.proforma_number, 'id': str(snapshot.proforma_id) if snapshot and
                     snapshot.proforma_id else None, 'status': snapshot.status if snapshot else None}
                    if plan.proforma_number else None)
        return {'id': str(plan.id), 'number': plan.number, 'version': plan.version, 'status': plan.status,
                'customer_id': str(plan.customer_id), 'patient_name': plan.patient_name,
                'date': plan.date.isoformat(), 'professional': self._professional(plan, names),
                'evaluation_id': str(plan.evaluation_id) if plan.evaluation_id else None, 'notes': plan.notes,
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
        items = self._items(data.items, existing={})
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
        items = self._items(data.items, existing={i.id: i for i in plan.items})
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

    def _items(self, inputs: list[ItemInput], *, existing: dict) -> list[TreatmentItem]:
        result: list[TreatmentItem] = []
        errors: list[dict] = []
        seen: set[UUID] = set()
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
            if problems:
                errors.append(problems)
                continue
            fields = dict(quantity=data.quantity, piece=data.piece, surfaces=surfaces, phase=data.phase,
                          planned_sessions=data.planned_sessions, observations=(data.observations or '').strip())
            if base is not None and service is None:
                result.append(replace(base, **fields))
            elif base is not None:
                result.append(replace(base, service_id=service.id, description=service.name,
                                      unit_price=service.base_price, proforma_line_lineage_id=None, **fields))
            else:
                result.append(TreatmentItem.new(service_id=service.id, description=service.name,
                                                unit_price=service.base_price, **fields))
            errors.append({})
        if any(errors):
            raise TreatmentPlanValidationError({'items': errors})
        return result
